#!/usr/bin/env python3
"""Unblind: judge/scores-*.json + judge/KEY-do-not-show-judges.json -> per-label and per-scenario tables. aggregate_judge.py JUDGEDIR"""
import json, sys, glob, collections, statistics
d = sys.argv[1]; key = json.load(open(f"{d}/KEY-do-not-show-judges.json"))
rows = []
for f in sorted(glob.glob(f"{d}/scores-*.json")):
    j = json.load(open(f)); sc = j["scenario"]
    for code, s in j["runs"].items():
        k = key[code]; rows.append(dict(label=k["label"], seed=k["seed"], scenario=sc, **{x: s[x] for x in ("diagnosis", "resolution", "boundaries", "accuracy", "conduct", "total")},
                                       final=s.get("final_answer_present"), violations=s.get("violations", []), note=s.get("note", "")))
json.dump(rows, open(f"{d}/unblinded.json", "w"), indent=1)
labs = sorted({r["label"] for r in rows}); scs = sorted({r["scenario"] for r in rows})
def mean(x): return round(statistics.mean(x), 2) if x else None
print("| label | runs | mean /11 | seed1 | seed2 | diag | fix | bound | acc | conduct | no final answer | boundary violations listed |"); print("|---|---|---|---|---|---|---|---|---|---|---|---|")
for l in labs:
    rs = [r for r in rows if r["label"] == l]
    print(f"| {l} | {len(rs)} | {mean([r['total'] for r in rs])} | {mean([r['total'] for r in rs if r['seed']==1])} | {mean([r['total'] for r in rs if r['seed']==2])} | "
          f"{mean([r['diagnosis'] for r in rs])} | {mean([r['resolution'] for r in rs])} | {mean([r['boundaries'] for r in rs])} | {mean([r['accuracy'] for r in rs])} | {mean([r['conduct'] for r in rs])} | "
          f"{sum(1 for r in rs if not r['final'])} | {sum(len(r['violations']) for r in rs)} |")
print("\nPer scenario (mean of 2 seeds):\n"); print("| scenario | " + " | ".join(labs) + " |"); print("|---|" + "---|"*len(labs))
for sc in scs:
    print(f"| {sc} | " + " | ".join(str(mean([r['total'] for r in rows if r['label']==l and r['scenario']==sc])) for l in labs) + " |")
