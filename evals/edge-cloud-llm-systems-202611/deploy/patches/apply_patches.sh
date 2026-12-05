#!/bin/bash
# 应用 PipeSD / DySCo 适配补丁（幂等）
set -e
REPOS=/root/autodl-tmp/edgecloud/repos
BUILD=/root/autodl-tmp/edgecloud/build

echo "== backup originals =="
for f in edge/src/util.py cloud/src/util.py; do
  [ -f "$REPOS/$f.orig" ] || cp "$REPOS/$f" "$REPOS/$f.orig"
done
[ -f "$REPOS/dyForward/dynamic_forward.py.orig" ] || cp "$REPOS/dyForward/dynamic_forward.py" "$REPOS/dyForward/dynamic_forward.py.orig"

echo "== PipeSD: 替换 util.py =="
cp "$BUILD/util_patched.py" "$REPOS/edge/src/util.py"
cp "$BUILD/cloud_util_patched.py" "$REPOS/cloud/src/util.py"

echo "== DySCo: dynamic_forward qwen2->llama 别名 =="
python3 - <<'PYEOF'
p = "/root/autodl-tmp/edgecloud/repos/dyForward/dynamic_forward.py"
s = open(p, encoding="utf-8").read()
if '"qwen2"' not in s:
    s = s.replace(
        'if normalized in {"qwen3_5", "qwen3_5_text"}:\n        return "qwen3_5"',
        'if normalized in {"qwen3_5", "qwen3_5_text"}:\n        return "qwen3_5"\n'
        '    if normalized in {"qwen2", "qwen2_text", "qwen3", "qwen3_text"}:\n        return "llama"')
    open(p, "w", encoding="utf-8").write(s)
    print("dynamic_forward patched")
else:
    print("dynamic_forward already patched")
PYEOF

echo "== DySCo: profile dynamic_model_type qwen3_5->llama =="
for f in grpc_ready/qwen_9b/qwen_cloud.py grpc_ready/qwen_9b/qwen_edge.py; do
  python3 - "$REPOS/$f" <<'PYEOF'
import sys
p = sys.argv[1]
s = open(p, encoding="utf-8").read()
orig = s
s = s.replace('"dynamic_model_type": "qwen3_5"', '"dynamic_model_type": "llama"')
if s != orig:
    open(p, "w", encoding="utf-8").write(s)
    print(p, "patched")
else:
    print(p, "no change needed")
PYEOF
done

echo "== 目录准备 =="
mkdir -p /root/autodl-tmp/edgecloud/results/{baselines,exp,dysco,quality_detail} /root/autodl-tmp/edgecloud/repos/edge/data
echo PATCHES_APPLIED
