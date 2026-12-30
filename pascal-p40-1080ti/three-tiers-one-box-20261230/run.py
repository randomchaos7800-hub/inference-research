# Three tiers on one box: the same 5 prompts through each bench model, one model at a time, via the home proxy.
# Thinking off, temperature 0, 256 tokens max. Speeds are each engine's own numbers where it reports them.
import json, time, urllib.request, statistics as st, sys
PROXY = "http://127.0.0.1:8010/v1/chat/completions"
MODELS = ["play7b", "qwen4", "big"]
PROMPTS = [
    "Explain how a bicycle stays upright. Write several paragraphs.",
    "Describe how bread rises. Write several paragraphs.",
    "Explain why the sky is blue. Write several paragraphs.",
    "Describe how a refrigerator works. Write several paragraphs.",
    "Explain how tides happen. Write several paragraphs.",
]
out = open("runs.jsonl", "w")
for m in MODELS:
    for i, p in enumerate(PROMPTS):
        body = {"model": m, "messages": [{"role": "user", "content": p}], "max_tokens": 256, "temperature": 0,
                "chat_template_kwargs": {"enable_thinking": False}}
        req = urllib.request.Request(PROXY, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "X-Client": "three-tiers-receipt"})
        t0 = time.time()
        try:
            d = json.load(urllib.request.urlopen(req, timeout=900)); err = None
        except Exception as e:
            d = {}; err = repr(e)
        wall = time.time() - t0
        u = d.get("usage", {}) or {}
        tim = d.get("timings", {}) or {}
        rec = {"model": m, "prompt": i, "wall_s": round(wall, 2), "completion_tokens": u.get("completion_tokens"),
               "engine_tps": tim.get("predicted_per_second"), "error": err,
               "finish": (d.get("choices") or [{}])[0].get("finish_reason"),
               "reply": (d.get("choices") or [{}])[0].get("message", {}).get("content"), "t": time.strftime("%H:%M:%S")}
        out.write(json.dumps(rec) + "\n"); out.flush()
        print(m, i, rec["completion_tokens"], rec["engine_tps"], rec["wall_s"], rec["finish"], err, flush=True)
