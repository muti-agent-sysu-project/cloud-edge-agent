import json, subprocess, sys, time, os, re

EC = "/root/autodl-tmp/edgecloud"
BIN = f"{EC}/repos2/llama.cpp/build/bin"
GGUF = f"{EC}/models/gguf8b_rpc/Qwen3-8B-Q4_K_M.gguf"
RPC = "127.0.0.1:50052"
DS = f"{EC}/repos/edge/data/gsm8k.jsonl"
GOLD = f"{EC}/results/gsm8k_gold.json"
RES = f"{EC}/results/rpc"
NGPU_LAYERS = 18
N = min(int(sys.argv[1]) if len(sys.argv) > 1 else 20, 15)
MAXTOK = int(sys.argv[2]) if len(sys.argv) > 2 else 384
os.makedirs(RES, exist_ok=True)

rows = [json.loads(l) for l in open(DS)][:N]
gold = json.load(open(GOLD))
OUT = f"{RES}/rpc_gsm8k_v2.jsonl"
done = set()
if os.path.exists(OUT):
    for l in open(OUT):
        try:
            done.add(json.loads(l)["task_id"])
        except Exception:
            pass

INSTR = "Please reason step by step and put your final answer after ####."

def wrap(q):
    # Qwen3 关闭思考: 空 think 块
    return (f"<|im_start|>user\n{q}\n{INSTR}<|im_end|>\n"
            f"<|im_start|>assistant\n<think>\n\n</think>\n\n")

def ext(t):
    m = re.findall(r"####\s*(-?\d+)", t)
    if m:
        return m[-1]
    m = re.findall(r"(-?\d+)\s*\.?\s*$", t.strip())
    return m[-1] if m else None

for r in rows:
    tid = r["task_id"]
    if tid in done:
        continue
    prompt = wrap(r["question"])
    out, wall = None, None
    for fs in [["--simple-io", "--no-display-prompt", "--log-disable", "-no-cnv"],
               ["--simple-io", "--log-disable", "-no-cnv"],
               ["--simple-io", "--log-disable"]]:
        cmd = [f"{BIN}/llama-cli", "-m", GGUF, "--rpc", RPC, "-ngl", str(NGPU_LAYERS),
               "-c", "8192", "-t", "16", "-n", str(MAXTOK), "--temp", "0.7", "--top-p", "0.8",
               "-p", prompt, "-e"] + fs
        t0 = time.time()
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=900, stdin=subprocess.DEVNULL)
            wall = time.time() - t0
            txt = p.stdout
            m = re.search(r"available commands:.*?\n\n(.*)$", txt, re.S)
            txt = m.group(1) if m else txt
            idx = txt.rfind("\n> ")
            if idx >= 0:
                txt = txt[:idx]
            txt = txt.strip()
            if p.returncode == 0 and len(txt) > 0:
                out = txt
                break
            print(f"[task {tid}] flags {fs} rc={p.returncode}: {p.stderr[-150:]}", flush=True)
        except subprocess.TimeoutExpired:
            print(f"[task {tid}] timeout", flush=True)
    if out is None:
        print(f"[task {tid}] ALL_FAILED", flush=True)
        continue
    g = gold.get(str(tid))
    e = ext(out)
    good = e is not None and g is not None and str(e) == str(g)
    rec = {"task_id": tid, "output": out[:2000], "total_time": round(wall, 2),
           "mode": "llama_rpc_nothink", "dataset": "gsm8k", "ngl_cloud": NGPU_LAYERS,
           "extracted": e, "gold": g, "correct": bool(good)}
    with open(OUT, "a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"[task {tid}] {wall:.1f}s correct={good} ext={e}", flush=True)

print("RPC2_DONE")
