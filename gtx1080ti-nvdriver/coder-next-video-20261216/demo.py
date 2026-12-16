# Live demo client: stream one coding test from llama-server, then run the model's fix.
import json, re, subprocess, sys, time, urllib.request
BUGGY = '''def average(nums):
    total = 0
    for i in range(1, len(nums)):
        total += nums[i]
    return total / len(nums)

print(average([2, 4, 6]))   # expected 4.0, prints 3.3333333333333335
print(average([]))          # crashes'''
PROMPT = ("This Python function has bugs. Find them and give the corrected function, with one sentence per bug "
          "explaining it. An empty list should return 0.0.\n\n```python\n" + BUGGY + "\n```")
B, D, G, C, Y, R = "\033[1m", "\033[2m", "\033[32m", "\033[36m", "\033[33m", "\033[0m"
def slow(s, d=0.012):
    for ch in s: sys.stdout.write(ch); sys.stdout.flush(); time.sleep(d)
print(f"{B}{Y}The test:{R} a function with two planted bugs.\n")
print(BUGGY.replace("\n", "\n") + "\n"); time.sleep(3)
print(f"{B}{Y}Running the buggy code first:{R}")
print(subprocess.run([sys.executable, "-c", BUGGY], capture_output=True, text=True).stdout +
      f"{D}...then ZeroDivisionError on the empty list{R}\n"); time.sleep(3)
sys.stdout.write("\033[2J\033[H"); print(f"{B}{Y}Asking Qwen3-Coder-Next 80B to find and fix them:{R}\n"); time.sleep(1)
body = json.dumps({"messages": [{"role": "user", "content": PROMPT}], "max_tokens": 600, "temperature": 0,
                   "top_k": 1, "seed": 1, "stream": True, "cache_prompt": False}).encode()
req = urllib.request.Request("http://127.0.0.1:8099/v1/chat/completions", body, {"Content-Type": "application/json"})
text, tm, t0, first = "", {}, time.time(), None
with urllib.request.urlopen(req, timeout=600) as resp:
    for raw in resp:
        line = raw.decode().strip()
        if not line.startswith("data: ") or line == "data: [DONE]": continue
        ev = json.loads(line[6:]); tm = ev.get("timings", tm)
        for ch in ev.get("choices", []):
            piece = (ch.get("delta") or {}).get("content") or ""
            if piece:
                first = first or time.time(); text += piece
                sys.stdout.write(C + piece + R); sys.stdout.flush()
wall = time.time() - t0
print(f"\n\n{B}{G}decode {tm.get('predicted_per_second', 0):.1f} tok/s{R}{D}  ({tm.get('predicted_n', 0)} tokens, "
      f"prompt {tm.get('prompt_per_second', 0):.0f} tok/s, {wall:.1f}s total){R}\n"); time.sleep(3)
m = re.search(r"```(?:python)?\n(.*?)```", text, re.S)
code = m.group(1) if m else ""
code = "\n".join(l for l in code.splitlines() if not l.strip().startswith("print("))
test = code + "\n\nprint(average([2, 4, 6]))\nprint(average([]))\n"
print(f"{B}{Y}Running the model's fix on the same two calls:{R}")
out = subprocess.run([sys.executable, "-c", test], capture_output=True, text=True)
print(G + B + (out.stdout or out.stderr) + R)
