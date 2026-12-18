#!/usr/bin/env python3
import json, math, sys, time, urllib.error, urllib.request

PORT = int(sys.argv[1])
REF_PATH = sys.argv[2]
TF_PATH = sys.argv[3]
OUT_PATH = sys.argv[4]
U = f"http://127.0.0.1:{PORT}"

def post(path, body, timeout=600):
    r = urllib.request.Request(U + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=timeout) as resp:
        return resp.status, json.loads(resp.read().decode())

def post_expect_status(path, body):
    r = urllib.request.Request(U + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=30) as resp:
            return resp.status
    except urllib.error.HTTPError as e:
        return e.code

def parse_llama_probs(fp):
    res = []
    for x in fp.get("top_logprobs", []):
        lp = float(x["logprob"])
        res.append((int(x["id"]), math.exp(lp), lp, x.get("token", "")))
    return res

def parse_strata_probs(fp):
    res = []
    for x in fp.get("probs", []):
        pr = float(x["prob"])
        lp = math.log(max(pr, 1e-30))
        res.append((int(x["id"]), pr, lp, x.get("tok_str", "")))
    return res

def cmp_dist(l_list, s_list):
    lm = {i: (p, lp) for i, p, lp, _ in l_list}
    sm = {i: (p, lp) for i, p, lp, _ in s_list}
    shared = sorted(set(lm) & set(sm))
    max_pdiff = max((abs(lm[i][0] - sm[i][0]) for i in shared), default=-1.0)
    max_lpdiff = max((abs(lm[i][1] - sm[i][1]) for i in shared), default=-1.0)
    return {
        "llama_top3": [(i, round(p, 5), round(lp, 4), t) for i, p, lp, t in l_list[:3]],
        "strata_top3": [(i, round(p, 5), round(lp, 4), t) for i, p, lp, t in s_list[:3]],
        "top1_match": (bool(l_list and s_list) and l_list[0][0] == s_list[0][0]),
        "top1_prob_diff": round(abs(l_list[0][1] - s_list[0][1]), 6) if (l_list and s_list) else -1.0,
        "shared_top10_count": len(shared),
        "max_shared_prob_diff": round(max_pdiff, 6),
        "max_shared_logprob_diff": round(max_lpdiff, 5),
    }

ref = json.load(open(REF_PATH))
tf = json.load(open(TF_PATH))
out = {"tokenization": {}, "prompts": [], "teacher_forced": [], "cache_test": {}, "http_validation": {}}

print("=== 1. LIVE HTTP /tokenize PARITY (9/9) ===", flush=True)
tok_ok = 0
for label, item in ref["tokenization_checks"].items():
    st, r = post("/tokenize", {"content": item["text"], "parse_special": item["parse_special"]})
    exact = (st == 200 and r["tokens"] == item["ids"])
    tok_ok += int(exact)
    out["tokenization"][label] = {"exact": exact, "len": len(r["tokens"]), "exp_len": len(item["ids"])}
    print(f"  [{label:14s}] exact={exact} len={len(r['tokens'])}/{len(item['ids'])}", flush=True)
print(f"  TOTAL: {tok_ok}/{len(ref['tokenization_checks'])}", flush=True)

print("=== 2. GREEDY & FIRST-TOKEN LOGPROB PARITY (5 PROMPTS) ===", flush=True)
for p in ref["prompts"]:
    t0 = time.time()
    st, r = post("/completion", {
        "prompt": p["prompt_ids"],
        "n_predict": p["n_predict"],
        "temperature": 0.0,
        "cache_prompt": False,
        "return_tokens": True,
        "n_probs": 10,
    })
    dt = time.time() - t0
    got_toks = r["tokens"]
    # Strip trailing EOS (id=2) from llama ref for apples-to-apples content-token comparison
    exp_raw = p["tokens"]
    exp_no_eos = exp_raw[:-1] if (exp_raw and exp_raw[-1] == 2) else exp_raw
    min_len = min(len(got_toks), len(exp_no_eos))
    pref = 0
    for i in range(min_len):
        if got_toks[i] == exp_no_eos[i]: pref += 1
        else: break
    l_dist = parse_llama_probs(p.get("first_probs", {}))
    s_dist = parse_strata_probs(r.get("completion_probabilities", [{}])[0] if r.get("completion_probabilities") else {})
    dcmp = cmp_dist(l_dist, s_dist)
    rec = {
        "name": p["name"],
        "prompt_len": p["prompt_len"],
        "n_predict": p["n_predict"],
        "prefix_match": pref,
        "compare_len": min_len,
        "exact_content_tokens": (got_toks == exp_no_eos),
        "llama_ended_eos": (bool(exp_raw) and exp_raw[-1] == 2),
        "strata_ended_before_limit": (len(got_toks) < p["n_predict"]),
        "dist": dcmp,
        "timings": r.get("timings", {}),
        "tokens": got_toks,
        "content": r["content"],
        "wall_s": round(dt, 2),
    }
    out["prompts"].append(rec)
    print(f"  [{p['name']:16s}] match={pref:2d}/{min_len:2d} exact={rec['exact_content_tokens']} top1={dcmp['top1_match']} max_pdiff={dcmp['max_shared_prob_diff']:.5f} max_lpdiff={dcmp['max_shared_logprob_diff']:.4f} pp={r['timings']['prompt_per_second']:.1f} tg={r['timings']['predicted_per_second']:.2f}", flush=True)

