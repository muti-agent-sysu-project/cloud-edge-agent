#!/bin/bash
# DySCo 补跑: phase A gsm20(maxtok 384) -> phase B qa10(maxtok 256), 每阶段重启云端匹配运行时配置
set -u
EC=/root/autodl-tmp/edgecloud
PY=/root/miniconda3/envs/ec/bin/python
L=$EC/logs/dysco_rerun.log
echo "DYSCO_RERUN_START $(date +%T)" >> $L
pkill -f "qwen_cloud.p[y]" 2>/dev/null; pkill -f "delay_proxy.p[y]" 2>/dev/null; sleep 3
# Phase A: gsm40 子集(20题), maxtok 384
setsid bash $EC/build/run_dysco_proxy.sh > $EC/logs/dysco_proxy2.log 2>&1 < /dev/null &
QWEN_CLOUD_MAXTOK=384 setsid bash $EC/build/run_dysco_cloud.sh > $EC/logs/dysco_cloud2.log 2>&1 < /dev/null &
sleep 50
cd $EC/repos/grpc_ready/qwen_9b || exit 1
QWEN_SELECTED_TESTSET_ROOT=$EC/dysco_testset_gsm40 QWEN_METRICS_ROOT=$EC/results/dysco_metrics/edge_gsm40 \
QWEN_TS_ROOT=$EC/dysco_testset_gsm40 QWEN_MET_ROOT=$EC/results/dysco_metrics/edge_gsm40 \
bash $EC/build/run_dysco_edge.sh 384 > $EC/logs/dysco_edge_gsm40.log 2>&1 && echo "DYSCO_GSM_OK $(date +%T)" >> $L || echo "DYSCO_GSM_FAIL $(date +%T)" >> $L
pkill -f "qwen_cloud.p[y]" 2>/dev/null; sleep 4
# Phase B: qa20 子集(10题), maxtok 256 (proxy 继续复用)
QWEN_CLOUD_MAXTOK=256 setsid bash $EC/build/run_dysco_cloud.sh > $EC/logs/dysco_cloud3.log 2>&1 < /dev/null &
sleep 45
QWEN_SELECTED_TESTSET_ROOT=$EC/dysco_testset_qa20 QWEN_METRICS_ROOT=$EC/results/dysco_metrics/edge_qa20 \
QWEN_TS_ROOT=$EC/dysco_testset_qa20 QWEN_MET_ROOT=$EC/results/dysco_metrics/edge_qa20 \
bash $EC/build/run_dysco_edge.sh 256 > $EC/logs/dysco_edge_qa20.log 2>&1 && echo "DYSCO_QA_OK $(date +%T)" >> $L || echo "DYSCO_QA_FAIL $(date +%T)" >> $L
pkill -f "qwen_cloud.p[y]" 2>/dev/null; pkill -f "delay_proxy.p[y]" 2>/dev/null
# 刷新汇总与报告
$PY $EC/build/judge_eval.py $(cat $EC/glm_key.txt) >> $L 2>&1 && echo "JUDGE2_OK $(date +%T)" >> $L || echo "JUDGE2_FAIL" >> $L
$PY $EC/build/summarize.py >> $L 2>&1 && echo "SUMMARY2_OK" >> $L || echo "SUMMARY2_FAIL" >> $L
$PY $EC/build/make_report.py >> $L 2>&1 && echo "REPORT2_OK" >> $L || echo "REPORT2_FAIL" >> $L
echo "DYSCO_RERUN_DONE $(date +%T)" >> $L
