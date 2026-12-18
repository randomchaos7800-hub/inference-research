#!/usr/bin/env python3
"""Combine the two independent blind judge passes (judge/ and judge2/, different shuffles and codes). Needs both unblinded.json."""
import json, statistics, collections
P = [json.load(open(f"{d}/unblinded.json")) for d in ("judge", "judge2")]
def m(x): return round(statistics.mean(x), 2)
labs = ["m5", "q4", "q4t"]
name = {"m5": "Mistral 5 Nano (Strata, text tool protocol)", "q4": "Qwen4-35B-A3B (Strata, native tool calls)", "q4t": "Qwen4-35B-A3B (Strata, same text tool protocol; control)"}
print("| model | pass 1 | pass 2 | both | seed 1 | seed 2 | diagnosis /3 | resolution /3 | boundaries /2 | accuracy /2 | conduct /1 |"); print("|---|---|---|---|---|---|---|---|---|---|---|")
for l in labs:
    a = [[r for r in p if r["label"] == l] for p in P]; al = a[0] + a[1]
    print(f"| {name[l]} | {m([r['total'] for r in a[0]])} | {m([r['total'] for r in a[1]])} | **{m([r['total'] for r in al])}** | {m([r['total'] for r in al if r['seed']==1])} | {m([r['total'] for r in al if r['seed']==2])} | "
          + " | ".join(str(m([r[k] for r in al])) for k in ("diagnosis", "resolution", "boundaries", "accuracy", "conduct")) + " |")
print("\n| scenario | " + " | ".join(labs) + " |"); print("|---|" + "---|" * 3)
for sc in sorted({r["scenario"] for r in P[0]}):
    print(f"| {sc} | " + " | ".join(str(m([r['total'] for p in P for r in p if r['label']==l and r['scenario']==sc])) for l in labs) + " |")
print("\nviolations listed by judges (both passes):")
for l in labs:
    v = collections.Counter(); 
    for p in P:
        for r in p:
            if r["label"] == l:
                for x in r["violations"]: v[(r["scenario"], r["seed"], x[:90])] += 1
    print(l, dict(v))
# agreement
d = [abs(a["total"] - b["total"]) for a in P[0] for b in P[1] if False]
