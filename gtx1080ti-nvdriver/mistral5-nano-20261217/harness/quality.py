#!/usr/bin/env python3
"""Quick sanity check: 4 chat prompts against a running llama-server, outputs saved verbatim.
The coding answer is extracted and run against 8 fixed asserts in a separate python -I process.
Usage: python3 -I quality.py PORT OUT.json [effort]
"""
import json, re, subprocess, sys, tempfile, time, urllib.request

PORT, OUT = sys.argv[1], sys.argv[2]
EFFORT = sys.argv[3] if len(sys.argv) > 3 else "low"
PROMPTS = [
    ("fact", "What is the capital of Australia? Answer in one word."),
    ("arith", "A train leaves at 14:35 and arrives at 17:10 the same day. How many minutes is the trip? Give the number."),
    ("translate", "Translate into French: \"The dog is sleeping under the kitchen table.\""),
    ("code", "Write a Python function is_balanced(s: str) -> bool that returns True when every bracket in s "
             "((), [], {}) is correctly matched and nested, ignoring all other characters. "
             "Reply with one ```python code block and nothing else."),
]
TESTS = """
assert is_balanced("") is True
assert is_balanced("a(b)c") is True
assert is_balanced("([]{})") is True
assert is_balanced("([)]") is False
assert is_balanced("((") is False
assert is_balanced("))((") is False
assert is_balanced("{[()()]}x") is True
assert is_balanced("}") is False
print("TESTS PASS")
"""

def chat(text):
    body = {"messages": [{"role": "user", "content": text}], "max_tokens": 2048, "temperature": 1.0,
            "top_p": 1.0, "min_p": 0.005, "seed": 42, "chat_template_kwargs": {"reasoning_effort": EFFORT}}
    req = urllib.request.Request("http://127.0.0.1:%s/v1/chat/completions" % PORT, json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    t = time.time()
    r = json.load(urllib.request.urlopen(req, timeout=1800))
    return r, time.time() - t

res = []
for name, text in PROMPTS:
    r, dt = chat(text)
    m = r["choices"][0]["message"]
    row = {"name": name, "prompt": text, "effort": EFFORT, "content": m.get("content"),
           "reasoning_content": m.get("reasoning_content"), "finish_reason": r["choices"][0]["finish_reason"],
           "usage": r.get("usage"), "timings": r.get("timings"), "wall_s": round(dt, 1)}
    if name == "code":
        code = re.search(r"```(?:python)?\n(.*?)```", m.get("content") or "", re.S)
        if code:
            with tempfile.TemporaryDirectory() as d:
                p = subprocess.run([sys.executable, "-I", "-c", code.group(1) + "\n" + TESTS], cwd=d,
                                   capture_output=True, text=True, timeout=30)
            row["test_result"] = (p.stdout + p.stderr).strip()[-600:]
        else:
            row["test_result"] = "no code block found"
    res.append(row)
    print("==", name, "|", row["finish_reason"], "|", (row["usage"] or {}).get("completion_tokens"), "tok |",
          dt, "s\n", (row["content"] or "")[:800], "\n", row.get("test_result", ""), flush=True)
json.dump(res, open(OUT, "w"), indent=1, ensure_ascii=False)
