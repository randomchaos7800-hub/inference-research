#!/usr/bin/env python3
import json, random, sys, time, urllib.request

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8098
OUT  = sys.argv[2] if len(sys.argv) > 2 else "/home/dino/work/strata-nano-dev/llama_ref.json"
U = f"http://127.0.0.1:{PORT}"

def req(path, body=None, timeout=600):
    data = None if body is None else json.dumps(body).encode()
    r = urllib.request.Request(U + path, data, {"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=timeout) as resp:
        return json.loads(resp.read().decode())

def tok(s, special=False):
    return req("/tokenize", {"content": s, "parse_special": special})["tokens"]

def chat_v15(user_msg, effort="low"):
    return [1] + tok(f"[MODEL_SETTINGS]{{\"reasoning_effort\": \"{effort}\"}}[/MODEL_SETTINGS][INST]", True) + tok(user_msg, False) + tok("[/INST]", True)

WORDS = ("the of and to in is that it was for on are as with his they at be this from have or by one had not but "
         "what all were when we there can an your which their said if do will each about how up out them then she "
         "many some so these would other into has more her two like him see time could no make than first been its").split()
rng = random.Random(42)
filler_1 = " ".join(rng.choice(WORDS) for _ in range(300))
filler_2 = " ".join(rng.choice(WORDS) for _ in range(2100))
dsa_user = (
    "Below is a long document.\n\n" + filler_1 +
    "\n\nNote for the reader: the secret passphrase for the lighthouse archive is coral-beacon-7184. Remember it.\n\n" +
    filler_2 +
    "\n\nQuestion: what is the secret passphrase for the lighthouse archive? Reply with the passphrase only."
)

NAUTA_WORDS = ("the of and to in is that it was for on are as with his they at be this from have or by one had not but "
         "what all were when we there can an your which their said if do will each about how up out them then she "
         "many some so these would other into has more her two like him see time could no make than first been its "
         "who now people my made over did down only way find use may water long little very after words called just "
         "where most know get through back much before go good new write our used me man too any day same right look "
         "think also around another came come work three word must because does part even place well such here take "
         "why things help put years different away again off went old number great tell men say small every found "
         "still between name should home big give air line set own under read last never us left end along while "
         "might next sound below saw something thought both few those always looked show large often together asked "
         "house world going want school important until form food keep children feet land side without boy once "
         "animals life enough took sometimes four head above kind began almost live page got earth need far hand "
         "high year mother light parts country father let night following picture being study second eyes soon times "
         "story boys since white days ever paper hard near sentence better best across during today others however "
         "sure means knew try told young miles sun ways thing whole hear example heard several change answer room "
         "sea against top turned learn point city play toward five using himself usually").split()
rng2 = random.Random(12345)
nauta_w, nauta_c = [], 0
while nauta_c < 3000 * 4.3:
    w = rng2.choice(NAUTA_WORDS)
    nauta_w.append(w)
    nauta_c += len(w) + 1
nauta_text = " ".join(nauta_w)

prompts = [
    {"name": "raw_france", "ids": [1] + tok("The capital of France is"), "n_predict": 32},
    {"name": "chat_australia", "ids": chat_v15("What is the capital of Australia? Answer in one word."), "n_predict": 48},
    {"name": "chat_time_math", "ids": chat_v15("How many minutes are between 14:35 and 17:10?"), "n_predict": 64},
    {"name": "chat_code_bal", "ids": chat_v15("Write a Python function is_balanced(s: str) -> bool for ()[]{}. Output code only."), "n_predict": 64},
    {"name": "dsa_2500_needle", "ids": chat_v15(dsa_user), "n_predict": 64},
]

out = {"prompts": [], "tokenization_checks": {}}
for label, s, sp in [
    ("raw_france", "The capital of France is", False),
    ("nauta_short", "Write a long, detailed story about a navigator who crosses an unknown sea.\n\n", False),
    ("numbers_punct", '14:35 to 17:10 = 155 minutes! def is_balanced(s: str) -> bool: return s == "()[]{}"', False),
    ("nauta_3000", nauta_text, False),
    ("fill_prefix", '[MODEL_SETTINGS]{"reasoning_effort": "low"}[/MODEL_SETTINGS][INST]', True),
    ("fill_end_think", "[/THINK]", True),
    ("fill_end_inst", "[/INST]", True),
    ("fill_needle", "\n\nNote for the reader: the secret passphrase for the lighthouse archive is amber-falcon-1863. Remember it.\n\n", False),
    ("fill_question", "\n\nQuestion: what is the secret passphrase for the lighthouse archive, mentioned somewhere in the documents above? Reply with the passphrase only.", False),
]:
    out["tokenization_checks"][label] = {"text": s, "parse_special": sp, "ids": tok(s, sp)}

for p in prompts:
    t0 = time.time()
    r = req("/completion", {
        "prompt": p["ids"],
        "n_predict": p["n_predict"],
        "temperature": 0.0,
        "cache_prompt": False,
        "return_tokens": True,
        "n_probs": 10,
    })
    dt = time.time() - t0
    first_probs = r.get("completion_probabilities", [{}])[0] if r.get("completion_probabilities") else {}
    rec = {
        "name": p["name"],
        "prompt_ids": p["ids"],
        "prompt_len": len(p["ids"]),
        "n_predict": p["n_predict"],
        "tokens": r["tokens"],
        "content": r["content"],
        "first_probs": first_probs,
        "timings": r.get("timings", {}),
        "wall_s": round(dt, 2),
    }
    print(f"[llama:{p['name']}] len={len(p['ids'])} gen={len(r['tokens'])} wall={dt:.2f}s first5={r['tokens'][:5]} text={r['content'][:70]!r}", flush=True)
    out["prompts"].append(rec)

with open(OUT, "w") as f:
    json.dump(out, f, indent=2)
print("SAVED", OUT, flush=True)
