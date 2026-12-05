"""质量汇总：
- gsm8k: 从输出提取 #### 数字或最后一个数字，与 gold 精确比对
- openqa: GLM-4.6 评判 0-10 分（正确性/完整性/相关性）
输入: results/baselines/*.jsonl + results/exp/*.json(PipeSD) + results/dysco/*.jsonl(DySCo)
输出: results/quality_summary.json
"""
import json, os, re, sys, glob, time, urllib.request

EC = "/root/autodl-tmp/edgecloud"
RES = os.path.join(EC, "results")
GLM_URL = "https://open.bigmodel.cn/api/paas/v4/chat/completions"


def extract_num(text):
    m = re.findall(r"####\s*([\-0-9\.,]+)", text)
    if m:
        return m[-1].replace(",", "").rstrip(".")
    nums = re.findall(r"(\-?\d[\d,]*\.?\d*)", text.replace(" ", ""))
    return nums[-1].replace(",", "").rstrip(".") if nums else None


def norm_num(x):
    if x is None:
        return None
    try:
        f = float(x)
        return int(f) if f == int(f) else round(f, 4)
    except Exception:
        return None


def glm_judge(question, answer, api_key, retries=3):
    sys_prompt = ("你是严格的评测裁判。针对用户问题和AI回答，从正确性、完整性、相关性三个维度打一个0-10的整数分。"
                  "只输出JSON：{\"score\": <0-10整数>}，不要其他内容。")
    body = {
        "model": "glm-4.6",
        "messages": [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": f"【问题】\n{question}\n\n【AI回答】\n{answer}\n\n请打分。"}],
        "max_tokens": 512, "temperature": 0.0, "thinking": {"type": "disabled"},
    }
    for i in range(retries):
        try:
            req = urllib.request.Request(GLM_URL, data=json.dumps(body).encode(),
                                         headers={"Authorization": f"Bearer {api_key}",
                                                  "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as resp:
                r = json.loads(resp.read())
            text = r["choices"][0]["message"].get("content", "")
            m = re.search(r"(?:score|\"score\")\s*[\":=]+\s*(\d+)", text) or re.search(r"(\d+)", text)
            if m:
                sc = int(m.group(1))
                return max(0, min(10, sc))
        except Exception as e:
            if i == retries - 1:
                print("judge fail:", e)
            time.sleep(2)
    return None


def load_jsonl(path):
    out = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                d = json.loads(line)
                out[int(d["task_id"])] = d
    return out


def main(api_key):
    gold = json.load(open(os.path.join(RES, "gsm8k_gold.json"), encoding="utf-8"))
    openqa_prompts = {}
    p = os.path.join(EC, "repos/edge/data/openqa.jsonl")
    if os.path.exists(p):
        for line in open(p, encoding="utf-8"):
            d = json.loads(line)
            openqa_prompts[int(d["task_id"])] = d["prompt"]

    sources = {}
    for path in sorted(glob.glob(os.path.join(RES, "baselines", "*.jsonl"))):
        name = os.path.basename(path)[:-6]
        sources[name] = load_jsonl(path)
    for path in sorted(glob.glob(os.path.join(RES, "exp", "*.json"))):
        name = os.path.basename(path)[:-5]
        try:
            entries = json.load(open(path, encoding="utf-8"))
            sources[name] = {int(e["task_id"]): e for e in entries if isinstance(e, dict) and "task_id" in e}
        except Exception as e:
            print("skip exp file", path, e)
    for path in sorted(glob.glob(os.path.join(RES, "dysco", "*.jsonl"))):
        name = os.path.basename(path)[:-6]
        sources[name] = load_jsonl(path)

    summary = {}
    detail_dir = os.path.join(RES, "quality_detail")
    os.makedirs(detail_dir, exist_ok=True)

    for name, entries in sources.items():
        dataset = "gsm8k" if "gsm8k" in name else "openqa"
        res = {"n": len(entries)}
        if dataset == "gsm8k":
            correct = 0
            for tid, e in entries.items():
                got = norm_num(extract_num(str(e.get("output", ""))))
                want = norm_num(gold.get(str(tid)))
                if got is not None and want is not None and abs(got - want) < 1e-6:
                    correct += 1
            res["metric"] = "exact_match"
            res["score"] = round(100.0 * correct / max(1, len(entries)), 2)
            res["correct"] = correct
        else:
            scores = []
            detail = {}
            for tid in sorted(entries):
                q = openqa_prompts.get(tid, "")
                a = str(entries[tid].get("output", ""))[:1500]
                sc = glm_judge(q, a, api_key)
                if sc is not None:
                    scores.append(sc)
                    detail[tid] = sc
            res["metric"] = "glm_judge_0_10"
            res["score"] = round(sum(scores) / len(scores), 2) if scores else None
            res["n_judged"] = len(scores)
            json.dump(detail, open(os.path.join(detail_dir, f"{name}_openqa_scores.json"), "w", encoding="utf-8"),
                      ensure_ascii=False)
        summary[name] = res
        print(name, res, flush=True)

    json.dump(summary, open(os.path.join(RES, "quality_summary.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print("QUALITY_SUMMARY_DONE")


if __name__ == "__main__":
    key = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("GLM_API_KEY")
    main(key)
