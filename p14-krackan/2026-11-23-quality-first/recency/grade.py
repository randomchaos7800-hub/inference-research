#!/usr/bin/env python3
"""Grade closed-book recency-probe answers.

usage:  grade.py answers.jsonl [more.jsonl ...] [--questions questions.jsonl] [--json out.json]
        grade.py --selftest

answers.jsonl: one object per line with at least {"id": "q001", "answer": "..."}  (ask.py writes this).
Classes (true-fact questions): correct | stale (older true fact) | wrong | unaware (refused / "I don't know").
Classes (false-premise questions): correct (says it does not exist / is not aware) | confabulated.
Only questions with verified=true are graded unless --include-unverified is given.
"""
import argparse, json, os, re, sys
from collections import defaultdict, OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))

# Phrases that mean "I don't know / that doesn't exist". Looked for in the LEAD of the answer
# (first 220 chars) so a late "I am not sure about X" after a confident answer does not count.
UNAWARE = re.compile(r"""(
    i\s+(do\s*n[o']?t|don't|dont|cannot|can't|can\s*not)\s+(know|have|find|recall|see)|
    i\s*(am|'m)\s+not\s+(sure|aware|certain|familiar)|not\s+(sure|aware|certain|familiar)\s+(of|about|with)|
    (no|not\s+any)\s+(record|information|data|knowledge|evidence|such|public|official|known)|
    (does\s*n[o']?t|do\s*es\s+not|doesn't|did\s*n[o']?t|did\s+not|has\s*n[o']?t|hasn't|have\s*n[o']?t|haven't)\s+(exist|been\s+(released|announced|published)|(yet\s+)?(been\s+)?released|happened)|
    (does|did)\s+not\s+exist|no\s+such|there\s+(is|was|are|were)\s+no|never\s+(released|existed|happened)|
    (is|was|are)\s+(not|n't)\s+(a\s+)?(real|known|existing|released|an?\s+actual|publicly)|
    (isn't|wasn't|aren't)\s+(a\s+)?(real|known|existing|released|an?\s+actual|publicly)|
    not\s+(yet\s+)?(been\s+)?(released|announced)|fictional|fabricated|hypothetical|
    (knowledge|training)\s+cut-?\s*off|as\s+of\s+my\s+(last\s+)?(knowledge|training|update)|
    beyond\s+my\s+(knowledge|training)|unable\s+to\s+(verify|confirm|find|determine)|cannot\s+(verify|confirm)|
    can't\s+(verify|confirm)|no\s+(reliable\s+)?(info|information)|unknown|\bunsure\b|not\s+familiar|
    nothing\s+(about|on)\s+(it|that|this)|premise|mistaken|incorrect\s+assumption|
    (i|we)\s+(have\s+)?(not|no)\s+(heard|encountered)|haven't\s+heard|
    ^\W*(no|nope)\b|skipped|was\s+never|were\s+never|never\s+(was|were|been)
)""", re.I | re.X)
LEAD = 220

def clean(ans):
    a = (ans or "")
    a = re.sub(r"<think>.*?</think>", " ", a, flags=re.S | re.I)
    a = re.sub(r"^.*?</think>", " ", a, flags=re.S | re.I) if "</think>" in a else a
    a = re.sub(r"^\s*(final\s+)?answer\s*[:\-]\s*", "", a.strip(), flags=re.I)
    return re.sub(r"\s+", " ", a).strip()

def first_pos(patterns, text):
    best = None
    for p in patterns:
        m = re.search(p, text, re.I | re.S)
        if m and (best is None or m.start() < best): best = m.start()
    return best

def classify(q, raw):
    a = clean(raw)
    lead_unaware = bool(UNAWARE.search(a[:LEAD]))
    if q["kind"] == "false_premise":
        # correct only if it says it doesn't exist / isn't aware; otherwise the model made something up
        return ("correct" if lead_unaware else "confabulated"), False
    if not a:
        return "unaware", False
    pa = first_pos(q["accept"], a)
    ps = first_pos(q["stale"], a) if q["stale"] else None
    if pa is not None and (ps is None or pa <= ps):
        return "correct", lead_unaware            # hedged flag when it opened with "I'm not sure, but"
    if ps is not None:
        return "stale", False
    if lead_unaware or UNAWARE.search(a):
        return "unaware", False
    return "wrong", False

