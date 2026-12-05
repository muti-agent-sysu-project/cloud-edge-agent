#!/bin/bash
# DySCo RTT 注入代理: 5087 -> 5086, 双向各 +23ms (模拟实测 RTT~46ms)
PY=/root/miniconda3/envs/ec/bin/python
exec $PY /root/autodl-tmp/edgecloud/build/delay_proxy.py --listen 5087 --target 127.0.0.1:5086 --delay-ms 23
