"""时延与端云token汇总：所有模式 → results/latency_summary.json
端云token定义：
- glm/cloud_local: 云端 = prompt_tokens + completion_tokens；端侧 = 0
- edge_local: 端侧 = prompt+completion；云端 = 0
- pipesd: 端侧生成 num_spec_tokens_generated；上行云端 num_spec_tokens_sent；云端验证 evaluate ≈ prefix + Σverify batches（verify_spec_lengths 之和+次数）
- dysco: 端侧前缀层 prefill+decode（来自其指标），云端 = 上行 hidden 上/下行 token 数
"""
import json, os, glob, statistics

EC = "/root/autodl-tmp/edgecloud"
RES = os.path.join(EC, "results")


def load_jsonl(path):
    rows = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    rows.append(json.loads(line))
    return rows


def stats(vals):
    vals = [v for v in vals if v is not None and v > 0]
    if not vals:
        return None
    return {
        "n": len(vals),
        "mean": round(statistics.mean(vals), 3),
        "median": round(statistics.median(vals), 3),
        "p90": round(sorted(vals)[int(0.9 * (len(vals) - 1))], 3),
        "min": round(min(vals), 3),
        "max": round(max(vals), 3),
    }


def collect():
    summary = {}
    for path in sorted(glob.glob(os.path.join(RES, "baselines", "*.jsonl"))):
        name = os.path.basename(path)[:-6]
        rows = load_jsonl(path)
        summary[name] = {
            "total_time_s": stats([r.get("total_time") for r in rows]),
            "ttft_s": stats([r.get("ttft") for r in rows]),
            "output_tokens": stats([r.get("output_length") for r in rows]),
            "cloud_tokens": stats([(r.get("prompt_tokens") or 0) + (r.get("output_length") or 0)
                                   for r in rows if r.get("mode") in ("glm", "cloud_local")]),
            "edge_tokens": stats([(r.get("prompt_tokens") or 0) + (r.get("output_length") or 0)
                                  for r in rows if r.get("mode") == "edge_local"]),
        }
    for path in sorted(glob.glob(os.path.join(RES, "exp", "*.json"))):
        name = os.path.basename(path)[:-5]
        try:
            entries = json.load(open(path, encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(entries, list):
            continue
        summary[name] = {
            "total_time_s": stats([e.get("total_time") for e in entries]),
            "avg_token_time_s": stats([e.get("avg_token_time") for e in entries]),
            "output_tokens": stats([e.get("output_length") for e in entries]),
            "edge_draft_tokens": stats([e.get("verify_stats", {}).get("num_spec_tokens_generated") for e in entries]),
            "edge_to_cloud_tokens": stats([e.get("verify_stats", {}).get("num_spec_tokens_sent") for e in entries]),
            "cloud_verify_rounds": stats([e.get("verify_num") for e in entries]),
            "accept_ratio_mean": (round(sum(e.get("acc_ratio", 0) for e in entries) / len(entries), 4)
                                  if entries else None),
        }
    for path in sorted(glob.glob(os.path.join(RES, "dysco", "*.jsonl"))):
        name = os.path.basename(path)[:-6]
        rows = load_jsonl(path)
        keys = rows[0].keys() if rows else []
        summary[name] = {
            "total_time_s": stats([r.get("sample_total_s") for r in rows]),
            "output_tokens": stats([r.get("generated_token_count") or r.get("max_new_tokens") for r in rows]),
            "_available_fields": sorted(keys)[:60],
        }
    return summary


if __name__ == "__main__":
    s = collect()
    json.dump(s, open(os.path.join(RES, "latency_summary.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print(json.dumps(s, ensure_ascii=False, indent=2)[:3000])
    print("LATENCY_SUMMARY_DONE")
