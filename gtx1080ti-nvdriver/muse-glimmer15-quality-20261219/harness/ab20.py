#!/usr/bin/env python3
"""20-task A/B (code with hidden tests, exact-answer math, needle summaries), same tasks/scorer as iq3xxs-20261211/task-ab.
ab20.py --base URL --kind mistral|qwen4 --think on|off --tag TAG --out FILE.jsonl [--temp 0] [--seed 1]"""
import argparse, json, time, urllib.request
ap = argparse.ArgumentParser()
ap.add_argument("--base", required=True); ap.add_argument("--kind", required=True); ap.add_argument("--think", default="on")
ap.add_argument("--tag", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--temp", type=float, default=0.0); ap.add_argument("--seed", type=int, default=1)
ap.add_argument("--round", default="1"); ap.add_argument("--think-tokens", type=int, default=12000)
a = ap.parse_args()
tasks = json.load(open("tasks.json"))
def chat(prompt, n):
    body = {"model": "local", "messages": [{"role": "user", "content": prompt}], "max_tokens": n, "temperature": a.temp, "seed": a.seed, "stream": False}
    if a.think == "off":
        if a.kind == "muse":
            body["reasoning_effort"] = "low"
        else:
            body["reasoning_effort"] = "none"; body["chat_template_kwargs"] = {"enable_thinking": False}
    elif a.kind == "mistral":
        body["reasoning_effort"] = "low"
    r = urllib.request.Request(a.base + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=3600))
with open(a.out, "a") as fo:
    for t in tasks:
        n = t["max_tokens"] if a.think == "off" else a.think_tokens
        t0 = time.time()
        try:
            j = chat(t["prompt"], n); m = j["choices"][0]["message"]; tm = j.get("timings", {}); err = None
            txt = m.get("content") or ""; rc = m.get("reasoning_content") or ""; fr = j["choices"][0].get("finish_reason")
            gen = j.get("usage", {}).get("completion_tokens")
        except Exception as e:
            txt = rc = ""; tm = {}; err = repr(e); fr = None; gen = None
        rec = dict(tag=a.tag, model=a.kind, round=a.round, think=a.think, id=t["id"], text=txt, reasoning_chars=len(rc), finish=fr, err=err,
                   prompt_n=tm.get("prompt_n"), gen_n=gen or tm.get("predicted_n"), tg=tm.get("predicted_per_second"), pp=tm.get("prompt_per_second"), wall=round(time.time()-t0, 1))
        fo.write(json.dumps(rec) + "\n"); fo.flush()
        print(a.tag, t["id"], rec["gen_n"], rec["tg"] and round(rec["tg"], 1), fr, err, rec["wall"], flush=True)
