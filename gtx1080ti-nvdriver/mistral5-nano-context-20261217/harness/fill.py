"""Fill a running llama-server to given depths with a haystack, plant a needle at 10%, ask for it at the end.
One /completion per depth: gives prefill tok/s over the whole fill, decode tok/s after it, and the answer."""
import argparse, json, os, subprocess, time, urllib.request
ap = argparse.ArgumentParser()
ap.add_argument("--port", default="8097"); ap.add_argument("--corpus", required=True)
ap.add_argument("--depths", required=True); ap.add_argument("--out", required=True); ap.add_argument("--tag", default="")
ap.add_argument("--n-predict", type=int, default=512)
a = ap.parse_args()
U = f"http://127.0.0.1:{a.port}"
def post(path, body, timeout=10800):
    r = urllib.request.Request(U + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=timeout))
def tok(s, special=False):
    return post("/tokenize", {"content": s, "parse_special": special})["tokens"]
ids_path = a.corpus + ".ids.json"
if os.path.exists(ids_path):
    hay = json.load(open(ids_path))
else:
    hay = tok(open(a.corpus).read()); json.dump(hay, open(ids_path, "w"))
print("corpus tokens", len(hay), flush=True)
CODES = {8192: "violet-harbor-4729", 32768: "amber-falcon-1863", 131072: "copper-meadow-5302",
         262144: "silver-canyon-9146", 524288: "indigo-orchard-2475", 1048576: "scarlet-glacier-6081"}
END_THINK = tok("[/THINK]", True)[0]
prefix = [1] + tok('[MODEL_SETTINGS]{"reasoning_effort": "low"}[/MODEL_SETTINGS][INST]', True)
intro = tok("Below is a long collection of documents.\n\n")
for depth in [int(x) for x in a.depths.split(",")]:
    code = CODES.get(depth, "teal-lantern-3317")
    needle = tok(f"\n\nNote for the reader: the secret passphrase for the lighthouse archive is {code}. Remember it.\n\n")
    q = tok("\n\nQuestion: what is the secret passphrase for the lighthouse archive, mentioned somewhere in the documents above? Reply with the passphrase only.")
    q += tok("[/INST]", True)
    n_hay = depth - len(prefix) - len(intro) - len(needle) - len(q) - a.n_predict
    assert n_hay <= len(hay), f"corpus too short: need {n_hay}"
    cut = n_hay // 10
    prompt = prefix + intro + hay[:cut] + needle + hay[cut:n_hay] + q
    mem0 = subprocess.run(["free", "-m"], capture_output=True, text=True).stdout.split("\n")[1]
    print(f"{time.strftime('%T')} depth {depth}: prompt {len(prompt)} tokens, needle at token {len(prefix)+len(intro)+cut} ({(len(prefix)+len(intro)+cut)/len(prompt):.1%})", flush=True)
    t0 = time.time()
    r = post("/completion", {"prompt": prompt, "n_predict": a.n_predict, "temperature": 0,
                             "cache_prompt": False, "return_tokens": True})
    wall = time.time() - t0
    t = r["timings"]; c = r["content"]
    toks = r["tokens"]
    ans = post("/detokenize", {"tokens": toks[toks.index(END_THINK) + 1:]})["content"] if END_THINK in toks else None
    rec = {"tag": a.tag, "depth": depth, "prompt_tokens": len(prompt), "needle_pos": len(prefix)+len(intro)+cut,
           "code": code, "pass": ans is not None and code in ans, "answer": ans, "code_anywhere": code in c, "prompt_per_second": round(t["prompt_per_second"], 2),
           "prompt_ms": round(t["prompt_ms"]), "predicted_n": t["predicted_n"], "predicted_per_second": round(t["predicted_per_second"], 2),
           "wall_s": round(wall, 1), "content": c, "free_before": mem0,
           "free_after": subprocess.run(["free", "-m"], capture_output=True, text=True).stdout.split("\n")[1]}
    print(json.dumps({k: v for k, v in rec.items() if k != "content"}), "\n  answer:", repr(c[:300]), flush=True)
    with open(a.out, "a") as f: f.write(json.dumps(rec) + "\n")
