#!/bin/bash
# 端云协同全量实验主编排（断点可续：跳过已有结果）
# 用法: bash master_run.sh <phase>   phases: pipesd | baselines_gpu | dysco | hf | summarize
set -u
EC=/root/autodl-tmp/edgecloud
PY=/root/miniconda3/envs/ec/bin/python
LOGD=$EC/logs
RES=$EC/results
PHASE=${1:-all}
CLOUD_LOG=$LOGD/pipesd_cloud.log

wait_health() {
  for i in $(seq 1 80); do
    curl -s --max-time 3 http://127.0.0.1:8001/health >/dev/null 2>&1 && { echo HEALTH_OK; return 0; }
    sleep 3
  done
  echo HEALTH_TIMEOUT; return 1
}

collect_pipesd() {  # collect_pipesd <dataset> <out_name> <tag1> <tag2> ...
  local ds=$1 out=$2; shift 2
  $PY - "$RES/exp/$out.json" "$@" <<PYEOF
import json, sys, glob
dst = sys.argv[1]
tags = sys.argv[2:]
try:
    merged = json.load(open(dst))
except Exception:
    merged = []
seen = {e["task_id"] for e in merged}
for tag in tags:
    for f in glob.glob("/root/autodl-tmp/edgecloud/repos/edge/exp/exp__gsm/$ds/*/*tag=%s*.json" % tag):
        for e in json.load(open(f)):
            if e.get("task_id") not in seen:
                merged.append(e); seen.add(e["task_id"])
json.dump(merged, open(dst, "w"), ensure_ascii=False, indent=1)
print("COLLECTED", dst, len(merged))
PYEOF
}

start_cloud() {
  if curl -s --max-time 2 http://127.0.0.1:8001/health >/dev/null 2>&1; then echo ALREADY_UP; return 0; fi
  setsid bash $EC/build/run_pipesd_cloud.sh gsm8k > $CLOUD_LOG 2>&1 < /dev/null &
  wait_health || return 1
}

run_pipesd_multi() {  # dataset n_clients total maxtok tagprefix
  local ds=$1 n=$2 total=$3 maxtok=$4 pfx=$5
  local per=$(( (total + n - 1) / n ))
  local pids=()
  for i in $(seq 0 $((n-1))); do
    local s=$(( i * per ))
    local e=$(( s + per - 1 ))
    [ $e -ge $total ] && e=$(( total - 1 ))
    [ $s -gt $e ] && continue
    cd $EC/repos/edge
    bash $EC/build/run_pipesd_edge.sh $ds pipesd $s $e ${pfx}$((i+1)) $maxtok > $LOGD/edge_${ds}_${pfx}$((i+1)).log 2>&1 &
    pids+=($!)
  done
  wait "${pids[@]}"
}

if [ "$PHASE" = "pipesd" ] || [ "$PHASE" = "all" ]; then
  echo "=== PHASE pipesd start $(date +%T) ==="
  start_cloud || { echo CLOUD_FAIL; exit 1; }
  # GLM 基线与 PipeSD 并行（纯网络，不抢GPU/CPU）
  (GLM_KEY=$(cat $EC/glm_key.txt) $PY $EC/build/run_baselines.py --mode glm --dataset gsm8k > $LOGD/glm_gsm8k.log 2>&1; \
   GLM_KEY=$(cat $EC/glm_key.txt) $PY $EC/build/run_baselines.py --mode glm --dataset openqa >> $LOGD/glm_gsm8k.log 2>&1) &
  GLM_PID=$!
  run_pipesd_multi gsm8k 3 50 384 g
  echo "pipesd gsm8k done $(date +%T)"
  run_pipesd_multi openqa 3 50 256 o
  echo "pipesd openqa done $(date +%T)"
  wait $GLM_PID 2>/dev/null
  collect_pipesd gsm8k pipesd_gsm8k g1 g2 g3
  collect_pipesd openqa pipesd_openqa o1 o2 o3
  pkill -f "speculative_serve[r]" 2>/dev/null
  echo "=== PHASE pipesd FINISHED $(date +%T) ==="
fi

if [ "$PHASE" = "baselines_gpu" ] || [ "$PHASE" = "all" ]; then
  echo "=== PHASE baselines_gpu start $(date +%T) ==="
  # 纯云端 7B GGUF（GPU），与 CPU 端侧基线并行
  $PY $EC/build/run_baselines.py --mode cloud_local --dataset gsm8k --limit 50 > $LOGD/cloud_local_gsm8k.log 2>&1 &
  C1=$!
  $PY $EC/build/run_baselines.py --mode edge_local --dataset gsm8k --limit 50 > $LOGD/edge_local_gsm8k.log 2>&1 &
  E1=$!
  wait $C1 $E1
  $PY $EC/build/run_baselines.py --mode cloud_local --dataset openqa > $LOGD/cloud_local_openqa.log 2>&1 &
  C2=$!
  $PY $EC/build/run_baselines.py --mode edge_local --dataset openqa > $LOGD/edge_local_openqa.log 2>&1 &
  E2=$!
  wait $C2 $E2
  echo "=== PHASE baselines_gpu FINISHED $(date +%T) ==="
