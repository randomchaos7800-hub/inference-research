#!/usr/bin/env python3
"""Run one long-context task (lc*.json from build_lc.py) through /v1/chat/completions, stream it so a 10+ min prefill does not hit
a socket timeout, score each question by keyword on its 'Qn:' line. lc_run.py --base URL --kind mistral|qwen4 --task lc1_pride.json --tag T --out F"""
import argparse, json, re, time, urllib.request
ap = argparse.ArgumentParser()
ap.add_argument("--base", required=True); ap.add_argument("--kind", required=True); ap.add_argument("--task", required=True)
ap.add_argument("--tag", required=True); ap.add_argument("--out", required=True); ap.add_argument("--max-tokens", type=int, default=6000)
ap.add_argument("--think", default="default", help="off = enable_thinking false (llama.cpp chat_template_kwargs)")
ap.add_argument("--trim-chars", type=int, default=0, help="drop this many chars from the end of the book body (for fitting a smaller context)")
a = ap.parse_args()
T = json.load(open(a.task)); prompt = T["prompt"]
body = {"model": "local", "messages": [{"role": "user", "content": prompt}], "max_tokens": a.max_tokens, "temperature": 0, "seed": 1, "stream": True,
        "stream_options": {"include_usage": True}}
if a.kind == "mistral": body["reasoning_effort"] = "low"
if a.think == "off": body["chat_template_kwargs"] = {"enable_thinking": False}
if a.think == "low": body["reasoning_effort"] = "low"
t0 = time.time(); first = None; content = ""; reasoning = ""; usage = {}; timings = {}; fin = None
req = urllib.request.Request(a.base + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
with urllib.request.urlopen(req, timeout=7200) as r:
    for raw in r:
        line = raw.decode("utf8", "replace").strip()
        if not line.startswith("data:") or line == "data: [DONE]": continue
        try: j = json.loads(line[5:])
        except Exception: continue
        if j.get("usage"): usage = j["usage"]
        if j.get("timings"): timings = j["timings"]
        for ch in j.get("choices", []):
            d = ch.get("delta", {})
            if (d.get("content") or d.get("reasoning_content")) and first is None: first = time.time() - t0
            content += d.get("content") or ""; reasoning += d.get("reasoning_content") or d.get("reasoning") or ""
            fin = ch.get("finish_reason") or fin
wall = time.time() - t0
res = {}
for q in T["qs"]:
    m = re.search(rf"(?im)^\W*{q['id']}\W*[:.)\-]\s*(.*)$", content)
    line = m.group(1) if m else ""
    res[q["id"]] = dict(ok=any(k.lower() in line.lower() for k in q["kw"]), answer=line[:200])
score = sum(v["ok"] for v in res.values())
rec = dict(tag=a.tag, kind=a.kind, task=T["name"], chars=T["chars"], prompt_tokens=usage.get("prompt_tokens"), completion_tokens=usage.get("completion_tokens"),
           ttft_s=round(first, 1) if first else None, wall_s=round(wall, 1), finish=fin, timings=timings, score=score, n=len(res),
           needles=sum(res[k]["ok"] for k in res if k.startswith("N")), facts=sum(res[k]["ok"] for k in res if k.startswith("Q")),
           per_q=res, content=content, reasoning_chars=len(reasoning))
open(a.out, "a").write(json.dumps(rec) + "\n")
print(json.dumps({k: v for k, v in rec.items() if k not in ("content", "per_q", "timings")}), "\n", {k: v["ok"] for k, v in res.items()}, "\n", content[:600], flush=True)
