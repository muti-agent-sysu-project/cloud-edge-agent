#!/bin/bash
# RPC v2 重试看门人: 等 DySCo 补跑 QA 阶段完成后, 确保 rpc-server 在跑, 用关思考模板重测 15 题
set -u
EC=/root/autodl-tmp/edgecloud
PY=/root/miniconda3/envs/ec/bin/python
L=$EC/logs/rpc_retry.log
for i in $(seq 1 120); do
  grep -q "DYSCO_QA_OK\|DYSCO_QA_FAIL" $EC/logs/dysco_rerun.log 2>/dev/null && break
  sleep 20
done
grep -q "DYSCO_QA_OK\|DYSCO_QA_FAIL" $EC/logs/dysco_rerun.log || echo "WAIT_TIMEOUT $(date +%T)" >> $L
echo "RPC2_START $(date +%T)" >> $L
# 确保 rpc-server 在 50052
if ! pgrep -f "ggml-rpc-serve[r]" > /dev/null; then
  cd $EC/repos2/llama.cpp
  CUDA_VISIBLE_DEVICES=0 setsid ./build/bin/ggml-rpc-server --host 127.0.0.1 --port 50052 > $EC/logs/rpc_server2.log 2>&1 < /dev/null &
  sleep 5
fi
$PY $EC/build/rpc_driver2.py 15 384 > $EC/logs/rpc_bench2.log 2>&1 && echo "RPC2_OK $(date +%T)" >> $L || echo "RPC2_FAIL" >> $L
echo "RPC2_END $(date +%T)" >> $L
