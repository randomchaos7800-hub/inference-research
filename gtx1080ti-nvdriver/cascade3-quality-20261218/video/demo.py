# Streaming client for the Cascade-3 / llama.cpp demo. Talks to the local llama-server, prints the answer live (thinking off),
# then prints the server-reported decode speed. Never echoes host or credentials.
import json, os, sys, time, urllib.request
PORT = int(os.environ.get("DEMO_PORT", "8097"))
PROMPT = "Write a Python function that parses a log line like '2026-12-18 22:01:59 ERROR disk full' into a dict with keys date, time, level, message. Add a short docstring and two assert tests. Code only, short lines."
B, D, G, C, Y, R = "\033[1m", "\033[2m", "\033[32m", "\033[36m", "\033[33m", "\033[0m"
def req(prompt, max_tokens, stream):
    body = json.dumps({"model": "local", "messages": [{"role": "user", "content": prompt}], "max_tokens": max_tokens,
                       "temperature": 0, "stream": stream, "chat_template_kwargs": {"enable_thinking": False}}).encode()
    return urllib.request.Request(f"http://127.0.0.1:{PORT}/v1/chat/completions", body, {"Content-Type": "application/json"})
if len(sys.argv) > 1 and sys.argv[1] == "warm":
    json.load(urllib.request.urlopen(req("Say hello in one short sentence.", 40, False), timeout=600)); print("warm ok"); sys.exit()
import textwrap
print(f"{B}{Y}Prompt:{R} " + textwrap.fill(PROMPT, 72, subsequent_indent="        ") + "\n"); sys.stdout.flush(); time.sleep(1.5)
tm = {}
with urllib.request.urlopen(req(PROMPT, 380, True), timeout=600) as resp:
    for raw in resp:
        line = raw.decode().strip()
        if not line.startswith("data: ") or line == "data: [DONE]": continue
        ev = json.loads(line[6:]); tm = ev.get("timings", tm)
        for ch in ev.get("choices", []):
            piece = (ch.get("delta") or {}).get("content") or ""
            if piece: sys.stdout.write(C + piece + R); sys.stdout.flush()
print(f"\n\n{B}{G}{tm.get('predicted_per_second', 0):.1f} tok/s decode{R}{D}  (server timings: {tm.get('predicted_n', 0)} tokens, "
      f"temp 0, thinking off){R}\n")
