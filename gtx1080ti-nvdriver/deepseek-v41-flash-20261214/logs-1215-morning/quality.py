# Quality check: 3 prompts, greedy (--ids/--n is greedy), reasoning off (the "</think>" non-thinking template, as speed.py).
# usage: quality.py EXE PACK GPUS OUTDIR LABEL   (EXTRA env: extra engine flags)
import sys, time, subprocess, tempfile, os, re
from pathlib import Path
W = Path("/home/dino/engines/strata-dsv41")
sys.path.insert(0, str(W / "tools" / "dsv41")); sys.path.insert(0, str(W / "tools"))
import smoke
exe, pack, gpus, outdir, label = sys.argv[1], Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4]), sys.argv[5]
outdir.mkdir(parents=True, exist_ok=True)
tok = smoke.tokenizer(pack)
BUGGY = '''def average(nums):
    total = 0
    for i in range(1, len(nums)):
        total += nums[i]
    return total / len(nums)

print(average([2, 4, 6]))   # expected 4.0, prints 3.3333333333333335
print(average([]))          # crashes'''
PROMPTS = {
    "fib": "Write a Python function that returns the nth Fibonacci number iteratively. Reply with only the code.",
    "bugfix": "This Python function has bugs. Find them and give the corrected function, with one sentence per bug "
              "explaining it. An empty list should return 0.0.\n\n```python\n" + BUGGY + "\n```",
    "explain": "In plain English, for someone who is not a programmer, explain why a refrigerator's back or underside "
               "feels warm even though the inside is cold. Keep it to one short paragraph.",
}
N = {"fib": 300, "bugfix": 500, "explain": 300}
for name, text in PROMPTS.items():
    prompt = "<｜begin▁of▁sentence｜><｜User｜>" + text + "<｜Assistant｜></think>"
    ids = tok.encode(prompt, parse_special=True)
    f = tempfile.NamedTemporaryFile("w", delete=False, suffix=".ids"); f.write(",".join(map(str, ids))); f.close()
    t = time.time()
    r = subprocess.run([exe, "--pack", str(pack), "--ids", "@" + f.name, "--n", str(N[name]), "--max-context", "4096",
                        "--gpus", gpus] + os.environ.get("EXTRA", "").split(), capture_output=True, text=True, errors="replace")
    wall = time.time() - t
    lines = (r.stdout or "").strip().splitlines()
    out = [int(x) for x in re.findall(r"-?\d+", lines[-1])] if lines else []
    reply = tok.decode(out)
    perf = [l for l in r.stderr.splitlines() if l.startswith(("prompt:", "decode:", "dspark:"))]
    (outdir / f"{label}-{name}.txt").write_text(
        f"# {label} / {name}  exit {r.returncode}  wall {wall:.1f}s  tokens {len(out)}\n# " + "\n# ".join(perf)
        + "\n\n## PROMPT\n" + text + "\n\n## REPLY\n" + reply + "\n")
    (outdir / f"{label}-{name}.stderr").write_text(r.stderr)
    print(f"== {label}/{name} exit {r.returncode} wall {wall:.1f}s tokens {len(out)} | " + " | ".join(perf), flush=True)
