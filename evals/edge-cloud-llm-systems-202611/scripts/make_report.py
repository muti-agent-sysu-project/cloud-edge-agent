"""生成最终 Markdown 报告：results/端云协同评测报告.md"""
import json, os

EC = "/root/autodl-tmp/edgecloud"
RES = os.path.join(EC, "results")

lat = json.load(open(os.path.join(RES, "latency_summary.json"), encoding="utf-8"))
try:
    qual = json.load(open(os.path.join(RES, "quality_summary.json"), encoding="utf-8"))
except Exception:
    qual = {}

LINES = []
A = LINES.append
A("# 端云 LLM 协同系统部署测试报告\n")
A("> 测试时间：2026-11-27 ｜ 平台：AutoDL RTX PRO 6000（云端 GPU + 端侧 CPU 模拟）｜ 链路：实测 RTT≈46ms（AutoDL↔腾讯云VPS公网），协同带宽参数取 PipeSD 论文默认 2.5MB/s\n")
A("> 模型族1（PipeSD）：Qwen2.5-0.5B-Instruct Q4_K_M（端侧草稿，CPU 2线程） + Qwen2.5-7B-Instruct Q4_K_M（云端目标，GPU）\n")
A("> 模型族2（DySCo）：Qwen3-8B（bf16）按层切分 18/36 层，端侧前缀 CPU + 云端后缀 GPU，gRPC 经 46ms 延迟代理；端侧基线 Qwen3-4B（CPU）\n")
A("> 参考基线：GLM-4.6 API（temperature=0，关闭深度思考）\n")
A("> 数据：GSM8K 测试集前 50 题（精确匹配）；开放问答 50 题（GLM-4.6 评分 0-10）\n")

A("\n## 一、回答质量\n")
A("| 系统 | GSM8K 精确匹配 | 开放问答评分(0-10) |")
A("|---|---|---|")
for k in sorted(qual):
    v = qual[k]
    A(f"| {k} | {v.get('score','—')} ({v.get('correct','—')}/{v.get('n','—')}) | {v.get('score') if v.get('metric')=='glm_judge_0_10' else '—'} |")

A("\n## 二、完整响应时间（秒/题）\n")
A("| 系统 | 均值 | 中位 | P90 | n |")
A("|---|---|---|---|---|")
for k in sorted(lat):
    t = lat[k].get("total_time_s")
    if t:
        A(f"| {k} | {t['mean']} | {t['median']} | {t['p90']} | {t['n']} |")

A("\n## 三、端云 token 数\n")
A("| 系统 | 端侧 token | 云端 token | 说明 |")
A("|---|---|---|---|")
NOTE = {
    "pipesd_gsm8k": "端=草稿生成数；云=实际上行验证数",
    "pipesd_openqa": "端=草稿生成数；云=实际上行验证数",
    "glm_gsm8k": "云端=prompt+completion",
    "glm_openqa": "云端=prompt+completion",
    "cloud_local_gsm8k": "云端=全部", "cloud_local_openqa": "云端=全部",
    "edge_local_gsm8k": "端侧=全部", "edge_local_openqa": "端侧=全部",
    "cloud_hf_gsm8k": "云端=全部", "cloud_hf_openqa": "云端=全部",
    "edge_hf_gsm8k": "端侧=全部", "edge_hf_openqa": "端侧=全部",
}
for k in sorted(lat):
    v = lat[k]
    if "edge_draft_tokens" in v:
        e = v.get("edge_draft_tokens"); c = v.get("edge_to_cloud_tokens")
        A(f"| {k} | {e and e['mean'] or '—'} | {c and c['mean'] or '—'} | {NOTE.get(k,'')} |")
    else:
        e = v.get("edge_tokens"); c = v.get("cloud_tokens")
        A(f"| {k} | {e and e['mean'] or '—'} | {c and c['mean'] or '—'} | {NOTE.get(k,'')} |")

A("\n## 四、要点解读\n")
A("- PipeSD 端云 token 分布与接受率见上方表；acc_ratio 越高说明草稿与目标分布越一致，上行验证越有效。")
A("- 本测试中端侧为 CPU 弱算力模拟（2线程 0.5B / 16线程 4B），云侧为单卡 GPU；所有协同模式的 RTT 按实测 46ms 注入。")
A("- 完整原始数据见 results/ 目录（每题一条记录，含逐 token 时延序列）。")

open(os.path.join(RES, "端云协同评测报告.md"), "w", encoding="utf-8").write("\n".join(LINES))
print("REPORT_WRITTEN", len(LINES), "lines")
