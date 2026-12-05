import json, statistics
rows = [json.loads(l) for l in open('/root/autodl-tmp/edgecloud/results/rpc/rpc_gsm8k_v2.jsonl')]
n = len(rows)
ok = sum(1 for r in rows if r.get('correct'))
times = [r['total_time'] for r in rows]
s = {'mode': 'llama_rpc_nothink', 'n': n, 'correct': ok, 'score': round(ok / n * 100, 2),
     'metric': 'exact_match',
     'time_mean_s': round(statistics.mean(times), 2), 'time_median_s': round(statistics.median(times), 2),
     'ngl_cloud': rows[0].get('ngl_cloud')}
json.dump(s, open('/root/autodl-tmp/edgecloud/results/rpc/rpc_summary_v2.json', 'w'), ensure_ascii=False, indent=1)
print(json.dumps(s))
