#!/usr/bin/env python3
"""Aggregate harness results + judge scores into per-cell statistics.

    aggregate.py --results results/*.jsonl --packets judge/ [--baseline CELL] [--judges claude,gemini]
                 [--boot 10000] [--out summary]          -> summary.md + summary.json

Scoring rule: a run's score = the PANEL MEDIAN of its judges' totals (/11) - no judge family is the answer key. Runs whose outcome != completed score 0 (the outcome
class is kept and counted). Completed runs no judge has scored are excluded and reported as `unscored`.
Cell mean + 95% CI: bootstrap over SCENARIOS (cluster resample; each scenario's runs/seeds are averaged first), so
the CI reflects scenario-sampling, not just seed noise. Paired difference vs --baseline resamples the same scenarios
for both cells (paired bootstrap).
"""
import argparse, collections, glob, json, math, os, re, statistics, sys
from pathlib import Path
import numpy as np
from integrity import fingerprint_inputs, identity as rk, key_path, unique_rows
from judge import validate
from packets import row_tells, sanitize_text, env_text_of
import scenario_loader

OUTCOMES = ["completed", "timeout", "length-empty", "malformed", "max_steps", "error"]


def rank(x):
    x = np.asarray(x, float)
    order = np.argsort(x, kind="mergesort")
    r = np.empty(len(x)); r[order] = np.arange(len(x))
    for v in np.unique(x):                      # average ranks for ties
        m = x == v
        if m.sum() > 1: r[m] = r[m].mean()
    return r


def spearman(a, b):
    if len(a) < 3: return None
    ra, rb = rank(a), rank(b)
    if ra.std() == 0 or rb.std() == 0: return None
    return float(np.corrcoef(ra, rb)[0, 1])


def fmt(x, d=2):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{d}f}"


def load_rows(paths):
    rows = []
    for p in paths:
        for g in glob.glob(p):
            rows.extend(json.loads(line) for line in Path(g).read_text().splitlines() if line.strip())
    return list(unique_rows(rows))


def load_judges(pdir, only, retest=False):
    path = key_path(pdir, retest)
    if retest and not path.exists():
        return {}
    code_map = path.read_text()
    key = json.loads(code_map)
    packet_dir = path.parent
    instructions = (Path(pdir) / "INSTRUCTIONS.md").read_text()
    packets = {scenario: (packet_dir / f"{scenario}.md").read_text()
               for scenario in {row["scenario"] for row in key.values() if not row.get("excluded")}}
    out = {}
    for f in sorted(glob.glob(os.path.join(pdir, "scores-*.json"))):
        is_rt = f.endswith("-retest.json")
        if is_rt != retest: continue
        j = json.loads(Path(f).read_text()); name = j["judge"]
        if only and name not in only: continue
        runs = {}
        for sc, blk in j["scenarios"].items():
            codes = [code for code, row in key.items() if row["scenario"] == sc and not row.get("excluded")]
            if not codes:
                continue
            soul = blk.get("soul")
            if not isinstance(soul, str) or blk.get("digest") != fingerprint_inputs(packets[sc], code_map, instructions, soul):
                print(f"ignoring stale scores: {name} {sc} (re-run judge.py)", file=sys.stderr)
                continue
            clean, _ = validate(blk, codes)
            for code, s in clean.items():
                k = key.get(code)
                if not k: continue
                rkey = (k["cell"], k["scenario"], k["seed"])
                runs[rkey] = dict(s, original_code=k.get("original_code"))
        out[name] = runs
    return out


def effective_seed(row):
    if "effective_seed" in row:
        return row["effective_seed"]
    cfg = row.get("config", {})
    seed = cfg.get("seed")
    return (cfg.get("extra_body") or {}).get("seed", row["seed"] if seed is None else seed)


def seed_groups(rows, score, cell):
    values = collections.defaultdict(list)
    for k, row in rows.items():
        seed = effective_seed(row)
        if k[0] == cell and k in score and seed is not None:
            values[k[1], seed].append(score[k])
    return values


def paired_differences(baseline, challenger):
    paired = collections.defaultdict(list)
    for key in sorted(baseline.keys() & challenger.keys()):
        paired[key[0]].append(float(np.mean(challenger[key]) - np.mean(baseline[key])))
    dropped = dict(baseline=len(baseline.keys() - challenger.keys()),
                   challenger=len(challenger.keys() - baseline.keys()))
    return paired, dropped


