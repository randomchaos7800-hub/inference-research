# usage: client.py OUTDIR   -- chat completions at temperature 0 against 127.0.0.1:8099; saves full replies
import json, sys, time, urllib.request, pathlib
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
BUGGY = '''def average(nums):
    total = 0
    for i in range(1, len(nums)):
        total += nums[i]
    return total / len(nums)

print(average([2, 4, 6]))   # expected 4.0, prints 3.3333333333333335
print(average([]))          # crashes'''
PROMPTS = {  # identical to ~/engines/dsv41-1214-results/quality.py
    "fib": "Write a Python function that returns the nth Fibonacci number iteratively. Reply with only the code.",
    "bugfix": "This Python function has bugs. Find them and give the corrected function, with one sentence per bug "
              "explaining it. An empty list should return 0.0.\n\n```python\n" + BUGGY + "\n```",
    "explain": "In plain English, for someone who is not a programmer, explain why a refrigerator's back or underside "
               "feels warm even though the inside is cold. Keep it to one short paragraph.",
    "speed": ("Explain, step by step, how a CPU executes an instruction: fetch, decode, execute, memory access and write-back. "
              "Cover pipelining, branch prediction, caches and out-of-order execution, with one concrete example for each. ") * 8,
}
N = {"fib": 300, "bugfix": 500, "explain": 300, "speed": 200}
for name, text in PROMPTS.items():
    body = json.dumps({"messages": [{"role": "user", "content": text}], "max_tokens": N[name], "temperature": 0,
                       "top_k": 1, "seed": 1, "cache_prompt": False}).encode()
    t = time.time()
    r = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8099/v1/chat/completions", body,
                                         {"Content-Type": "application/json"}), timeout=1500))
    m = r["choices"][0]["message"]; tm = r.get("timings", {})
    line = "prompt %d tok at %.1f tok/s | decode %d tok at %.2f tok/s | finish %s | wall %.1fs" % (
        tm.get("prompt_n", 0), tm.get("prompt_per_second", 0), tm.get("predicted_n", 0), tm.get("predicted_per_second", 0),
        r["choices"][0].get("finish_reason"), time.time() - t)
    (out / f"{name}.txt").write_text(f"# {name} | {line}\n\n## PROMPT\n{text}\n\n## REPLY\n{m.get('content') or ''}\n"
                                     + (f"\n## REASONING\n{m['reasoning_content']}\n" if m.get("reasoning_content") else ""))
    (out / f"{name}.json").write_text(json.dumps(r, indent=1))
    print(f"== {name}: {line}", flush=True)
