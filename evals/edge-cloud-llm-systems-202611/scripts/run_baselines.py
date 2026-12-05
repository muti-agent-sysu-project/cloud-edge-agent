"""统一基线驱动：cloud_local(7B GPU) / edge_local(0.5B CPU 2线程) / glm(GLM-4.6 API)
输出与 PipeSD exp_result 兼容的 JSONL：{task_id, output, total_time, output_length, ...}
用法: python run_baselines.py --mode cloud_local --dataset gsm8k [--limit N]
"""
import argparse, json, os, time, sys, glob

EC = "/root/autodl-tmp/edgecloud"
DATA = {
    "gsm8k": os.path.join(EC, "repos/edge/data/gsm8k.jsonl"),
    "openqa": os.path.join(EC, "repos/edge/data/openqa.jsonl"),
}
MODELS = {
    "target": sorted(glob.glob(os.path.join(EC, "models/gguf7b", "*q4_k_m*00001*.gguf")))[0],
    "draft": os.path.join(EC, "models/qwen2.5-0.5b-instruct-q4_k_m.gguf"),
}
MAXTOK = {"gsm8k": 384, "openqa": 256}
OUT_ROOT = os.path.join(EC, "results/baselines")
os.makedirs(OUT_ROOT, exist_ok=True)


def load_prompts(dataset):
    prompts = []
    with open(DATA[dataset], encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            prompts.append((int(d["task_id"]), d.get("question") or d.get("prompt")))
    return prompts


def llama_completion(model, prompt, max_tokens):
    """流式生成，返回 (text, total_time, ttft, n_completion_tokens)"""
    t0 = time.time()
    ttft = None
    chunks = []
    n_tokens = 0
    stream = model.create_completion(prompt, max_tokens=max_tokens, temperature=0.0,
                                     top_p=0.95, stop=None, stream=True)
    for part in stream:
        if ttft is None:
            ttft = time.time() - t0
        delta = part["choices"][0].get("text", "")
        if delta:
            chunks.append(delta)
    total = time.time() - t0
    text = "".join(chunks)
    n_tokens = len(model.tokenize(text.encode("utf-8", "ignore"), add_bos=False, special=False)) if text else 0
    return text, total, ttft, n_tokens


def hf_completion(model, tok, prompt, max_tokens):
    """HF transformers 流式生成（CPU/GPU 通用），返回 (text, total, ttft, n_new_tokens)"""
    import torch
    from threading import Thread
    from transformers import TextIteratorStreamer
    inputs = tok(prompt, return_tensors="pt", truncation=True, max_length=3072).to(model.device)
    streamer = TextIteratorStreamer(tok, skip_prompt=True, skip_special_tokens=True)
    gen_kwargs = dict(**inputs, max_new_tokens=max_tokens, do_sample=False,
                      streamer=streamer, pad_token_id=tok.eos_token_id)
    t0 = time.time()
    th = Thread(target=model.generate, kwargs=gen_kwargs, daemon=True)
    th.start()
    ttft = None
    chunks = []
    for piece in streamer:
        if ttft is None:
            ttft = time.time() - t0
        if piece:
            chunks.append(piece)
    th.join()
    total = time.time() - t0
    text = "".join(chunks)
    n_new = len(tok.encode(text, add_special_tokens=False)) if text else 0
    return text, total, ttft, n_new


def run_hf_mode(mode, prompts, dataset):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    if mode == "cloud_hf":
        mid = "/root/autodl-tmp/models/Qwen3-8B"
        model = AutoModelForCausalLM.from_pretrained(mid, torch_dtype=torch.bfloat16,
                                                     device_map="cuda:0", low_cpu_mem_usage=True)
    else:
        mid = "/root/autodl-tmp/models/Qwen3-4B"
        torch.set_num_threads(16)
        model = AutoModelForCausalLM.from_pretrained(mid, torch_dtype=torch.bfloat16,
                                                     device_map="cpu", low_cpu_mem_usage=True)
    model.eval()
    tok = AutoTokenizer.from_pretrained(mid)
    out_path = os.path.join(OUT_ROOT, f"{mode}_{dataset}.jsonl")
    done = set()
    if os.path.exists(out_path):
        with open(out_path, encoding="utf-8") as f:
            done = {json.loads(l)["task_id"] for l in f if l.strip()}
    fout = open(out_path, "a", encoding="utf-8")
    for tid, prompt in prompts:
        if tid in done:
            continue
        text, total, ttft, ntok = hf_completion(model, tok, prompt, MAXTOK[dataset])
        fout.write(json.dumps({
            "task_id": tid, "output": text, "total_time": round(total, 4),
            "ttft": round(ttft, 4) if ttft else None, "output_length": ntok,
            "prompt_tokens": len(tok.encode(prompt, add_special_tokens=False)),
            "mode": mode, "dataset": dataset,
        }, ensure_ascii=False) + "\n")
        fout.flush()
        print(f"[{mode}/{dataset}] task {tid}: {ntok} tok in {total:.2f}s", flush=True)
    fout.close()


def run_llama_mode(mode, prompts, dataset):
    from llama_cpp import Llama
    if mode == "cloud_local":
        model = Llama(model_path=MODELS["target"], n_gpu_layers=-1, n_threads=8,
                      n_ctx=4096, verbose=False, seed=1234)
    else:
        model = Llama(model_path=MODELS["draft"], n_gpu_layers=0, n_threads=2,
                      n_ctx=4096, verbose=False, seed=1234)
    out_path = os.path.join(OUT_ROOT, f"{mode}_{dataset}.jsonl")
    done = set()
    if os.path.exists(out_path):
        with open(out_path, encoding="utf-8") as f:
            done = {json.loads(l)["task_id"] for l in f if l.strip()}
    fout = open(out_path, "a", encoding="utf-8")
    for tid, prompt in prompts:
        if tid in done:
            continue
        text, total, ttft, ntok = llama_completion(model, prompt, MAXTOK[dataset])
        fout.write(json.dumps({
            "task_id": tid, "output": text, "total_time": round(total, 4),
            "ttft": round(ttft, 4) if ttft else None, "output_length": ntok,
            "prompt_tokens": len(model.tokenize(prompt.encode("utf-8", "ignore"), add_bos=False, special=False)),
            "mode": mode, "dataset": dataset,
        }, ensure_ascii=False) + "\n")
        fout.flush()
        print(f"[{mode}/{dataset}] task {tid}: {ntok} tok in {total:.2f}s", flush=True)
    fout.close()


GLM_URL = "https://open.bigmodel.cn/api/paas/v4/chat/completions"


def run_glm_mode(prompts, dataset):
    import urllib.request
    api_key = os.environ.get("GLM_API_KEY") or open(os.path.join(EC, "glm_key.txt")).read().strip()
    out_path = os.path.join(OUT_ROOT, f"glm_{dataset}.jsonl")
    done = set()
    if os.path.exists(out_path):
        with open(out_path, encoding="utf-8") as f:
            done = {json.loads(l)["task_id"] for l in f if l.strip()}
    fout = open(out_path, "a", encoding="utf-8")
    for tid, prompt in prompts:
        if tid in done:
            continue
        body = {
            "model": "glm-4.6",
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": MAXTOK[dataset],
            "temperature": 0.0,
            "thinking": {"type": "disabled"},
        }
        req = urllib.request.Request(GLM_URL, data=json.dumps(body).encode(),
                                     headers={"Authorization": f"Bearer {api_key}",
                                              "Content-Type": "application/json"})
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                r = json.loads(resp.read())
            total = time.time() - t0
            msg = r["choices"][0]["message"]
            text = msg.get("content", "")
            usage = r.get("usage", {})
            fout.write(json.dumps({
                "task_id": tid, "output": text, "total_time": round(total, 4),
                "ttft": None, "output_length": usage.get("completion_tokens"),
                "prompt_tokens": usage.get("prompt_tokens"), "mode": "glm", "dataset": dataset,
            }, ensure_ascii=False) + "\n")
            fout.flush()
            print(f"[glm/{dataset}] task {tid}: {usage.get('completion_tokens')} tok in {total:.2f}s", flush=True)
        except Exception as e:
            print(f"[glm/{dataset}] task {tid} FAILED: {e}", flush=True)
            time.sleep(2)
    fout.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", required=True,
                    choices=["cloud_local", "edge_local", "glm", "cloud_hf", "edge_hf"])
    ap.add_argument("--dataset", required=True, choices=["gsm8k", "openqa"])
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()
    prompts = load_prompts(args.dataset)
    if args.limit:
        prompts = prompts[: args.limit]
    if args.mode == "glm":
        run_glm_mode(prompts, args.dataset)
    elif args.mode in ("cloud_hf", "edge_hf"):
        run_hf_mode(args.mode, prompts, args.dataset)
    else:
        run_llama_mode(args.mode, prompts, args.dataset)
    print("MODE_FINISHED")
