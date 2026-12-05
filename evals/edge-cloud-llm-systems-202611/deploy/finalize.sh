#!/bin/bash
# 终局: 停 DySCo 链 -> RPC v2 -> 刷新汇总报告
set -u
EC=/root/autodl-tmp/edgecloud
PY=/root/miniconda3/envs/ec/bin/python
L=$EC/logs/finalize.log
echo "FINALIZE_START $(date +%T)" >> $L
pkill -f "dysco_reru[n]" 2>/dev/null
pkill -f "qwen_edge.p[y]" 2>/dev/null
pkill -f "qwen_cloud.p[y]" 2>/dev/null
pkill -f "delay_proxy.p[y]" 2>/dev/null
sleep 3
# RPC v2 (关思考模板)
cd $EC/repos2/llama.cpp
pkill -f "ggml-rpc-serve[r]" 2>/dev/null
sleep 2
CUDA_VISIBLE_DEVICES=0 setsid ./build/bin/ggml-rpc-server --host 127.0.0.1 --port 50052 > $EC/logs/rpc_server3.log 2>&1 < /dev/null &
sleep 6
$PY $EC/build/rpc_driver2.py 15 384 > $EC/logs/rpc_bench2.log 2>&1 && echo "RPC2_OK $(date +%T)" >> $L || echo "RPC2_FAIL $(date +%T)" >> $L
pkill -f "ggml-rpc-serve[r]" 2>/dev/null
# 刷新汇总
$PY $EC/build/judge_eval.py $(cat $EC/glm_key.txt) >> $L 2>&1 && echo "JUDGE_OK $(date +%T)" >> $L || echo "JUDGE_FAIL" >> $L
$PY $EC/build/summarize.py >> $L 2>&1 && echo "SUMMARY_OK" >> $L || echo "SUMMARY_FAIL" >> $L
$PY $EC/build/make_report.py >> $L 2>&1 && echo "REPORT_OK $(date +%T)" >> $L || echo "REPORT_FAIL" >> $L
echo "FINALIZE_DONE $(date +%T)" >> $L
