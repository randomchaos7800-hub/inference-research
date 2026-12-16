#!/usr/bin/env python3
# score.py RESP.jsonl... -> prints per-file pass table; writes scores.jsonl (appended). Code is run with timeout in a temp dir (python -I).
import json, sys, re, subprocess, tempfile, os, statistics
T = {t["id"]: t for t in json.load(open("tasks.json"))}
def code_of(txt):
    m = re.findall(r"```(?:python|py)?\s*\n(.*?)```", txt, re.S)
    return max(m, key=len) if m else None
def score(t, txt):
    if t["kind"] == "code":
        c = code_of(txt)
        if not c: return 0, "no code block"
        with tempfile.TemporaryDirectory() as d:
            open(d+"/sol.py", "w").write(c + "\n\n" + t["tests"] + "\nprint('OK')\n")
            try:
                r = subprocess.run(["timeout","15","bash","-c","ulimit -v 2000000; exec python3 -I sol.py"], cwd=d, capture_output=True, text=True, timeout=30)
            except Exception as e: return 0, repr(e)
            return (1, "") if r.returncode == 0 and r.stdout.strip().endswith("OK") else (0, (r.stderr or r.stdout)[-200:].strip().replace("\n"," | "))
    if t["kind"] == "math":
        m = re.findall(r"ANSWER:\s*\**\s*(-?[\d,]+)", txt)
        if not m: return 0, "no ANSWER line"
        return (1, "") if m[-1].replace(",", "") == t["answer"] else (0, f"got {m[-1]} want {t['answer']}")
    if t["kind"] == "needle":
        tl = txt.lower(); ok = [n for n in t["needles"] if n.lower() in tl]
        return (1, "") if len(ok) == len(t["needles"]) else (0, f"found {len(ok)}/{len(t['needles'])}")
rows = []
for f in sys.argv[1:]:
    for l in open(f):
        r = json.loads(l); s, why = score(T[r["id"]], r["text"])
        rows.append(dict(tag=r["tag"], model=r["model"], round=r["round"], id=r["id"], kind=T[r["id"]]["kind"], score=s, why=why, gen_n=r["gen_n"], tg=r["tg"], pp=r["pp"], err=r["err"]))
json.dump(rows, open("scores.json", "w"), indent=1)
from collections import defaultdict
by = defaultdict(lambda: defaultdict(int))
for r in rows: by[(r["model"], r["round"])][r["kind"]] += r["score"]
for k in sorted(by): print(k, dict(by[k]), "total", sum(by[k].values()))
