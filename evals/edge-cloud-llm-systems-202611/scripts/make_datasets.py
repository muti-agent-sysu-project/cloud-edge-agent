import json, os, re, sys, glob

DS_ROOT = "/root/autodl-tmp/edgecloud/gsm8k_ds"
OUT_DIR = "/root/autodl-tmp/edgecloud/repos/edge/data"
GOLD_DIR = "/root/autodl-tmp/edgecloud/results"
GSM_INSTR = "\n\nReason step by step. End your answer with the final numeric result in the format: #### <answer>"

def chat_wrap(q):
    """Qwen 原生对话模板包裹（所有本地模式共用，保证指令跟随）"""
    return f"<|im_start|>user\n{q}<|im_end|>\n<|im_start|>assistant\n"

os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(GOLD_DIR, exist_ok=True)

def read_parquet(path):
    import pandas as pd
    return pd.read_parquet(path)

# 1) GSM8K: 100 题（固定取前 100，保证可复现）
src = "/root/autodl-tmp/edgecloud/gsm8k_test.jsonl"
rows = []
with open(src, encoding="utf-8") as f:
    for i, line in enumerate(f):
        if i >= 100:
            break
        d = json.loads(line)
        q = d["question"].strip()
        ans_full = d["answer"]
        m = re.search(r"####\s*([\-0-9\.,]+)", ans_full)
        gold = m.group(1).replace(",", "") if m else ans_full.strip().split("\n")[-1]
        rows.append({"task_id": i, "question": chat_wrap(q + GSM_INSTR), "gold": gold})
print("gsm8k rows:", len(rows))

with open(os.path.join(OUT_DIR, "gsm8k.jsonl"), "w", encoding="utf-8") as f:
    for r in rows:
        f.write(json.dumps({"question": r["question"], "task_id": r["task_id"]}, ensure_ascii=False) + "\n")
with open(os.path.join(GOLD_DIR, "gsm8k_gold.json"), "w", encoding="utf-8") as f:
    json.dump({str(r["task_id"]): r["gold"] for r in rows}, f, ensure_ascii=False)
print("gsm8k.jsonl written:", len(rows))

# 2) OpenQA: 50 题（覆盖事实/推理/写作/总结/翻译，中英文混合）
openqa = [
    "中国的五个经济特区是哪五个？请简要说明每个特区设立的年份。",
    "解释一下TCP三次握手的过程，为什么需要三次而不是两次？",
    "将下面的句子翻译成英文：他山之石，可以攻玉。",
    "光合作用和呼吸作用的区别是什么？用表格形式列出三个主要差异。",
    "What is the difference between correlation and causation? Give one real-world example.",
    "请写一段150字左右的短文，主题是「城市夜跑的注意事项」。",
    "9.11和9.9哪个大？请给出判断依据。",
    "简述量子计算与经典计算在信息表示上的本质区别。",
    "Summarize the plot of the novel 'To Kill a Mockingbird' in 3 sentences.",
    "如何在不使用额外数据结构的情况下判断一个链表是否有环？请说明思路。",
    "第二次世界大战的起止时间是什么？请列出三个主要参战国。",
    "解释什么是通货膨胀，以及央行通常用什么手段抑制通胀。",
    "Write a SQL query that finds the second-highest salary in an employees table.",
    "把这段话总结成一句话：人工智能技术在医疗影像诊断、新药研发和个性化治疗方面正在快速发展，但也带来了数据隐私和伦理方面的挑战。",
    "为什么天空是蓝色的？请用简洁的物理原理说明。",
    "用Python写一个函数，判断字符串是否为回文（忽略大小写和空格）。",
    "List three major differences between HTTP/1.1 and HTTP/2.",
    "请解释「黑天鹅事件」的含义，并举一个例子。",
    "水的三态分别是什么？水在标准大气压下的沸点是多少摄氏度？",
    "将下列数字从小到大排序并求平均值：23, 7, 45, 15, 32, 8",
    "Write a short email to a professor asking for a one-week extension on a paper deadline. Keep it polite and under 100 words.",
    "解释数据库事务的ACID四个特性。",
    "一个笼子里有鸡和兔共35个头、94只脚，问鸡和兔各多少只？请写出计算过程。",
    "简要介绍贝叶斯定理，并说明它在垃圾邮件过滤中的应用。",
    "请给「可持续城市发展」提出三条具体可行的建议。",
    "What causes the seasons on Earth? Explain briefly.",
    "解释什么是内存泄漏，举一个Python中可能导致内存泄漏的场景。",
    "把「知识就是力量」翻译成拉丁语。",
    "简述TCP和UDP的主要区别及各自适用场景。",
    "请计算：(18 + 6) × 3 − 42 ÷ 7 = ?",
    "Describe the difference between machine learning and deep learning in 3 sentences.",
    "请列出中国四大发明的名称，并各用一句话说明其历史意义。",
    "如果一艘船在静水中速度为10km/h，水流速度为4km/h，顺流航行60km需要多少小时？",
    "解释什么是「复利」，并举例说明复利与单利的区别。",
    "Write a Python function to reverse words in a sentence while keeping whitespace.",
    "简要说明DNA双螺旋结构是谁提出的，以及这一发现的意义。",
    "请评价「远程办公利大于弊」这个观点，给出两个支持和两个反对的理由。",
    "What is the time complexity of binary search? Explain why.",
    "解释计算机网络中的DNS是什么，它如何工作？",
    "一个矩形的长增加20%，宽减少20%，面积变化百分之几？请给出推导。",
    "请用「隐喻」的修辞手法写一句话描写时间。",
    "Summarize what happens during photosynthesis in 2 sentences.",
    "解释Linux中进程和线程的区别。",
    "请将这段英文翻译成中文：'The quick brown fox jumps over the lazy dog.'",
    "简述经济学中「机会成本」的概念，并举一个生活中的例子。",
    "编写一个SQL语句，查询students表中年龄大于18且按成绩降序排列的前10名。",
    "为什么冰箱能让食物保鲜时间变长？请从微生物和化学反应角度简要说明。",
    "Explain the concept of recursion with a simple factorial example in Python.",
    "请给一家咖啡店想三个有创意的中文店名，并各配一句宣传语。",
    "简要说明IPv4地址和IPv6地址的区别。",
]
assert len(openqa) == 50, len(openqa)
with open(os.path.join(OUT_DIR, "openqa.jsonl"), "w", encoding="utf-8") as f:
    for i, q in enumerate(openqa):
        f.write(json.dumps({"prompt": chat_wrap(q), "task_id": i}, ensure_ascii=False) + "\n")
print("openqa.jsonl written:", len(openqa))
