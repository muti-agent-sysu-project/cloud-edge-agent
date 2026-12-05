import sys
p = "/root/autodl-tmp/edgecloud/repos/edge/app/run_edge.py"
s = open(p).read()
old = "                self.edge_process_draft_model(prompt, task_id)\n"
if "[Patch] Task" in s:
    print("ALREADY_PATCHED")
    sys.exit(0)
new = (
    "                try:\n"
    "                    self.edge_process_draft_model(prompt, task_id)\n"
    "                except Exception as _e:\n"
    "                    self.color_print(f\"[Patch] Task {task_id} failed: {_e}. Skipping to next task.\", 3)\n"
    "                    continue\n"
)
cnt = s.count(old)
assert cnt == 1, f"unexpected matches: {cnt}"
open(p, "w").write(s.replace(old, new))
print("PATCHED_OK")
