import sys
p = "/root/autodl-tmp/edgecloud/build/run_baselines.py"
s = open(p).read()
if "add_bos=False, special=False" in s:
    print("ALREADY_PATCHED")
    sys.exit(0)
n1 = s.count(".encode(text, add_special_tokens=False)")
n2 = s.count(".encode(prompt, add_special_tokens=False)")
s = s.replace(".encode(text, add_special_tokens=False)",
              '.tokenize(text.encode("utf-8", "ignore"), add_bos=False, special=False)')
s = s.replace(".encode(prompt, add_special_tokens=False)",
              '.tokenize(prompt.encode("utf-8", "ignore"), add_bos=False, special=False)')
n3 = s.count(", add_special_tokens=False)")
assert n3 == 2, f"unexpected remaining: {n3}"
s = s.replace(", add_special_tokens=False)", ", add_bos=False, special=False)")
assert "add_special_tokens" not in s, "leftover add_special_tokens"
open(p, "w").write(s)
print(f"BASELINES_PATCHED_OK encode_text={n1} encode_prompt={n2}")
