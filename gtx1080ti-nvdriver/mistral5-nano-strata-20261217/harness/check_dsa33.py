#!/usr/bin/env python3
import json, math, sys, urllib.request

MODE = sys.argv[1]
PORT = int(sys.argv[2])
REF_PATH = sys.argv[3]
OUT_PATH = sys.argv[4]
U = f"http://127.0.0.1:{PORT}"

ref = json.load(open(REF_PATH))
p_dsa = [p for p in ref["prompts"] if p["name"] == "dsa_2500_needle"][0]
ids = p_dsa["prompt_ids"] + p_dsa["tokens"][:33]
r = urllib.request.Request(U + "/completion", json.dumps({
    "prompt": ids, "n_predict": 1, "temperature": 0.0,
    "cache_prompt": False, "return_tokens": True, "n_probs": 10
}).encode(), {"Content-Type": "application/json"})
with urllib.request.urlopen(r, timeout=300) as resp:
    data = json.loads(resp.read().decode())
fp = data.get("completion_probabilities", [{}])[0] if data.get("completion_probabilities") else {}
out = {"mode": MODE, "prompt_len": len(ids), "next_tok": data.get("tokens"), "first_probs": fp}
with open(OUT_PATH, "w") as f:
    json.dump(out, f, indent=2)
if MODE == "llama":
    top3 = [(x["id"], round(math.exp(x["logprob"]), 5), round(x["logprob"], 4), x.get("token", "")) for x in fp.get("top_logprobs", [])[:3]]
else:
    top3 = [(x["id"], round(x["prob"], 5), round(math.log(max(x["prob"], 1e-30)), 4), x.get("tok_str", "")) for x in fp.get("probs", [])[:3]]
print(f"[dsa33:{MODE}] len={len(ids)} top3={top3}", flush=True)