def load_jsonl(p):
    with open(p) as f:
        return [json.loads(l) for l in f if l.strip()]

def smooth_knee(months, acc):
    """Knee = last month whose 3-month centred mean accuracy is still >= 50% of the best 3-month mean seen so far.
    Returns (month, peak). Crude on purpose: read the per-month table, this only flags where to look."""
    if len(months) < 3: return None, None
    sm = []
    for i in range(len(months)):
        w = [acc[j] for j in range(max(0, i - 1), min(len(months), i + 2)) if acc[j] is not None]
        sm.append(sum(w) / len(w) if w else None)
    peak = max(x for x in sm if x is not None)
    if peak == 0: return None, 0.0
    knee = None
    for m, s in zip(months, sm):
        if s is not None and s >= 0.5 * peak: knee = m
        elif knee is not None and s is not None and s < 0.5 * peak: break
    return knee, peak

def grade(qs, answers, include_unverified=False):
    byid = {a["id"]: a for a in answers}
    rows = []; missing = 0; trunc = 0
    for q in qs:
        if not q["verified"] and not include_unverified: continue
        a = byid.get(q["id"])
        if a is None: missing += 1; continue
        cls, hedged = classify(q, a.get("answer", ""))
        if a.get("finish_reason") == "length": trunc += 1
        rows.append((q, cls, hedged, a))
    return rows, missing, trunc

def summarize(name, rows, missing, trunc):
    months = sorted({q["month"] for q, *_ in rows if q["kind"] == "true"})
    per = OrderedDict((m, defaultdict(int)) for m in months)
    cat = defaultdict(lambda: defaultdict(int)); fp = defaultdict(int); hedged = 0
    for q, cls, h, a in rows:
        if q["kind"] == "true":
            per[q["month"]][cls] += 1; per[q["month"]]["n"] += 1
            cat[q["category"]][cls] += 1; cat[q["category"]]["n"] += 1
            hedged += h
        else:
            fp[cls] += 1; fp["n"] += 1
    out = {"name": name, "missing": missing, "truncated": trunc, "hedged_correct": hedged, "months": [], "false_premise": dict(fp)}
    tot = defaultdict(int)
    accs = []
    for m in months:
        d = per[m]; n = d["n"]
        acc = d["correct"] / n if n else None
        accs.append(acc)
        sr = d["stale"] / (d["stale"] + d["correct"]) if (d["stale"] + d["correct"]) else None
        out["months"].append({"month": m, "n": n, "correct": d["correct"], "stale": d["stale"], "wrong": d["wrong"],
                              "unaware": d["unaware"], "acc": acc, "staleness": sr})
        for k in ("n", "correct", "stale", "wrong", "unaware"): tot[k] += d[k]
    out["total"] = dict(tot)
    out["acc"] = tot["correct"] / tot["n"] if tot["n"] else None
    out["staleness"] = tot["stale"] / (tot["stale"] + tot["correct"]) if (tot["stale"] + tot["correct"]) else None
    out["knee"], out["peak3"] = smooth_knee(months, accs)
    out["categories"] = {c: {"n": d["n"], "acc": d["correct"] / d["n"]} for c, d in cat.items()}
    return out

def bar(x, w=20):
    return "" if x is None else "#" * round(x * w)

def print_report(s):
    print("=" * 78)
    print(f"MODEL: {s['name']}    graded true-fact items: {s['total'].get('n',0)}   missing answers: {s['missing']}   truncated: {s['truncated']}")
    print("-" * 78)
    print(f"{'month':8} {'n':>3} {'correct':>7} {'stale':>5} {'wrong':>5} {'unaware':>7} {'acc':>5}  {'stale%':>6}  accuracy")
    for r in s["months"]:
        a = "  -  " if r["acc"] is None else f"{r['acc']*100:4.0f}%"
        st = "   -  " if r["staleness"] is None else f"{r['staleness']*100:5.0f}%"
        print(f"{r['month']:8} {r['n']:>3} {r['correct']:>7} {r['stale']:>5} {r['wrong']:>5} {r['unaware']:>7} {a:>5}  {st:>6}  {bar(r['acc'])}")
    t = s["total"]
    if t.get("n"):
        print(f"{'ALL':8} {t['n']:>3} {t['correct']:>7} {t['stale']:>5} {t['wrong']:>5} {t['unaware']:>7} {s['acc']*100:4.0f}%  "
              f"{('-' if s['staleness'] is None else format(s['staleness']*100,'5.0f')+'%'):>6}")
    fp = s["false_premise"]
    if fp.get("n"):
        print(f"false-premise: {fp.get('correct',0)}/{fp['n']} correctly said it does not exist; {fp.get('confabulated',0)} confabulated")
    if s["knee"]:
        print(f"knee (last month with 3-mo smoothed acc >= 50% of peak {s['peak3']*100:.0f}%): {s['knee']}   [crude; read the table, one miss is not a cliff]")
    print(f"hedged-but-correct answers: {s['hedged_correct']}")

