import sys
p = "/root/autodl-tmp/edgecloud/build/run_baselines.py"
s = open(p).read()
a = 'tok.tokenize(text.encode("utf-8", "ignore"), add_bos=False, special=False)'
b = 'tok.tokenize(prompt.encode("utf-8", "ignore"), add_bos=False, special=False)'
if "tok.encode(text, add_special_tokens=False)" in s:
    print("ALREADY_REVERTED")
    sys.exit(0)
assert s.count(a) == 1 and s.count(b) == 1, f"counts {s.count(a)}/{s.count(b)}"
s = s.replace(a, "tok.encode(text, add_special_tokens=False)")
s = s.replace(b, "tok.encode(prompt, add_special_tokens=False)")
# 确认 llama_cpp 路径(model.tokenize)仍在且正确
assert s.count("model.tokenize", ) >= 2
open(p, "w").write(s)
print("HF_TOK_REVERT_OK")
