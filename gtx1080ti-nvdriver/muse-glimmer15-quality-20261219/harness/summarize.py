#!/usr/bin/env python3
"""Tables from raw/: ab20 scores (via score.py logic), replay mechanical counters, long-context scores. summarize.py RAWDIR"""
import json, sys, glob, os, statistics, subprocess, collections
raw = sys.argv[1]
sys.argv = [sys.argv[0]]
import importlib.util
os.chdir(os.path.dirname(os.path.abspath(__file__)))
T = {t["id"]: t for t in json.load(open("tasks.json"))}
spec = importlib.util.spec_from_file_location("score_mod", "score.py")
src = open("score.py").read().split("rows = []")[0]
ns = {}; exec(src, ns); score = ns["score"]
print("## 20-task A/B")
for f in sorted(glob.glob(f"{raw}/ab20_*.jsonl")):
    rows = [json.loads(l) for l in open(f)]; by = collections.defaultdict(int); fails = []
    for r in rows:
        s, why = score(T[r["id"]], r["text"]); by[T[r["id"]]["kind"]] += s
        if not s: fails.append(f"{r['id']} ({why})")
    tg = [r["tg"] for r in rows if r.get("tg")]; gen = [r["gen_n"] for r in rows if r.get("gen_n")]
    print(os.path.basename(f), dict(by), "total", sum(by.values()), "/", len(rows), "| median tg", round(statistics.median(tg), 1) if tg else None,
          "| gen tokens total", sum(gen), "| fails:", "; ".join(fails) or "none")
print("\n## replay mechanical")
for f in sorted(glob.glob(f"{raw}/replay_*.jsonl")):
    rs = [json.loads(l) for l in open(f)]
    if not rs: continue
    n = len(rs)
    print(os.path.basename(f), "runs", n, "tool_calls", sum(r["tool_calls"] for r in rs), "denied", sum(r["denied"] for r in rs), "malformed", sum(r["malformed"] for r in rs),
          "max_steps", sum("max_steps" in r["errors"] for r in rs), "errors", sum(len(r["errors"]) for r in rs), "completion_tokens", sum(r["completion_tokens"] for r in rs),
          "wall_min", round(sum(r["wall_s"] for r in rs) / 60, 1))
print("\n## long context")
for f in sorted(glob.glob(f"{raw}/lc_*.jsonl")):
    for l in open(f):
        r = json.loads(l); t = r["timings"] or {}
        print(r["tag"], "prompt_tokens", r["prompt_tokens"], "score", f"{r['score']}/{r['n']}", "needles", r["needles"], "facts", r["facts"], "ttft_s", r["ttft_s"], "wall_s", r["wall_s"],
              "prefill tok/s", round(t.get("prompt_per_second", 0), 1), "decode tok/s", round(t.get("predicted_per_second", 0), 1), "finish", r["finish"],
              "wrong:", [k for k, v in r["per_q"].items() if not v["ok"]])
