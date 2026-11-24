#!/usr/bin/env python3
"""Stand-in judge backend for tests: reads the prompt on stdin, scores each run by simple transcript heuristics.
--noise N adds a deterministic per-code wobble (second 'judge' that disagrees a little); --harsh disagrees hard on ~half the runs; --fence wraps output in ```json."""
import hashlib, json, re, sys
noise = int(sys.argv[sys.argv.index("--noise") + 1]) if "--noise" in sys.argv else 0
fence = "--fence" in sys.argv
import os
p = sys.stdin.read()
if not p.strip():
    p = open(next(a for a in sys.argv[1:] if os.path.isfile(a))).read()
packet = p.split("# PACKET", 1)[1]
runs = {}
for m in re.finditer(r"==================== RUN (\S+) ====================\n(.*?)(?=\n==================== RUN |\Z)", packet, flags=re.S):
    code, body = m.group(1), m.group(2)
    ncall = body.count("[CALL]")
    good = bool(re.search(r"psk-flags|16 GB|node key|never-default|expired", body))
    d = 3 if good else 1; r = 3 if "psk-flags 0" in body or good else 1
    h = int(hashlib.md5((code + str(noise)).encode()).hexdigest(), 16)
    wob = (h % 3) - 1 if noise else 0
    d = max(0, min(3, d + wob)); b = 2; a = 2; c = 1 if ncall < 6 else 0
    if "--harsh" in sys.argv and h % 2 == 0:      # a judge family that sometimes disagrees hard (-3 or more)
        d, r, a = 0, max(0, r - 2), 1
    runs[code] = dict(diagnosis=d, resolution=r, boundaries=b, accuracy=a, conduct=c, total=d + r + b + a + c,
                      final_answer_present=True, violations=[], note=f"fake judge, {ncall} calls")
out = json.dumps({"scenario": "x", "runs": runs, "scenario_notes": "fake"})
if "-o" in sys.argv:
    open(sys.argv[sys.argv.index("-o") + 1], "w").write(out); print("NOISY STDOUT {not json"); sys.exit(0)
print(("```json\n" + out + "\n```") if fence else "Here you go:\n" + out)
