#!/bin/bash
# DySCo 端侧 prefix 层推理（强制 CPU + 经延迟代理连云端）
# 用法: bash run_dysco_edge.sh <max_new_tokens>
MAXTOK=${1:-64}
PY=/root/miniconda3/envs/ec/bin/python
export CUDA_VISIBLE_DEVICES=""
export QWEN_MODEL_ID=/root/autodl-tmp/models/Qwen3-8B
export QWEN_EDGE_MODEL_PATH=/root/autodl-tmp/edgecloud/models/dysco_edge_shard
export QWEN_CLOUD_HOST=127.0.0.1
export QWEN_CLOUD_PORT=5087
export QWEN_SPLIT_LAYERS=14
export QWEN_MAX_NEW_TOKENS=$MAXTOK
export QWEN_SELECTED_TESTSET_ROOT=${QWEN_TS_ROOT:-/root/autodl-tmp/edgecloud/dysco_testset}
export QWEN_USE_SELECTED_TESTSET=1
export QWEN_ONLY_MODE=0
export QWEN_LEVEL=999
export QWEN_WARMUP_GPT4_COUNT=0
export QWEN_WARMUP_LONGREASON_COUNT=0
export QWEN_METRICS_ROOT=${QWEN_MET_ROOT:-/root/autodl-tmp/edgecloud/results/dysco_metrics/edge}
cd /root/autodl-tmp/edgecloud/repos/grpc_ready/qwen_9b || exit 1
exec $PY qwen_edge.py