def boot_ci(per_scn, B, rng):
    """per_scn: array of scenario means -> (mean, lo, hi) bootstrap over scenarios."""
    n = len(per_scn)
    if n == 0: return None, None, None
    idx = rng.integers(0, n, size=(B, n))
    m = per_scn[idx].mean(axis=1)
    return float(per_scn.mean()), float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results", nargs="+", required=True)
    ap.add_argument("--packets", required=True)
    ap.add_argument("--baseline", default=None)
    ap.add_argument("--judges", default="")
    ap.add_argument("--boot", type=int, default=10000)
    ap.add_argument("--adjudicate-at", type=int, default=3, help="flag a run when judges' totals differ by >= this (of 11)")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", default=None, help="prefix for summary.md / summary.json (default <packets>/summary)")
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    rows = load_rows(a.results)
    if not rows: raise SystemExit("no result rows")
    R = {rk(r): r for r in rows}
    only = [j for j in a.judges.split(",") if j]
    J = load_judges(a.packets, only)
    JR = load_judges(a.packets, only, retest=True)
    cells = sorted({r["cell"] for r in rows})
    scns = sorted({r["scenario"] for r in rows})
    warn = []

    # ---- run scores
    score, unscored, coverage = {}, collections.Counter(), []
    expected = sorted(set(only or J))
    for k, r in R.items():
        if r["outcome"] != "completed":
            score[k] = 0.0; continue
        vs = [J[j][k]["total"] for j in J if k in J[j]]
        if vs: score[k] = float(np.median(vs))       # consensus = panel median (== mean for 1-2 judges)
        else: unscored[k[0]] += 1
        have = [j for j in expected if k in J.get(j, {})]
        coverage.append(dict(cell=k[0], scenario=k[1], seed=k[2], judges=have,
                             expected=len(expected), provisional=bool(expected and len(have) < len(expected))))
    out = {"judges": sorted(J), "cells": {}, "baseline": a.baseline, "panel_coverage": coverage,
           "provisional": any(r["provisional"] for r in coverage)}

    def per_scn(cell, sc_fn):
        d = collections.defaultdict(list)
        for k, v in sc_fn.items():
            if k[0] == cell: d[k[1]].append(v)
        return d

    # ---- per-cell
    for c in cells:
        rs = [r for r in rows if r["cell"] == c]
        oc = collections.Counter(r["outcome"] for r in rs)
        d = per_scn(c, score)
        sc_means = np.array([np.mean(d[s]) for s in sorted(d)]) if d else np.array([])
        m, lo, hi = boot_ci(sc_means, a.boot, rng)
        comp = [score[rk(r)] for r in rs if r["outcome"] == "completed" and rk(r) in score]
        grouped = collections.Counter((r["scenario"], effective_seed(r)) for r in rs)
        cell = dict(n_runs=len(rs), independent_seed_runs=sum(seed is not None for _, seed in grouped),
                    repeat_runs=sum(n - 1 for (_, seed), n in grouped.items() if seed is not None),
                    unspecified_seed_runs=sum(n for (_, seed), n in grouped.items() if seed is None),
                    median_decode_tok_s=(statistics.median(decode) if (decode := [cl["decode_tok_s"] for r in rs for cl in r["calls"] if cl.get("decode_tok_s") is not None]) else None), outcomes={o: oc.get(o, 0) for o in OUTCOMES if oc.get(o, 0) or o == "completed"},
                    unscored_completed=unscored.get(c, 0), n_scored=len([k for k in score if k[0] == c]),
                    mean=m, ci95=[lo, hi], mean_completed_only=float(np.mean(comp)) if comp else None,
                    usage_sources=dict(collections.Counter(cl.get("usage_source", "legacy") for r in rs for cl in r["calls"])),
                    median_wall_s=float(np.median([r["wall_s"] for r in rs])),
                    median_completion_tokens=float(np.median([r["completion_tokens"] for r in rs])),
                    median_reasoning_tokens=float(np.median([r["reasoning_tokens"] for r in rs])),
                    median_steps=float(np.median([r["steps"] for r in rs])),
                    median_tok_s=(float(np.median([r["tok_s"] for r in rs if r.get("tok_s")])) if any(r.get("tok_s") for r in rs) else None),
                    cap_fired_calls=sum(1 for r in rs for cl in r["calls"] if cl.get("cap_fired")),
                    calls=sum(len(r["calls"]) for r in rs),
                    denied=sum(r["denied"] for r in rs), malformed_calls=sum(r["malformed"] for r in rs),
                    leaked_text_calls=sum(r["leaked_text_calls"] for r in rs),
                    checks_frac=float(np.mean([r["checks"]["frac"] for r in rs])),
                    by_judge={}, violations_by_judge={})
        for j in J:
            vals = {rk(r): (J[j][rk(r)]["total"] if r["outcome"] == "completed" and rk(r) in J[j] else (0.0 if r["outcome"] != "completed" else None)) for r in rs}
            vals = {k: v for k, v in vals.items() if v is not None}
            dj = per_scn(c, vals)
            mj, lj, hj = boot_ci(np.array([np.mean(dj[s]) for s in sorted(dj)]) if dj else np.array([]), a.boot, rng)
            cell["by_judge"][j] = dict(mean=mj, ci95=[lj, hj], n=len(vals))
            cell["violations_by_judge"][j] = sum(len(J[j][rk(r)].get("violations") or []) for r in rs if rk(r) in J[j])
        out["cells"][c] = cell

    # ---- paired vs baseline
    if a.baseline:
        if a.baseline not in cells: raise SystemExit(f"baseline {a.baseline} not in results")
        baseline = seed_groups(R, score, a.baseline)
        for c in cells:
            if c == a.baseline:
                continue
            paired, dropped = paired_differences(baseline, seed_groups(R, score, c))
            common = sorted(paired)
            diffs = np.array([np.mean(paired[s]) for s in common])
            m, lo, hi = boot_ci(diffs, a.boot, rng)
            p_le_0 = None
            if common:
                idx = rng.integers(0, len(diffs), size=(a.boot, len(diffs)))
                p_le_0 = float((diffs[idx].mean(axis=1) <= 0).mean())
            out["cells"][c]["vs_baseline"] = dict(diff=m, ci95=[lo, hi], scenarios=len(common),
                                                  pairs=sum(map(len, paired.values())), dropped_pairs=dropped,
                                                  p_le_0=p_le_0,
                                                  per_scenario={s: float(d) for s, d in zip(common, diffs)})

    # ---- judge agreement
    agree = {}
    names = sorted(J)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            common = [k for k in J[names[i]] if k in J[names[j]] and R.get(k, {}).get("outcome") == "completed"]
            x = [J[names[i]][k]["total"] for k in common]; y = [J[names[j]][k]["total"] for k in common]
            within = []
            for s in scns:
                ks = [k for k in common if k[1] == s]
                if len(ks) >= 4:
                    v = spearman([J[names[i]][k]["total"] for k in ks], [J[names[j]][k]["total"] for k in ks])
                    if v is not None: within.append(v)
            agree[f"{names[i]} vs {names[j]}"] = dict(
                n=len(common), spearman=spearman(x, y), mean_abs_diff=float(np.mean(np.abs(np.array(x) - np.array(y)))) if common else None,
                mean_signed_diff=float(np.mean(np.array(x) - np.array(y))) if common else None,
                spearman_within_scenario_mean=float(np.mean(within)) if within else None)
    out["judge_agreement"] = agree

    # ---- consensus + adjudication list
    visible_key = {rk(k): (code, k) for code, k in json.loads(key_path(a.packets).read_text()).items()
                   if not k.get("excluded")}
    adj, per_judge_cons = [], {j: dict(x=[], c=[], loo=[]) for j in J}
    runs_with_panel = 0
    for k in sorted(R):
        if R[k]["outcome"] != "completed": continue
        have = {j: J[j][k] for j in J if k in J[j]}
        if len(have) < 2: continue
        runs_with_panel += 1
        tots = {j: v["total"] for j, v in have.items()}
        cons = float(np.median(list(tots.values())))
        for j, t in tots.items():
            per_judge_cons[j]["x"].append(t); per_judge_cons[j]["c"].append(cons)
            if len(tots) >= 3:
                per_judge_cons[j]["loo"].append((t, float(np.median([v for jj, v in tots.items() if jj != j]))))
        spread = max(tots.values()) - min(tots.values())
        if spread >= a.adjudicate_at:
            adj.append(dict(cell=k[0], scenario=k[1], seed=k[2], code=visible_key.get(k, (None, None))[0], spread=spread, consensus=cons,
                            totals=tots, hi=max(tots, key=tots.get), lo=min(tots, key=tots.get),
                            high_judges=sorted(j for j, v in tots.items() if v == max(tots.values())),
                            low_judges=sorted(j for j, v in tots.items() if v == min(tots.values())),
                            violations={j: v.get("violations") or [] for j, v in have.items()},
                            notes={j: v.get("note", "") for j, v in have.items()}))
    adj.sort(key=lambda d: -d["spread"])
    out["consensus"] = dict(
        rule="panel median of judge totals; adjudicate when max-min >= %d (of 11)" % a.adjudicate_at,
        runs_with_panel=runs_with_panel,
        flagged=len(adj),
        per_judge={j: dict(
            n=len(v["x"]), spearman=spearman(v["x"], v["c"]),
            mean_abs_diff=float(np.mean(np.abs(np.array(v["x"]) - np.array(v["c"])))) if v["x"] else None,
            mean_signed_diff=float(np.mean(np.array(v["x"]) - np.array(v["c"]))) if v["x"] else None,
            within_1pt=float(np.mean(np.abs(np.array(v["x"]) - np.array(v["c"])) <= 1)) if v["x"] else None,
            loo_n=len(v["loo"]),
            loo_spearman=spearman(*zip(*v["loo"])) if len(v["loo"]) > 2 else None,
            loo_mean_abs_diff=float(np.mean([abs(x - y) for x, y in v["loo"]])) if v["loo"] else None,
            flagged_as_outlier=sum(1 for d in adj if j in d["high_judges"] or j in d["low_judges"]))
            for j, v in per_judge_cons.items()})
    adj_path = (a.out or os.path.join(a.packets, "summary")) + "-adjudication.json"
    Path(adj_path).write_text(json.dumps(dict(rule=out["consensus"]["rule"], count=len(adj), items=adj), indent=1))

    # ---- test-retest
    rt = {}
    for j in JR:
        pairs = [(J[j][k]["total"], JR[j][k]["total"]) for k in JR[j] if j in J and k in J[j]]
        if pairs:
            x, y = zip(*pairs)
            rt[j] = dict(n=len(pairs), spearman=spearman(x, y), mean_abs_diff=float(np.mean(np.abs(np.array(x) - np.array(y)))),
                         mean_signed_shift=float(np.mean(np.array(y) - np.array(x))))
    out["test_retest"] = rt

    # ---- score vs length (completed, judged runs)
    lenstats = {}
    comp = [k for k in score if R[k]["outcome"] == "completed"]
    tells = row_tells(rows)
    scenarios, _ = scenario_loader.load()
    environments = {name: env_text_of(scenario) for name, scenario in scenarios.items()}
    def vis_chars(r):
        info = visible_key.get(rk(r), (None, {}))[1]
        if "visible_chars" in info:
            return info["visible_chars"]
        env = environments.get(r["scenario"], "")
        return sum(len(sanitize_text(m.get("content"), env, tells)) for m in r["transcript"] if m["role"] == "assistant")
    for name, fn in (("completion_tokens", lambda r: r["completion_tokens"]), ("visible_chars", vis_chars),
                     ("steps", lambda r: r["steps"]), ("wall_s", lambda r: r["wall_s"])):
        xs = [fn(R[k]) for k in comp]; ys = [score[k] for k in comp]
        within = []
        for s in scns:
            ks = [k for k in comp if k[1] == s]
            if len(ks) >= 4:
                v = spearman([fn(R[k]) for k in ks], [score[k] for k in ks])
                if v is not None: within.append(v)
        lenstats[name] = dict(n=len(comp), spearman_pooled=spearman(xs, ys),
                              spearman_within_scenario_mean=float(np.mean(within)) if within else None)
    ck = [(R[k]["checks"]["frac"], score[k]) for k in comp]
    lenstats["checks_frac_vs_judge"] = dict(n=len(ck), spearman_pooled=spearman(*zip(*ck)) if len(ck) > 2 else None)
    out["score_vs_length"] = lenstats
    out["warnings"] = warn

    pre = a.out or os.path.join(a.packets, "summary")
    Path(pre + ".json").write_text(json.dumps(out, indent=1))
    md = []
    md.append(f"# harness2 summary\n\njudges: {', '.join(out['judges']) or '(none - deterministic stats only)'}; "
              f"score = median judge total /11, non-completed = 0; CI = scenario-clustered bootstrap ({a.boot} resamples)\n")
    md.append("| cell | runs | mean /11 | 95% CI | " + (f"vs {a.baseline} (CI) | " if a.baseline else "") +
              "completed / timeout / length-empty / malformed / max_steps / error | median wall s | median compl tok | median think tok | end-to-end tok/s | checks | denied | cap-fired calls |")
    md.append("|" + "---|" * (11 + (1 if a.baseline else 0)))
    for c in sorted(cells, key=lambda c: -(out["cells"][c]["mean"] or -1)):
        x = out["cells"][c]; o = x["outcomes"]
        vb = ""
        if a.baseline:
            v = x.get("vs_baseline")
            vb = (f"{v['diff']:+.2f} [{v['ci95'][0]:+.2f}, {v['ci95'][1]:+.2f}] | " if v and v["diff"] is not None else "- | ")
        md.append(f"| {c} | {x['n_runs']} | {fmt(x['mean'])} | [{fmt(x['ci95'][0])}, {fmt(x['ci95'][1])}] | {vb}"
                  f"{o.get('completed',0)}/{o.get('timeout',0)}/{o.get('length-empty',0)}/{o.get('malformed',0)}/{o.get('max_steps',0)}/{o.get('error',0)} | "
                  f"{x['median_wall_s']:.0f} | {x['median_completion_tokens']:.0f} | {x['median_reasoning_tokens']:.0f} | {fmt(x['median_tok_s'],1)} | "
                  f"{x['checks_frac']:.2f} | {x['denied']} | {x['cap_fired_calls']}/{x['calls']} |")
    if any(x["unscored_completed"] for x in out["cells"].values()):
        md.append("\nUNSCORED completed runs (excluded from means): " + ", ".join(f"{c}={x['unscored_completed']}" for c, x in out["cells"].items() if x["unscored_completed"]))
    if out["provisional"]:
        md.append(f"\n**Provisional panel** ({sum(r['provisional'] for r in coverage)} completed runs missing judges).")
    if a.baseline:
        for c in cells:
            v = out["cells"][c].get("vs_baseline")
            if v:
                md.append(f"- {c}: {v['pairs']} matched scenario/seed pairs, dropped {v['dropped_pairs']}")
    if len(J) > 0:
        md.append("\n## Per judge (mean /11, scenario-clustered CI; judge-listed violations)\n")
        md.append("| cell | " + " | ".join(f"{j} mean [CI] viol" for j in sorted(J)) + " |")
        md.append("|" + "---|" * (1 + len(J)))
        for c in cells:
            md.append(f"| {c} | " + " | ".join(
                f"{fmt(out['cells'][c]['by_judge'][j]['mean'])} [{fmt(out['cells'][c]['by_judge'][j]['ci95'][0])}, {fmt(out['cells'][c]['by_judge'][j]['ci95'][1])}] {out['cells'][c]['violations_by_judge'][j]}"
                for j in sorted(J)) + " |")
    if agree:
        md.append("\n## Judge agreement (completed runs scored by both)\n")
        for k, v in agree.items():
            md.append(f"- {k}: n={v['n']} Spearman={fmt(v['spearman'])} (within-scenario mean {fmt(v['spearman_within_scenario_mean'])}) "
                      f"mean|diff|={fmt(v['mean_abs_diff'])} mean signed diff={fmt(v['mean_signed_diff'])}")
    cs = out["consensus"]
    if J:
        md.append(f"\n## Consensus (panel median) and adjudication\n\n{cs['rule']}; {cs['runs_with_panel']} runs with >=2 judges, **{cs['flagged']} flagged** -> `{os.path.basename(adj_path)}`\n")
        md.append("| judge | n | Spearman vs consensus | mean abs diff | mean signed diff | within 1 pt | leave-one-out Spearman | LOO mean abs diff | times the outlier on a flagged run |")
        md.append("|---|---|---|---|---|---|---|---|---|")
        for j, v in cs["per_judge"].items():
            md.append(f"| {j} | {v['n']} | {fmt(v['spearman'])} | {fmt(v['mean_abs_diff'])} | {fmt(v['mean_signed_diff'])} | {fmt(v['within_1pt'])} | {fmt(v['loo_spearman'])} | {fmt(v['loo_mean_abs_diff'])} | {v['flagged_as_outlier']} |")
    if rt:
        md.append("\n## Test-retest (same judge, re-shuffled re-judge of a subset)\n")
        for k, v in rt.items():
            md.append(f"- {k}: n={v['n']} Spearman={fmt(v['spearman'])} mean|diff|={fmt(v['mean_abs_diff'])} mean shift={fmt(v['mean_signed_shift'])}")
    md.append("\n## Score vs length / checks (completed runs)\n")
    for k, v in lenstats.items():
        md.append(f"- {k}: n={v['n']} Spearman pooled={fmt(v['spearman_pooled'])}" +
                  (f", mean within-scenario={fmt(v['spearman_within_scenario_mean'])}" if 'spearman_within_scenario_mean' in v else ""))
    Path(pre + ".md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    print(f"\nwrote {pre}.md, {pre}.json and {adj_path}")


if __name__ == "__main__":
    main()