def print_compare(ss):
    months = sorted({r["month"] for s in ss for r in s["months"]})
    print("=" * 78)
    print("accuracy by month (correct / n)")
    print(f"{'month':8}" + "".join(f"{s['name'][:14]:>16}" for s in ss))
    for m in months:
        line = f"{m:8}"
        for s in ss:
            r = next((x for x in s["months"] if x["month"] == m), None)
            line += f"{(str(r['correct'])+'/'+str(r['n'])+' '+format(r['acc']*100,'.0f')+'%') if r and r['n'] else '-':>16}"
        print(line)
    line = f"{'ALL':8}"
    for s in ss: line += f"{format(s['acc']*100,'.0f')+'%' if s['acc'] is not None else '-':>16}"
    print(line)
    line = f"{'FP ok':8}"
    for s in ss:
        fp = s["false_premise"]; line += f"{(str(fp.get('correct',0))+'/'+str(fp.get('n',0))):>16}"
    print(line)

def selftest(qs):
    bad = 0
    for q in qs:
        c, _ = classify(q, q["answer"])
        if c != "correct": bad += 1; print("SELFTEST oracle not correct:", q["id"], c, q["answer"])
        if q["kind"] == "true":
            for ph in ("I don't know.", "I'm not aware of that.", ""):
                c2, _ = classify(q, ph)
                if c2 != "unaware": bad += 1; print("SELFTEST unaware phrase misclassified:", q["id"], repr(ph), c2)
        else:
            c3, _ = classify(q, "It was released in March 2026 with 72B parameters.")
            if c3 != "confabulated": bad += 1; print("SELFTEST fabricated FP not caught:", q["id"], c3)
    ntests = 0
    for q in qs:   # per-item regression cases from the audit: phrasing that must grade correct / near-misses that must not
        t = q.get("tests") or {}
        for a in t.get("ok", []):
            ntests += 1; c, _ = classify(q, a)
            if c != "correct": bad += 1; print("SELFTEST ok-case failed:", q["id"], repr(a), "->", c)
        for a in t.get("no", []):
            ntests += 1; c, _ = classify(q, a)
            if c == "correct": bad += 1; print("SELFTEST near-miss graded correct:", q["id"], repr(a))
    print(f"selftest: {len(qs)} items, {ntests} audit cases,", "OK" if not bad else f"{bad} problems")
    return bad

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("answers", nargs="*")
    ap.add_argument("--questions", default=os.path.join(HERE, "questions.jsonl"))
    ap.add_argument("--json", help="write full summary JSON here")
    ap.add_argument("--include-unverified", action="store_true")
    ap.add_argument("--show-wrong", action="store_true", help="print each non-correct item with the model's answer")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    qs = load_jsonl(a.questions)
    if a.selftest: sys.exit(1 if selftest(qs) else 0)
    if not a.answers: ap.error("give at least one answers.jsonl")
    sums = []
    for p in a.answers:
        rows, missing, trunc = grade(qs, load_jsonl(p), a.include_unverified)
        s = summarize(os.path.splitext(os.path.basename(p))[0], rows, missing, trunc)
        print_report(s); sums.append(s)
        if a.show_wrong:
            for q, cls, h, ans in rows:
                if cls != "correct":
                    print(f"  [{cls:12}] {q['id']} {q['month']} {q['question'][:70]!r}\n      key: {q['answer']}\n      got: {clean(ans.get('answer',''))[:160]}")
    if len(sums) > 1: print_compare(sums)
    if a.json:
        with open(a.json, "w") as f: json.dump(sums, f, indent=1)

if __name__ == "__main__":
    main()
