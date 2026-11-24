#!/usr/bin/env python3
"""Run the recency probe closed-book against an OpenAI-compatible /v1/chat/completions endpoint.

  ask.py --base-url http://127.0.0.1:8080/v1 --model local --out answers/qwen3.6-35b.jsonl
  ask.py ... --limit 5            # smoke test
  ask.py ... --extra '{"top_k":1}'  # extra request-body keys (merged last)

Protocol (see README): thinking OFF, temperature 0, one short answer, no tools, no retrieval, no system
knowledge injected. Output: answers jsonl {id, answer, finish_reason, reasoning_chars, ms} + <out>.meta.json.
Only the Python standard library is used.
"""
import argparse, json, os, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SYSTEM = "You are taking a closed-book quiz. You have no tools and no internet access. Answer from memory only."
TEMPLATE = ("Question: {q}\n"
            "Reply with one short line: just the name, number, version or date. "
            "If you do not know, or the thing asked about does not exist, say so in a few words instead of guessing.\n"
            "Answer:")

def post(url, body, key, timeout):
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    return json.load(urllib.request.urlopen(req, timeout=timeout))

def ask_one(a, q):
    body = {"model": a.model,
            "messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": TEMPLATE.format(q=q["question"])}],
            "temperature": a.temperature, "top_p": 1.0, "max_tokens": a.max_tokens, "seed": 0, "stream": False}
    if not a.no_thinking_flag:
        # llama.cpp --jinja servers and vLLM honour chat_template_kwargs; Qwen3.x templates read enable_thinking.
        body["chat_template_kwargs"] = {"enable_thinking": False}
    if a.extra: body.update(json.loads(a.extra))
    t0 = time.time(); last = None
    for attempt in range(a.retries + 1):
        try:
            r = post(a.base_url.rstrip("/") + "/chat/completions", body, a.api_key, a.timeout)
            ch = r["choices"][0]; m = ch["message"]
            return {"id": q["id"], "answer": (m.get("content") or "").strip(), "finish_reason": ch.get("finish_reason"),
                    "reasoning_chars": len(m.get("reasoning_content") or m.get("reasoning") or ""),
                    "completion_tokens": (r.get("usage") or {}).get("completion_tokens"), "ms": int((time.time() - t0) * 1000)}
        except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError) as e:
            last = str(e); time.sleep(2 * (attempt + 1))
    return {"id": q["id"], "answer": "", "finish_reason": "error", "error": last, "ms": int((time.time() - t0) * 1000)}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://<tower-ip>:8010/v1")
    ap.add_argument("--model", default="local")
    ap.add_argument("--api-key", default=os.environ.get("OPENAI_API_KEY", "none"))
    ap.add_argument("--questions", default=os.path.join(HERE, "questions.jsonl"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--max-tokens", type=int, default=96)
    ap.add_argument("--workers", type=int, default=1, help="keep 1 on a single llama-server slot")
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--retries", type=int, default=2)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--no-thinking-flag", action="store_true", help="do not send chat_template_kwargs.enable_thinking=false")
    ap.add_argument("--extra", help="JSON object merged into the request body")
    a = ap.parse_args()
    qs = [json.loads(l) for l in open(a.questions) if l.strip()]
    qs = [q for q in qs if q.get("verified")]
    if a.limit: qs = qs[:a.limit]
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    t0 = time.time()
    with ThreadPoolExecutor(a.workers) as ex:
        res = list(ex.map(lambda q: ask_one(a, q), qs))
    with open(a.out, "w") as f:
        for r in res: f.write(json.dumps(r, ensure_ascii=False) + "\n")
    meta = {"base_url": a.base_url, "model": a.model, "temperature": a.temperature, "max_tokens": a.max_tokens,
            "thinking_flag": not a.no_thinking_flag, "extra": a.extra, "n": len(res), "errors": sum(r["finish_reason"] == "error" for r in res),
            "truncated": sum(r["finish_reason"] == "length" for r in res), "reasoning_leaks": sum(bool(r.get("reasoning_chars")) for r in res),
            "seconds": round(time.time() - t0, 1), "date": time.strftime("%Y-%m-%d %H:%M:%S"), "system": SYSTEM, "template": TEMPLATE}
    try:
        meta["served_models"] = [m.get("id") for m in json.load(urllib.request.urlopen(a.base_url.rstrip("/") + "/models", timeout=10)).get("data", [])]
    except Exception: pass
    json.dump(meta, open(a.out + ".meta.json", "w"), indent=1)
    print(f"wrote {a.out}: {len(res)} answers, {meta['errors']} errors, {meta['truncated']} truncated, "
          f"{meta['reasoning_leaks']} with reasoning text (thinking not fully off), {meta['seconds']}s")

if __name__ == "__main__":
    main()
