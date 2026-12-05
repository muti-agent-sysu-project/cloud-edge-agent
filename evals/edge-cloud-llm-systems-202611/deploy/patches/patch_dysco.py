import sys
E = "/root/autodl-tmp/edgecloud"

# 1) export_edge_qwen.py: Qwen3_5ForCausalLM -> AutoModelForCausalLM
p1 = f"{E}/repos/grpc_ready/qwen_9b/export_edge_qwen.py"
s = open(p1).read()
if "AutoModelForCausalLM" not in s:
    s = s.replace("from transformers import AutoTokenizer, Qwen3_5ForCausalLM",
                  "from transformers import AutoModelForCausalLM, AutoTokenizer")
    s = s.replace("full_model = Qwen3_5ForCausalLM.from_pretrained(",
                  "full_model = AutoModelForCausalLM.from_pretrained(")
    assert "Qwen3_5ForCausalLM" not in s, "export leftover"
    open(p1, "w").write(s)
    print("EXPORT_PATCHED")
else:
    print("EXPORT_ALREADY")

# 2) qwen_edge.py: Qwen3_5TextModel -> AutoModel
p2 = f"{E}/repos/grpc_ready/qwen_9b/qwen_edge.py"
s = open(p2).read()
if "from transformers import AutoModel\n" not in s:
    s = s.replace("from transformers import Qwen3_5TextModel",
                  "from transformers import AutoModel")
    s = s.replace("model = Qwen3_5TextModel.from_pretrained(",
                  "model = AutoModel.from_pretrained(")
    assert "Qwen3_5TextModel" not in s, "edge leftover"
    open(p2, "w").write(s)
    print("EDGE_PATCHED")
else:
    print("EDGE_ALREADY")

# 3) master_run.sh: keep-layers 18 -> 14 (与 run_dysco_edge.sh 的 QWEN_SPLIT_LAYERS=14 对齐)
p3 = f"{E}/build/master_run.sh"
s = open(p3).read()
if "--keep-layers 18" in s:
    s = s.replace("--keep-layers 18", "--keep-layers 14")
    open(p3, "w").write(s)
    print("MASTER_PATCHED 14")
else:
    print("MASTER_KEEP" , "14" if "--keep-layers 14" in s else "UNKNOWN")
