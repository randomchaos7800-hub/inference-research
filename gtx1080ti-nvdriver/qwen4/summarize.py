#!/usr/bin/env python3
"""Summarize llama-server logs in q4logs/ into summary.tsv.
One row per timed request (a print_timing prompt-eval/eval pair). Logs with no
timed request are kept as a row with status=no-timing plus the first error line."""
import glob, os, re, sys
d = sys.argv[1] if len(sys.argv) > 1 else "q4logs"
pe = re.compile(r"prompt eval time =\s*([\d.]+) ms /\s*(\d+) tokens.*?([\d.]+) tokens per second")
ev = re.compile(r"\beval time =\s*([\d.]+) ms /\s*(\d+) tokens.*?([\d.]+) tokens per second")
err = re.compile(r"out of memory|failed to allocate|failed to load|error:", re.I)
print("log\tn_ctx_slot\treq\tprompt_tokens\tprefill_tps\tgen_tokens\tgen_tps\tstatus")
for f in sorted([f for f in glob.glob(os.path.join(d, "*.log")) if not os.path.basename(f).startswith("smi_")]):
    name = os.path.basename(f); ctx = ""; rows = []; cur = None; first_err = ""
    for line in open(f, errors="replace"):
        m = re.search(r"n_ctx_slot = (\d+)", line)
        if m: ctx = m.group(1)
        if not first_err and err.search(line): first_err = line.strip()[:120]
        if "prompt eval time" in line:
            m = pe.search(line)
            if m: cur = (m.group(2), m.group(3))
        elif "eval time" in line and cur:
            m = ev.search(line)
            if m: rows.append(cur + (m.group(2), m.group(3))); cur = None
    if rows:
        for i, r in enumerate(rows, 1):
            print(f"{name}\t{ctx}\t{i}\t{r[0]}\t{r[1]}\t{r[2]}\t{r[3]}\tok")
    else:
        print(f"{name}\t{ctx}\t\t\t\t\t\tno-timing: {first_err}")
