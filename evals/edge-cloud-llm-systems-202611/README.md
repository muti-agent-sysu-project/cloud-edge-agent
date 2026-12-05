# 端云协同 LLM 系统层评测（2026-11）

本目录记录两套开源**端云协同系统**的实测部署与三维度评测：**回答质量**、**完整响应时间**、**端云 token 数**，
并以纯云端、纯端侧、GLM-4.6 API 与 llama.cpp RPC 作为对照。
与 `evals/` 下的路由实验（子任务级分配）互补：这里对比的是**模型部署层面**的协同机制（投机解码 / 层切分）。

## 评测对象

| 系统 | 协同机制 | 端侧 | 云端 |
|---|---|---|---|
| **PipeSD**（ICML'26） | 投机解码：草稿多 token → 云端一次验证 | Qwen2.5-0.5B-Instruct Q4_K_M，CPU 4 线程 | Qwen2.5-7B-Instruct Q4_K_M，GPU（`PIPE_SD_CTX=1024`） |
| **DySCo**（层切分） | 前 14/36 层端侧 CPU，后缀云端 GPU，gRPC + 46ms 延迟代理 | Qwen3-8B bf16 前缀 14 层，CPU | Qwen3-8B 后缀 22 层，GPU |
| **llama.cpp RPC**（工程对照） | 18 层卸载到远端 `ggml-rpc-server`，逐层跨网 | 其余层本地 CPU | `ggml-rpc-server`（GPU，18 层） |
| 纯云端基线 | 全部云端 | — | 7B GGUF（GPU） / Qwen3-8B HF（GPU） |
| 纯端侧基线 | 全部端侧 | 0.5B Q4 CPU ×2 线程 / Qwen3-4B CPU ×16 线程 | — |
| 参考基线 | 商用 API | — | GLM-4.6（temperature=0，关闭深度思考） |

> DySCo 本次完成**部署验证**（14 层前缀 shard 导出成功、端侧加载 156/156 权重），
> 正式数据因云端 gRPC 运行时配置协商不匹配未产出，见文末「已知问题」。

## 测试环境

- 云端 GPU：AutoDL 单卡 **RTX 5090 32GB**（Blackwell sm_120，驱动 580.105 / CUDA 13.0）
- 端侧模拟：同机 CPU（208 vCPU，按线程数限制模拟弱端）
- 推理栈：`llama-cpp-python 0.3.38`（源码编译，CUDA 12.8，`CMAKE_CUDA_ARCHITECTURES=120`）＋ `torch 2.14.1+cu130`
- 链路：RTT≈**46ms**（AutoDL↔腾讯云 VPS 公网实测往返）；PipeSD 按 `C=0.023`/向 + `init_rtt=0.046` 注入，
  DySCo 经 `delay_proxy` 每向 +23ms；协同带宽参数取 **10MB/s**（覆盖家宽上行场景）
- 数据集：GSM8K（chat 模板包裹 + `#### 答案` 指令后缀，PipeSD 50 题、DySCo 子集 20 题）；开放问答 50 题（DySCo 子集 10 题）
- 指标：GSM8K 精确匹配 `#### 数字`；开放问答 GLM-4.6 裁判 0–10；完整响应时间为端到端 wall time；端云 token 按各系统原生计量

## 关键结果

### 回答质量

| 系统 | 角色 | GSM8K 精确匹配 | 开放问答(0-10) |
|---|---|---|---|
| GLM-4.6 API | 云端参考 | **99.0%** (99/100) | **8.86** (n=50) |
| cloud_local（7B Q4，GPU） | 纯云端 | 82.0% (41/50) | 8.42 (n=50) |
| pipesd（0.5B+7B 协同） | 投机解码 | 66.67% (32/48) | 6.80 (n=49) |
| llama_rpc（8B，18 层云） | 层切分对照 | 66.67% (10/15) | — |
| edge_local（0.5B CPU） | 纯端侧 | 34.0% (17/50) | 5.00 (n=50) |
| edge_hf（Qwen3-4B CPU） | 纯端侧 | 23.33% (7/30) | — |
| cloud_hf（Qwen3-8B GPU） | 纯云端 | 20.0% (10/50) | — |

### 完整响应时间（秒/题）

| 系统 | gsm8k 中位 | openqa 中位 |
|---|---|---|
| GLM-4.6 API | 1.61 | 3.35 |
| cloud_local | 1.50 | 3.80 |
| cloud_hf（8B GPU） | 8.53 | — |
| llama_rpc（层切分） | 12.05 | — |
| edge_local（0.5B CPU） | 16.42 | 71.61 |
| edge_hf（4B CPU） | 47.85 | — |
| pipesd（协同，含 RTT 注入） | 117.81 | 119.72 |

### 端云 token（每题均值）

| 系统 | 端侧 | 云端 |
|---|---|---|
| pipesd | 358.06 / 237.41（草稿生成） | 303.96 / 179.69（实际上行验证，约为草稿 85%/76%） |
| cloud_local | — | 372.74 / 213.06 |
| edge_local | 399.34 / 183.48 | — |
| glm（API） | — | 182.62 / 244.76 |