print("=== 3. TEACHER-FORCED LOGPROB PARITY (DECODE STEP + DIVERGENCE POSITIONS) ===", flush=True)
for c in tf["cases"]:
    st, r = post("/completion", {
        "prompt": c["prompt_ids"],
        "n_predict": 1,
        "temperature": 0.0,
        "cache_prompt": False,
        "return_tokens": True,
        "n_probs": 10,
    })
    l_dist = parse_llama_probs(c["first_probs"])
    s_dist = parse_strata_probs(r.get("completion_probabilities", [{}])[0] if r.get("completion_probabilities") else {})
    dcmp = cmp_dist(l_dist, s_dist)
    out["teacher_forced"].append({"name": c["name"], "prompt_len": len(c["prompt_ids"]), "dist": dcmp})
    print(f"  [{c['name']:18s}] top1_match={dcmp['top1_match']} max_pdiff={dcmp['max_shared_prob_diff']:.5f} max_lpdiff={dcmp['max_shared_logprob_diff']:.4f}", flush=True)
    print(f"    llama  top3: {dcmp['llama_top3']}", flush=True)
    print(f"    strata top3: {dcmp['strata_top3']}", flush=True)

print("=== 4. CACHE_PROMPT + INVALIDATION + HTTP 400 VALIDATION ===", flush=True)
p_dsa = ref["prompts"][-1]
_, r0 = post("/completion", {"prompt": p_dsa["prompt_ids"], "n_predict": 1, "temperature": 0.0, "cache_prompt": False, "return_tokens": True})
_, r1 = post("/completion", {"prompt": p_dsa["prompt_ids"], "n_predict": 32, "temperature": 0.0, "cache_prompt": True, "return_tokens": True})
_, r2 = post("/completion", {"prompt": p_dsa["prompt_ids"], "n_predict": 32, "temperature": 0.0, "cache_prompt": True, "return_tokens": True})
_, r_other = post("/completion", {"prompt": ref["prompts"][0]["prompt_ids"], "n_predict": 4, "temperature": 0.0, "cache_prompt": False, "return_tokens": True})
_, r_after = post("/completion", {"prompt": p_dsa["prompt_ids"], "n_predict": 32, "temperature": 0.0, "cache_prompt": True, "return_tokens": True})
out["cache_test"] = {
    "r1_cache_n": r1["timings"]["cache_n"],
    "r2_cache_n": r2["timings"]["cache_n"],
    "r1_eq_r2": (r1["tokens"] == r2["tokens"]),
    "r1_eq_uncached": (r1["tokens"] == out["prompts"][-1]["tokens"][:len(r1["tokens"])]),
    "after_inval_cache_n": r_after["timings"]["cache_n"],
    "after_inval_eq_r1": (r_after["tokens"] == r1["tokens"]),
}
out["http_validation"] = {
    "completion_float_tok": post_expect_status("/completion", {"prompt": [1, 2.5], "n_predict": 1}),
    "completion_str_tok": post_expect_status("/completion", {"prompt": [1, "bad"], "n_predict": 1}),
    "completion_neg_tok": post_expect_status("/completion", {"prompt": [1, -1], "n_predict": 1}),
    "completion_oob_tok": post_expect_status("/completion", {"prompt": [1, 999999], "n_predict": 1}),
    "detokenize_oob_tok": post_expect_status("/detokenize", {"tokens": [999999]}),
}
print("  cache_test:", json.dumps(out["cache_test"]), flush=True)
print("  http_validation:", json.dumps(out["http_validation"]), flush=True)

with open(OUT_PATH, "w") as f:
    json.dump(out, f, indent=2)
print("SAVED", OUT_PATH, flush=True)
