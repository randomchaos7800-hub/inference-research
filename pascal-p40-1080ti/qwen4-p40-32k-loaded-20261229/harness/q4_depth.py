#!/usr/bin/env python3
"""Qwen4 reply speed with an empty chat and with 32K tokens already in the chat. Same engine start, same five questions."""
import json, os, sys, time
import q4_bench_p40_go as B
out, deadline, dry = sys.argv[1], int(sys.argv[2]), len(sys.argv) > 3
N = 32768; os.makedirs(out, exist_ok=True); tok = B.load_tok()
wiki = open("/home/dino/work/q8q4/wiki/wiki.test.raw", encoding="utf-8").read()[:400000]
e = lambda s: tok.encode(s, parse_special=True)
pre = e("<|im_start|>system\nReasoning effort is set to high. Request depth.<|im_end|>\n<|im_start|>user\nHere are some articles to keep for later.\n\n")
mid = e("<|im_end|>\n<|im_start|>assistant\n<think></think>I have read them.<|im_end|>\n")
body = tok.encode(wiki, parse_special=False)
def deep(q):
    tail = e(f"<|im_start|>user\n{q}<|im_end|>\n<|im_start|>assistant\n<think>")
    return pre + body[:N - len(pre) - len(mid) - 40] + mid + tail
ids = {q: deep(q) for q in B.DECODE_USERS}
print("prompt tokens", [len(v) for v in ids.values()], "wiki tokens", len(body), flush=True)
res = {"short": [], "deep": [], "started": time.strftime("%F %T")}
if dry: print(tok.decode(ids[B.DECODE_USERS[0]][-60:])); sys.exit(0)
eng = B.Eng(B.COMMON + ["--gpu", "0", "--mtp", B.MTP], f"{out}/engine.log")
try:
    res["load_s"] = eng.wait_ready(120); res["info"] = eng.info
    w, _ = B.chat(tok, "Say hello in one short sentence.", "depth-warm", "high"); eng.gen(w, 16, 60)
    for kind in ("short", "deep"):
        for i, q in enumerate(B.DECODE_USERS, 1):
            if B.stopped() or deadline - time.time() < (15 if kind == "short" else 55): print("SKIP", kind, i, flush=True); continue
            p = B.chat(tok, q, f"depth-{i}", "high")[0] if kind == "short" else ids[q]
            t, d = eng.gen(p, 256, 90); text = tok.decode(t); ok, why = B.judge(text)
            res[kind].append({"q": q, "text": text, "coherent": ok, "why": why, **d})
            print(f"{kind} {i} prompt={d['prompt_tokens']} read={d['prompt_read_used']} reused={d.get('reused')} pp={d['pp_tps']} tg={d['tg_tps']} gen={d['generated']} drafts={d.get('drafts_accepted')}/{d.get('drafts_offered')} coherent={ok}", flush=True)
    for k in ("short", "deep"):
        v = [x["tg_tps"] for x in res[k] if x["tg_tps"]]; res[k + "_median"] = B.median(v); print(f"MEDIAN {k} n={len(v)} tg={B.median(v)}", flush=True)
except Exception as ex:
    res["error"] = f"{type(ex).__name__}: {ex}"; print("ERROR", res["error"], flush=True)
finally:
    eng.close(); json.dump(res, open(f"{out}/depth.json", "w"), indent=1)
