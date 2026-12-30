# Summarize runs.jsonl (this folder only).
import json, statistics as st
rows=[json.loads(l) for l in open("runs.jsonl")]
for m in ("play7b","qwen4","big"):
    r=[x for x in rows if x["model"]==m]
    tps=[x["engine_tps"] for x in r]
    print(f"{m}: {len(r)} replies, errors {sum(1 for x in r if x['error'])}, engine tok/s median {st.median(tps):.1f} (min {min(tps):.1f}, max {max(tps):.1f}), tokens {sum(x['completion_tokens'] for x in r)}")
