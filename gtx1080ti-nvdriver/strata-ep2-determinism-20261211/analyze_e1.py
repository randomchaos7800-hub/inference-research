#!/usr/bin/env python3
import json, glob, os, statistics as st, sys
rows = []
for f in sorted(glob.glob("e1/result-*.json"), key=os.path.getmtime):
    r = json.load(open(f)); tag = r["tag"]
    by = {}
    for x in r["runs"]: by.setdefault(x["kind"], []).append(x)
    uniq = {k: len(set(x["sha"] for x in v)) for k, v in by.items()}
    tg = [x["tg"] for x in r["runs"]]
    rows.append((tag, r["mtp"], r["env"], uniq, round(st.median(tg), 1) if tg else None, r.get("status")))
print("| session | MTP | env/args | unique outputs of 5 (prose / code / count) | median decode tok/s |\n|---|---|---|---|---|")
for tag, mtp, env, u, tg, s in rows:
    print(f"| {tag} | {'on' if mtp else 'off'} | {' '.join(k+'='+v for k,v in env.items()) or 'none (default)'} | {u.get('prose')} / {u.get('code')} / {u.get('count')} | {tg} |" + ("" if s == "ok" else f" {s}"))
