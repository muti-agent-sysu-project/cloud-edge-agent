#!/bin/bash
export PIPE_SD_CTX=1024
# PipeSD 云端投机验证服务（AutoDL GPU）
# 用法: bash run_pipesd_cloud.sh <dataset>   (gsm8k|openqa)
DS=${1:-gsm8k}
PY=/root/miniconda3/envs/ec/bin/python
cd /root/autodl-tmp/edgecloud/repos/cloud || exit 1
exec $PY -m src.speculative_server \
  --dataset $DS --algorithm pipesd \
  --threads 8 --ctx_size 4096 --max_tokens 384 --gamma 6 \
  --top_k 1 --top_p 0.95 --temp 0 --seed 1234
