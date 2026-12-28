#!/usr/bin/env python3
"""Same-prompt speed test for llama.cpp's llama-server. Python 3 standard library only.

1. Start the server (see README.md), wait until it says it is listening.
2. python3 mac_bench.py --name "M4 Max 64GB"

It talks only to the address in --url (this computer by default), sends 7 fixed prompts,
and writes results-<name>.json next to where you run it. Nothing is uploaded.
"""
import argparse, json, platform, re, statistics, time, urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--url", default="http://127.0.0.1:8080")
ap.add_argument("--name", required=True, help="your hardware, for example 'M4 Max 64GB'")
a = ap.parse_args()

def post(path, body):
    r = urllib.request.Request(a.url + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=1800))

def ask(text, n, **kw):
    # temperature 0, no thinking, no reuse of an earlier prompt: every run does the same work
    d = post("/v1/chat/completions", dict(messages=[dict(role="user", content=text)], temperature=0, max_tokens=n,
             cache_prompt=False, chat_template_kwargs=dict(enable_thinking=False), **kw))
    return d["choices"][0]["message"].get("content") or "", d["timings"]

REPLY = ["Explain how a bicycle stays upright.", "Describe how bread rises.", "Explain why the sky is blue.",
         "Describe how a refrigerator works.", "Explain how tides happen."]
def long_prompt(n):
    shelves = "\n".join(f"Shelf {i} holds {i*7%50+3} blue jars and {i*3%40+2} red jars." for i in range(1, n + 1))
    return f"{shelves}\nThe passphrase is amber-falcon-1863.\n{shelves}\n\nWhat is the passphrase? Reply with the passphrase only."

try: build = json.load(urllib.request.urlopen(a.url + "/props", timeout=10)).get("build_info")
except Exception: build = None
out = dict(name=a.name, system=platform.platform(), llama_cpp=build, started=time.strftime("%F %T"), replies=[], prompts=[])
ask("Say hello.", 16)  # warm-up, not counted
for q in REPLY:
    text, t = ask(q + " Write several paragraphs.", 256, ignore_eos=True)
    out["replies"].append(dict(q=q, tokens=t["predicted_n"], tok_s=round(t["predicted_per_second"], 2), text=text))
    print(f"reply   {t['predicted_n']:>6} tokens  {t['predicted_per_second']:8.1f} tok/s  {q}", flush=True)
for tag, n in (("4K", 120), ("16K", 420)):
    text, t = ask(long_prompt(n), 64)
    out["prompts"].append(dict(tag=tag, tokens=t["prompt_n"], tok_s=round(t["prompt_per_second"], 1), found="amber-falcon-1863" in text))
    print(f"prompt  {t['prompt_n']:>6} tokens  {t['prompt_per_second']:8.1f} tok/s  {tag}, passphrase {'found' if out['prompts'][-1]['found'] else 'MISSED'}", flush=True)
out["reply_median_tok_s"] = statistics.median(r["tok_s"] for r in out["replies"])
print("reply median", out["reply_median_tok_s"], "tok/s")
f = "results-" + re.sub(r"[^A-Za-z0-9]+", "-", a.name).strip("-") + ".json"
json.dump(out, open(f, "w"), indent=1); print("saved", f)
