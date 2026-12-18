#!/usr/bin/env python3
import json, sys, urllib.request

PORT = int(sys.argv[1])
REF_IN = sys.argv[2]
OUT = sys.argv[3]
U = f"http://127.0.0.1:{PORT}"

def post(path, body):
    r = urllib.request.Request(U + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=300) as resp:
        return json.loads(resp.read().decode())

ref = json.load(open(REF_IN))
by_name = {p["name"]: p for p in ref["prompts"]}

cases = [
    ("raw_france_tok1", by_name["raw_france"]["prompt_ids"] + by_name["raw_france"]["tokens"][:1]),
    ("chat_code_bal_at41", by_name["chat_code_bal"]["prompt_ids"] + by_name["chat_code_bal"]["tokens"][:41]),
    ("chat_code_bal_at55", by_name["chat_code_bal"]["prompt_ids"] + by_name["chat_code_bal"]["tokens"][:55]),
]

out = {"cases": []}
for name, ids in cases:
    r = post("/completion", {
        "prompt": ids,
        "n_predict": 1,
        "temperature": 0.0,
        "cache_prompt": False,
        "return_tokens": True,
        "n_probs": 10,
    })
    fp = r.get("completion_probabilities", [{}])[0] if r.get("completion_probabilities") else {}
    out["cases"].append({"name": name, "prompt_ids": ids, "next_tok": r["tokens"], "first_probs": fp})
    tlp = fp.get("top_logprobs", [])[:3]
    print(f"[llama-tf:{name}] len={len(ids)} top3={[(x['id'], x['token'], round(x['logprob'], 4)) for x in tlp]}", flush=True)

with open(OUT, "w") as f:
    json.dump(out, f, indent=2)
print("SAVED", OUT, flush=True)
