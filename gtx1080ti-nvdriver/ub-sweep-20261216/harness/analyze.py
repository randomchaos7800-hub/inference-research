#!/usr/bin/env python3
"""analyze.py RESULT.json [...] -> markdown tables: per -ub setting, medians over rounds, spread, VRAM per card."""
import json, os, re, sys, statistics as st

def mem(log):
    out = {}
    try:
        t = open(log, encoding="utf-8", errors="replace").read()
    except OSError:
        return out
    for dev, total, free, self_ in re.findall(r"- (CUDA\d) \(.*?\)\s*\|\s*(\d+) =\s*(\d+) \+ \(\s*(\d+) =", t):
        out[dev] = (int(self_), int(free))
    err = [l.strip() for l in t.splitlines() if re.search(r"out of memory|failed to allocate|cudaMalloc failed|failed to load model|error", l, re.I) and "planned" not in l]
    return out, err

def fmt(xs):
    return "/".join("%.2f" % x for x in xs)

for path in sys.argv[1:]:
    r = json.load(open(path))
    logdir = os.path.splitext(path)[0] + "_logs"
    print("\n### %s  (%s, ctx %d, flags: %s)\n" % (os.path.basename(os.path.dirname(path)), r["model"]["name"], r["context"], r["engine"]["extra_flags"]))
    by = {}
    for run in r["runs"]:
        log = os.path.join(logdir, "%02d_%s.log" % (run["order"], run["arm"]))
        m, err = mem(log)
        by.setdefault(run["arm"], []).append((run, m, err))
    depth = None
    for runs in by.values():
        for run, _, _ in runs:
            if run["prefill_tps"]:
                depth = next(iter(run["prefill_tps"]))
    base = None
    rows = []
    for arm in sorted(by, key=lambda a: int(a[2:])):
        ok = [(x, m) for x, m, e in by[arm] if x["status"] == "ok"]
        fails = [(x, e) for x, m, e in by[arm] if x["status"] != "ok"]
        if not ok:
            rows.append((arm, None, fails, by[arm]))
            continue
        d0 = [x["decode_tps"]["0"] for x, _ in ok]
        pf = [x["prefill_tps"][depth] for x, _ in ok]
        dd = [x["decode_tps"][depth] for x, _ in ok]
        vr = [m for _, m in ok if m]
        rows.append((arm, dict(d0=d0, pf=pf, dd=dd, vr=vr, ok=ok), fails, by[arm]))
        if arm == "ub512":
            base = (st.median(d0), st.median(pf), st.median(dd))
    print("| -ub | loads ok | decode empty ctx tok/s (median; rounds) | spread | prefill %s tok/s (median; rounds) | spread | decode at %s tok/s (median) | vs ub512 decode / prefill | VRAM used card0 / card1 MiB (free) |" % (depth, depth))
    print("|---|---|---|---|---|---|---|---|---|")
    for arm, d, fails, allr in rows:
        n = len(allr)
        if d is None:
            print("| %s | 0/%d | %s | | | | | | |" % (arm[2:], n, "; ".join("%s%s" % (x["status"], (": " + x.get("error", "")) if x.get("error") else "") for x, _ in fails)))
            continue
        sp = lambda xs: (max(xs) - min(xs)) / st.mean(xs) * 100
        md0, mpf, mdd = st.median(d["d0"]), st.median(d["pf"]), st.median(d["dd"])
        rel = ("%+.1f%% / %+.1f%%" % ((md0 / base[0] - 1) * 100, (mpf / base[1] - 1) * 100)) if base else "n/a"
        v = d["vr"][0] if d["vr"] else {}
        vs = " / ".join("%d (%d)" % v[k] for k in sorted(v)) if v else "n/a"
        print("| %s | %d/%d | **%.2f** (%s) | %.1f%% | **%.0f** (%s) | %.1f%% | %.2f (%s) | %s | %s |" % (
            arm[2:], len(d["ok"]), n, md0, fmt(d["d0"]), sp(d["d0"]), mpf, "/".join("%.0f" % x for x in d["pf"]), sp(d["pf"]), mdd, fmt(d["dd"]), rel, vs))
    print("\nWithin-load decode samples (3 x 128 tokens at empty context), per load in run order:")
    for run in r["runs"]:
        print("- %02d %s %s: %s %s" % (run["order"], run["arm"], run["role"], run["status"], run["decode_samples"].get("0", "")))
    fails = [(a, x, e) for a, *_ in [(k,) for k in by] for x, m, e in by[a] if x["status"] != "ok"]
    if fails:
        print("\nFailures:")
        for a, x, e in fails:
            print("- %02d %s: %s %s | log: %s" % (x["order"], a, x["status"], x.get("error", ""), " || ".join(e[-3:])))
