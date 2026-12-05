#!/bin/bash
# PipeSD 端侧实验驱动（0.5B CPU 4线程 + 实测链路参数: RTT~46ms, BW 10MB/s）
# 用法: bash run_pipesd_edge.sh <dataset> <algorithm> <start> <end> [tag] [maxtok]
DS=${1:-gsm8k}
ALGO=${2:-pipesd}
START=${3:-0}
END=${4:-99}
TAG=${5:-rt46}
MAXTOK=${6:-384}
PY=/root/miniconda3/envs/ec/bin/python
export PIPE_SD_SERVER_URL=http://127.0.0.1:8001
cd /root/autodl-tmp/edgecloud/repos/edge || exit 1
exec $PY app/run_edge.py \
  --dataset $DS --algorithm $ALGO \
  --bandwidth_MBps 10 --C 0.023 --init_rtt 0.046 \
  --threads 4 --draft_n_gpu_layers 0 --ctx_size 8192 \
  --max_generated_tokens $MAXTOK --gamma 6 --verify_num 8 \
  --top_k 1 --top_p 0.95 --temp 0 --seed 1234 \
  --start_index_of_sample $START --end_index_of_sample $END \
  --result_tag $TAG
