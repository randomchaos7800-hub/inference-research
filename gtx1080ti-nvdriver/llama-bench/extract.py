#!/usr/bin/env python3
"""Collect every llama-bench result row under this directory into results.tsv.
A file with no result row (hung or killed run) is listed with its exit line."""
import glob, os, re
row = re.compile(r"^\|\s*(qwen\S* \S+ \S+)[^|]*\|[^|]*\|[^|]*\|[^|]*\|[^|]*\|\s*(pp|tg)\s*(\d+)\s*\|\s*([\d.]+) ± ([\d.]+)")
print("file\tmodel\ttest\ttok_s\tsd\tnote")
for f in sorted(glob.glob("**/*", recursive=True)):
    if not os.path.isfile(f) or not f.endswith((".txt", ".log")) or f.endswith(("hwmon.log", "summary.log")): continue
    txt = open(f, errors="replace").read()
    if "llama" not in txt and "bench" not in txt: continue
    hits = [row.match(l) for l in txt.splitlines()]
    hits = [h for h in hits if h]
    for h in hits:
        print(f"{f}\t{h.group(1)}\t{h.group(2)}{h.group(3)}\t{h.group(4)}\t{h.group(5)}\t")
    if not hits and ("load_backend" in txt or "llama bench" in txt or "app/llama" in txt) and "llama-server" not in txt:
        rc = re.findall(r"^rc=\d+.*$", txt, re.M)
        print(f"{f}\t\t\t\t\tno result ({rc[-1] if rc else 'no exit line'})")