fi

if [ "$PHASE" = "dysco" ] || [ "$PHASE" = "all" ]; then
  echo "=== PHASE dysco start $(date +%T) ==="
  # 1) 导出端侧前缀 shard (Qwen3-8B, 14/36层)
  cd $EC/repos/grpc_ready/qwen_9b
  $PY export_edge_qwen.py --model-id /root/autodl-tmp/models/Qwen3-8B \
     --output-dir $EC/models/dysco_edge_shard --keep-layers 14 --dtype bf16 \
     > $LOGD/dysco_export.log 2>&1 && echo EXPORT_OK || echo EXPORT_FAIL
  # 2) 两个子测试集
  $PY $EC/build/build_dysco_testset.py > $LOGD/dysco_testset.log 2>&1
  $PY - <<'PYEOF'
import json, os
src = "/root/autodl-tmp/edgecloud/dysco_testset/wildgpt4/qwen_non_thinking.jsonl"
rows = [json.loads(l) for l in open(src)]
for name, keep in (("gsm40", [r for r in rows if r["dataset"]=="gsm8k"][:20]),
                   ("qa20",  [r for r in rows if r["dataset"]=="openqa"][:10])):
    d = f"/root/autodl-tmp/edgecloud/dysco_testset_{name}/wildgpt4"
    os.makedirs(d, exist_ok=True)
    with open(f"{d}/qwen_non_thinking.jsonl", "w") as f:
        for r in keep:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(name, len(keep))
PYEOF
  # 3) 延迟代理 + 云端 gRPC
  setsid bash $EC/build/run_dysco_proxy.sh > $LOGD/dysco_proxy.log 2>&1 < /dev/null &
  setsid bash $EC/build/run_dysco_cloud.sh > $LOGD/dysco_cloud.log 2>&1 < /dev/null &
  sleep 25
  # 4) DySCo 端云协同: gsm40 然后 qa20
  for ts in gsm40 qa20; do
    cd $EC/repos/grpc_ready/qwen_9b
    QWEN_SELECTED_TESTSET_ROOT=$EC/dysco_testset_$ts \
    QWEN_METRICS_ROOT=$EC/results/dysco_metrics/edge_$ts \
    QWEN_TS_ROOT=$EC/dysco_testset_$ts QWEN_MET_ROOT=$EC/results/dysco_metrics/edge_$ts bash $EC/build/run_dysco_edge.sh $([ $ts = gsm40 ] && echo 384 || echo 256) \
      > $LOGD/dysco_edge_$ts.log 2>&1 && echo DYSCO_${ts}_OK || echo DYSCO_${ts}_FAIL
  done
  pkill -f "qwen_cloud.p[y]" 2>/dev/null
  pkill -f "delay_proxy.p[y]" 2>/dev/null
  echo "=== PHASE dysco FINISHED $(date +%T) ==="
fi

if [ "$PHASE" = "hf" ] || [ "$PHASE" = "all" ]; then
  echo "=== PHASE hf start $(date +%T) ==="
  # DySCo 家族基线: cloud_hf(8B GPU) + edge_hf(4B CPU, 子集)
  $PY $EC/build/run_baselines.py --mode cloud_hf --dataset gsm8k --limit 50 > $LOGD/cloud_hf_gsm8k.log 2>&1 &
  H1=$!
  $PY $EC/build/run_baselines.py --mode edge_hf --dataset gsm8k --limit 30 > $LOGD/edge_hf_gsm8k.log 2>&1 &
  H2=$!
  wait $H1 $H2
  $PY $EC/build/run_baselines.py --mode cloud_hf --dataset openqa > $LOGD/cloud_hf_openqa.log 2>&1 &
  H3=$!
  $PY $EC/build/run_baselines.py --mode edge_hf --dataset openqa --limit 20 > $LOGD/edge_hf_openqa.log 2>&1 &
  H4=$!
  wait $H3 $H4
  echo "=== PHASE hf FINISHED $(date +%T) ==="
fi

if [ "$PHASE" = "summarize" ] || [ "$PHASE" = "all" ]; then
  echo "=== PHASE summarize start $(date +%T) ==="
  $PY $EC/build/judge_eval.py $(cat $EC/glm_key.txt) > $LOGD/judge.log 2>&1 && echo JUDGE_OK || echo JUDGE_FAIL
  $PY $EC/build/summarize.py > $LOGD/summarize.log 2>&1 && echo SUMMARY_OK || echo SUMMARY_FAIL
  echo "=== PHASE summarize FINISHED $(date +%T) ==="
fi
echo MASTER_EXIT_OK
