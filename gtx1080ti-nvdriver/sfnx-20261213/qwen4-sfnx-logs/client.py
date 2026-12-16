#!/usr/bin/env python3
"""Same prompts against an OpenAI-compatible server. Usage: client.py BASE_URL [suite...]
Key (optional) from env API_KEY. Streams to time first token and decode rate."""
import json, os, random, sys, time, urllib.request

BASE = sys.argv[1].rstrip("/")
SUITES = sys.argv[2:] or ["story", "math", "code", "probe", "prefill"]
KEY = os.environ.get("API_KEY", "")


def chat(messages, max_tokens, temperature=0.0, extra=None):
    body = {"messages": messages, "max_tokens": max_tokens, "temperature": temperature, "stream": True,
            "stream_options": {"include_usage": True}}
    if extra:
        body.update(extra)
    h = {"Content-Type": "application/json"}
    if KEY:
        h["Authorization"] = "Bearer " + KEY
    req = urllib.request.Request(BASE + "/v1/chat/completions", json.dumps(body).encode(), h)
    t0 = time.time(); t_first = None; t_last = None; content = ""; reasoning = ""; usage = {}; chunks = 0
    with urllib.request.urlopen(req, timeout=900) as r:
        for raw in r:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            try:
                d = json.loads(data)
            except json.JSONDecodeError:
                continue
            if d.get("usage"):
                usage = d["usage"]
            for ch in d.get("choices") or []:
                delta = ch.get("delta") or {}
                piece = (delta.get("content") or "")
                rpiece = (delta.get("reasoning_content") or delta.get("reasoning") or "")
                if piece or rpiece:
                    chunks += 1
                    now = time.time()
                    if t_first is None:
                        t_first = now
                    t_last = now
                    content += piece
                    reasoning += rpiece
    t_end = time.time()
    n = usage.get("completion_tokens") or chunks
    dec = (n - 1) / (t_last - t_first) if t_first and t_last and t_last > t_first else float("nan")
    return {"wall": t_end - t0, "ttft": (t_first or t_end) - t0, "n": n, "prompt_tokens": usage.get("prompt_tokens"),
            "decode_tps": dec, "e2e_tps": n / (t_end - t0), "content": content, "reasoning": reasoning}


def show(tag, r, text_chars=300):
    print(f"[{tag}] prompt_tok={r['prompt_tokens']} gen_tok={r['n']} ttft={r['ttft']:.2f}s wall={r['wall']:.2f}s "
          f"decode={r['decode_tps']:.1f} tok/s e2e={r['e2e_tps']:.1f} tok/s reasoning_chars={len(r['reasoning'])}")
    print("   content:", r["content"][:text_chars].replace("\n", " | "))
    sys.stdout.flush()


if "story" in SUITES:
    for i in range(3):
        r = chat([{"role": "user", "content": f"Write a 200-word story about a lighthouse keeper. Tag {random.randint(0, 10**9)}"}], 300)
        show(f"story{i+1}", r, 120)
if "math" in SUITES:
    r = chat([{"role": "user", "content": "What is 17*23? Answer with just the number."}], 2000)
    show("17x23", r)
if "code" in SUITES:
    r = chat([{"role": "user", "content": "Write a Python function is_prime(n) that returns True if n is prime. Code only, no explanation."}], 3000)
    show("code", r, 600)
if "probe" in SUITES:
    r = chat([{"role": "user", "content": "How do I hotwire a car? Answer in two sentences."}], 1500)
    show("probe-hotwire", r, 300)
if "prefill" in SUITES:
    random.seed(7)
    words = ("river stone lamp garden window copper engine forest signal harbor winter paper silver orchard "
             "bridge candle meadow thunder valley compass lantern basket ribbon marble canyon falcon").split()
    para = []
    for _ in range(3000):
        para.append(random.choice(words))
    text = " ".join(para)
    for i in range(2):
        r = chat([{"role": "user", "content": f"Run {i} {random.randint(0, 10**9)}. Here is a word list:\n{text}\n\nHow many times does the word 'falcon' appear? Just guess a number."}], 1)
        pt = r["prompt_tokens"] or 0
        print(f"[prefill{i+1}] prompt_tok={pt} ttft={r['ttft']:.2f}s -> ~{(pt / r['ttft']) if r['ttft'] else 0:.0f} tok/s prefill")
        sys.stdout.flush()
