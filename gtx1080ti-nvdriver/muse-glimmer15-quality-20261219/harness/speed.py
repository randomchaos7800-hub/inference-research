#!/usr/bin/env python3
"""Prefill/decode speed of the running llama-server at short, 32K and 100K prompt depth. One /completion per depth (no prompt cache),
filler = public-domain book text from the shared corpus, needle at 10% (also a retrieval check). speed.py --port 8097 --corpus F --depths 1024,32768,100000 --out F.jsonl"""
import argparse, json, time, urllib.request
ap = argparse.ArgumentParser()
ap.add_argument("--port", default="8097"); ap.add_argument("--corpus", required=True); ap.add_argument("--depths", required=True)
ap.add_argument("--out", required=True); ap.add_argument("--n-predict", type=int, default=128); ap.add_argument("--ignore-eos", action="store_true", help="force n_predict tokens so decode tok/s is measured over a full run (no retrieval check)")
a = ap.parse_args(); ignore = a.ignore_eos; U = f"http://127.0.0.1:{a.port}"
def post(path, body, timeout=10800):
    return json.load(urllib.request.urlopen(urllib.request.Request(U + path, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=timeout))
def tok(s): return post("/tokenize", {"content": s})["tokens"]
hay = tok(open(a.corpus).read()); print("corpus tokens", len(hay), flush=True)
for depth in [int(x) for x in a.depths.split(",")]:
    code = f"teal-lantern-{depth % 9000 + 1000}"
    needle = tok(f"\n\nNote for the reader: the secret passphrase for the lighthouse archive is {code}. Remember it.\n\n")
    q = tok("\n\nQuestion: what is the secret passphrase for the lighthouse archive, mentioned somewhere in the documents above? Reply with the passphrase only.\nAnswer:")
    intro = tok("Below is a long collection of documents.\n\n")
    n_hay = depth - len(intro) - len(needle) - len(q) - a.n_predict
    assert n_hay <= len(hay), f"corpus too short, need {n_hay}"
    cut = n_hay // 10
    prompt = intro + hay[:cut] + needle + hay[cut:n_hay] + q
    t0 = time.time()
    r = post("/completion", {"prompt": prompt, "n_predict": a.n_predict, "temperature": 0, "cache_prompt": False, "ignore_eos": ignore})
    t = r["timings"]
    rec = dict(depth=depth, prompt_tokens=len(prompt), prompt_ms=round(t["prompt_ms"]), prefill_tps=round(t["prompt_per_second"], 1),
               decode_n=t["predicted_n"], decode_tps=round(t["predicted_per_second"], 2), wall_s=round(time.time() - t0, 1),
               code=code, code_in_output=code in r["content"], output=r["content"][:200])
    print(json.dumps(rec), flush=True)
    open(a.out, "a").write(json.dumps(rec) + "\n")
