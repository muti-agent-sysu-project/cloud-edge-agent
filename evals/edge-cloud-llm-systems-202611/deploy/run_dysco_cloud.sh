#!/bin/bash
# DySCo 云端 suffix 层 gRPC 服务（GPU）
PY=/root/miniconda3/envs/ec/bin/python
export QWEN_MODEL_ID=/root/autodl-tmp/models/Qwen3-8B
export QWEN_CLOUD_PORT=5086
export QWEN_METRICS_ROOT=/root/autodl-tmp/edgecloud/results/dysco_metrics/cloud
export QWEN_LAYER_TO_SPLIT=${QWEN_LAYER_TO_SPLIT:-14}
export QWEN_MAX_NEW_TOKENS=${QWEN_CLOUD_MAXTOK:-384}
export QWEN_EDGE_MODEL_PATH=/root/autodl-tmp/edgecloud/models/dysco_edge_shard
cd /root/autodl-tmp/edgecloud/repos/grpc_ready/qwen_9b || exit 1
exec $PY qwen_cloud.py
