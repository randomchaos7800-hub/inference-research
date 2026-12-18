#!/usr/bin/env python3
"""Qwen4 daily-speed receipt: sequential requests to production Strata, server-side timings recorded.
API key comes from env LLAMA_API_KEY and is never printed or written."""
import json, os, sys, time, uuid, urllib.request, datetime, glob
URL = "http://10.0.0.20:8040/v1/chat/completions"
KEY = os.environ["LLAMA_API_KEY"]
def temps():
    out = {}
    for h in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
        try:
            if open(h + "/name").read().strip() == "nvdriver":
                out[os.path.basename(h)] = int(open(h + "/temp1_input").read()) / 1000
        except OSError: pass
    return out
def long_prompt(target_words=2400):
    facts = [f"Entry {i}: the {['harbor','orchard','foundry','library','observatory','market','canal','station'][i%8]} "
             f"district logged {100+(i*37)%900} visitors on day {i}, with {['rain','sun','fog','wind'][i%4]} and a "
             f"maintenance note about {['bridge','lamp','pump','gate','clock'][i%5]} number {i%23}." for i in range(1, 400)]
    text, words = [], 0
    for f in facts:
        text.append(f); words += len(f.split())
        if words >= target_words: break
    return "Here is a log:\n" + "\n".join(text) + "\n\nSummarize the log in three sentences."
CASES = [
 ("short_chat", "What is the capital of Australia, and why isn't it Sydney? Answer in two sentences.", 200),
 ("story_400", "Write a story of about 400 words about a lighthouse keeper who finds a message in a bottle.", 450),
 ("coding", "Write a Python function that merges overlapping intervals, with a docstring and three test cases.", 450),
 ("prompt_4k", None, 150),
]
ORDER = ["short_chat","story_400","coding","prompt_4k"] * 3 + ["story_400","coding"]  # 14 requests
def main(outpath):
    lp = long_prompt()
    with open(outpath, "w") as f:
        for n, name in enumerate(ORDER, 1):
            _, prompt, mx = next(c for c in CASES if c[0] == name)
            prompt = prompt or lp
            prompt = f"[run {uuid.uuid4().hex[:8]}] " + prompt   # unique prefix: defeats prompt cache
            body = json.dumps({"messages":[{"role":"user","content":prompt}],"max_tokens":mx,"temperature":0.7}).encode()
            req = urllib.request.Request(URL, body, {"Content-Type":"application/json","Authorization":"Bearer "+KEY})
            t0 = time.time(); t_before = temps()
            with urllib.request.urlopen(req, timeout=600) as r: d = json.load(r)
            rec = {"n": n, "case": name, "time": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
                   "wall_s": round(time.time()-t0, 2), "gpu_temp_c_before": t_before, "gpu_temp_c_after": temps(),
                   "usage": d["usage"], "timings": d["timings"], "finish": d["choices"][0]["finish_reason"]}
            f.write(json.dumps(rec) + "\n"); f.flush()
            t = d["timings"]
            print(f'{n:2d} {name:11s} prompt_n={t["prompt_n"]:5d} prompt/s={t["prompt_per_second"]:7.1f} '
                  f'pred_n={t["predicted_n"]:4d} pred/s={t["predicted_per_second"]:5.1f}', flush=True)
main(sys.argv[1])
