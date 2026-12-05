#!/usr/bin/env python
# llama.cpp RPC 层切分评测驱动：云端 rpc-server(GPU) + 端侧 llama-cli(CPU 前18层)
# 用法: rpc_driver.py <n_questions> <maxtok> <inject_delay 0|1>
import json, subprocess, sys, time, os, re

EC = "/root/autodl-tmp/edgecloud"
BIN = f"{EC}/repos2/llama.cpp/build/bin"
GGUF = f"{EC}/models/gguf8b_rpc/Qwen3-8B-Q4_K_M.gguf"
RPC = "127.0.0.1:50052"
DS = f"{EC}/repos/edge/data/gsm8k.jsonl"
GOLD = f"{EC}/results/gsm8k_gold.json"
RES = f"{EC}/results/rpc"
NGPU_LAYERS = 18          # 卸载到云端(GPU)的层数, 其余留在端侧 CPU
N = int(sys.argv[1]) if len(sys.argv) > 1 else 20
MAXTOK = int(sys.argv[2]) if len(sys.argv) > 2 else 384
os.makedirs(RES, exist_ok=True)

rows = [json.loads(l) for l in open(DS)][:N]
gold = json.load(open(GOLD))

OUT = f"{RES}/rpc_gsm8k.jsonl"
done = set()
if os.path.exists(OUT):
    for l in open(OUT):
        try:
            done.add(json.loads(l)["task_id"])
        except Exception:
            pass

def chat_wrap(q):
    return f"<|im_start|>user\n{q}<|im_end|>\n<|im_start|>assistant\n"

def extract_num(text):
    m = re.findall(r"####\s*(-?\d+)", text)
    if m:
        return m[-1]
    m = re.findall(r"(-?\d+)\s*$", text.strip())
    return m[-1] if m else None

flag_sets = [
    ["-no-cnv", "--simple-io", "--no-display-prompt", "--log-disable"],
    ["--simple-io", "--log-disable"],
    ["--log-disable"],
]

for r in rows:
    tid = r["task_id"]
    if tid in done:
        continue
    prompt = chat_wrap(r["question"] if "question" in r else r.get("prompt", r.get("input", "")))
    out, wall = None, None
    for fs in flag_sets:
        cmd = [f"{BIN}/llama-cli", "-m", GGUF, "--rpc", RPC, "-ngl", str(NGPU_LAYERS),
               "-c", "8192", "-t", "16", "-n", str(MAXTOK), "--temp", "0.7", "--top-p", "0.8",
               "-p", prompt, "-e"] + fs
        t0 = time.time()
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
            wall = time.time() - t0
            txt = p.stdout
            # 去掉 echo 回的 prompt
            idx = txt.find(prompt.replace("\n", "")[:40])
            if idx >= 0:
                txt = txt[idx + len(prompt):]
            txt = txt.strip()
            if p.returncode == 0 and len(txt) > 0:
                out = txt
                break
            print(f"[task {tid}] flags {fs} failed rc={p.returncode}: {p.stderr[-200:]}", flush=True)
        except subprocess.TimeoutExpired:
            print(f"[task {tid}] timeout", flush=True)
    if out is None:
        print(f"[task {tid}] ALL_FLAGSETS_FAILED", flush=True)
        continue
    rec = {"task_id": tid, "output": out[:2000], "total_time": round(wall, 2),
           "mode": "llama_rpc", "dataset": "gsm8k", "ngl_cloud": NGPU_LAYERS}
    with open(OUT, "a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    g = gold.get(str(tid)) or gold.get(tid)
    ok = extract_num(out) is not None and g is not None and str(extract_num(out)) == str(g)
    print(f"[task {tid}] {wall:.1f}s correct={ok} len={len(out)}", flush=True)

print("RPC_DRIVER_DONE")
