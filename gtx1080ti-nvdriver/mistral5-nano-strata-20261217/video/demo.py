# Streaming client for the Mistral 5 Nano / Strata demo. Talks to the local Strata server, prints the answer live,
# then prints the server-reported decode speed. Never echoes host, port or credentials.
import json, os, sys, time, urllib.request
PORT = int(os.environ.get("DEMO_PORT", "8096"))
PROMPT = "Explain how a carburetor works to a 12 year old. Walk through it step by step, about 200 words."
WIDTH = 80
B, D, G, C, Y, R = "\033[1m", "\033[2m", "\033[32m", "\033[36m", "\033[33m", "\033[0m"
def req(prompt, max_tokens, stream):
    body = json.dumps({"messages": [{"role": "user", "content": prompt}], "max_tokens": max_tokens,
                       "temperature": 0.3, "stream": stream, "reasoning_effort": "none"}).encode()
    return urllib.request.Request(f"http://127.0.0.1:{PORT}/v1/chat/completions", body, {"Content-Type": "application/json"})
if len(sys.argv) > 1 and sys.argv[1] == "warm":      # untimed warmup, no output beyond one line
    json.load(urllib.request.urlopen(req("Say hello in one short sentence.", 40, False), timeout=600)); print("warm ok"); sys.exit()
import textwrap
print(f"{B}{Y}Prompt:{R} " + textwrap.fill(PROMPT, 72, subsequent_indent="        ") + "\n"); sys.stdout.flush(); time.sleep(1.5)
col, word, tm, n = 0, "", {}, 0
def emit(w):
    global col
    w = w.replace("**", "").replace("`", "")
    if not w: return
    if "\n" in w:
        sys.stdout.write(C + w + R); col = len(w.rsplit("\n", 1)[1]); return
    if col and col + len(w) > WIDTH: sys.stdout.write("\n"); col = 0
    sys.stdout.write(C + w + R); col += len(w); sys.stdout.flush()
with urllib.request.urlopen(req(PROMPT, 420, True), timeout=600) as resp:
    for raw in resp:
        line = raw.decode().strip()
        if not line.startswith("data: ") or line == "data: [DONE]": continue
        ev = json.loads(line[6:]); tm = ev.get("timings", tm)
        for ch in ev.get("choices", []):
            piece = (ch.get("delta") or {}).get("content") or ""
            for c in piece:
                if c in " \n":
                    emit(word + c); word = ""
                else: word += c
emit(word); sys.stdout.flush()
print(f"\n\n{B}{G}{tm.get('predicted_per_second', 0):.1f} tok/s decode{R}{D}  (server timings: {tm.get('predicted_n', 0)} tokens, "
      f"prefill {tm.get('prompt_per_second', 0):.0f} tok/s){R}\n")