### 结论要点

1. **质量梯度**：GLM-4.6 > 纯云端 7B > PipeSD 协同 > 纯端侧 0.5B。PipeSD 用 0.5B 端侧草稿拿到 7B 级质量的 67%，
   同时上行验证 token 仅为草稿的 76–85%——生成成本的大头转移到了端侧。
2. **层切分 vs 投机解码**：llama.cpp RPC 与 PipeSD 质量持平（66.67%），端到端时延低一个量级（12s vs 118s），
   但代价是每 token 的隐状态跨网传输，对带宽更敏感；投机解码的延迟开销主要在草稿-验证往返。
3. **端侧弱算力是硬约束**：0.5B CPU 2 线程在开放问答上 66–72s/题、4B CPU 16 线程 48s/题；
   协同机制的价值在于把"生成"从端侧拿走，只留轻量草稿或前缀层。

## 目录结构

```
evals/edge-cloud-llm-systems-202611/
├── README.md                  # 本文
├── report.md                  # 评测报告全文（含方法与逐项解读）
├── deploy/                    # 部署与编排脚本（AutoDL 实跑版本）
│   ├── master_run.sh          # 主编排：pipesd → baselines_gpu → dysco → hf → summarize
│   ├── run_pipesd_{cloud,edge}.sh
│   ├── run_dysco_{cloud,edge,proxy}.sh、delay_proxy.py
│   ├── dysco_rerun.sh / finalize.sh / rpc_retry.sh   # DySCo/RPC 补跑与收尾
│   └── patches/               # 对上游仓库（PipeSD/DySCo）的补丁与记录
├── scripts/                   # 数据构造、基线、裁判、汇总、RPC 驱动
│   ├── make_datasets.py、run_baselines.py
│   ├── judge_eval.py、summarize.py、make_report.py
│   └── rpc_driver.py、rpc_driver2.py、rpc_summary_v2.py
└── results/                   # 原始结果
    ├── quality_summary.json、latency_summary.json、gsm8k_gold.json
    ├── baselines/*.jsonl      # 各模式逐题结果
    ├── exp/pipesd_*.json      # PipeSD 合并结果（逐 token 时延序列）
    ├── rpc/                   # llama.cpp RPC 结果与汇总
    └── quality_detail/        # openqa 裁判明细
```

## 复现步骤（简述）

```bash
# 1) 环境：AutoDL GPU 机 + conda env（python3.10）；llama-cpp-python 需按 CUDA 12.8 源码编译
# 2) 模型：Qwen2.5-7B/0.5B GGUF、Qwen3-8B（bf16）；ModelScope 下载
# 3) 数据：python scripts/make_datasets.py（生成 chat 模板数据集与金标）
# 4) 跑分：bash deploy/master_run.sh pipesd|baselines_gpu|dysco|hf|summarize
# 5) 汇总：python scripts/judge_eval.py <GLM_KEY> && python scripts/summarize.py && python scripts/make_report.py
```

关键参数（与本次实测一致）：
- PipeSD：`--bandwidth_MBps 10 --C 0.023 --init_rtt 0.046 --threads 4 --ctx_size 8192 --gamma 6 --verify_num 8`；
  云端 `PIPE_SD_CTX=1024`（Draft 与 Target 词表 151936/152064 需在 verify 前 min 截断对齐）
- DySCo：`--keep-layers 14`（与端侧 `QWEN_SPLIT_LAYERS=14`、云端 `QWEN_LAYER_TO_SPLIT=14` 三方一致），
  云端 `QWEN_MAX_NEW_TOKENS` 必须与子集 maxtok 一致（384 / 256）
- llama.cpp RPC：`cmake -DGGML_CUDA=ON -DGGML_RPC=ON -DCMAKE_CUDA_ARCHITECTURES=120`，`-ngl 18`

## 已知问题与局限

1. **DySCo 正式数据缺失**：云端 gRPC 预载配置（默认 16 层 / 64 token）与端侧请求（14 层 / 384 token）校验不匹配
   （`FAILED_PRECONDITION`）。修复：云端启动前显式导出 `QWEN_LAYER_TO_SPLIT=14` 与匹配的 `QWEN_MAX_NEW_TOKENS`，
   并确保 shard config 为 14 层（脚本已更新，可复测）。
2. **hf 家族 GSM8K 偏低**：transformers 生成未按 `####` 格式收尾（无格式微调），非纯能力差异；384 token 定长输出。
3. **PipeSD 少量题目跳过**：端侧草稿 `llama_decode -1` 偶发（48/50、49/50），结果按题级断点续跑，跳过记为缺失。
4. **端云同机模拟**：无真实网络带宽竞争与端侧真并发，时延绝对值偏保守；RTT 已按实测注入。
5. 原始结果中 `exp/` 的逐 token 时延序列为纯 JSON，字段见各文件（`output`、`total_time`、
   `verify_stats.num_spec_tokens_sent`、`edge_draft_tokens`、`acc_ratio` 等）。
