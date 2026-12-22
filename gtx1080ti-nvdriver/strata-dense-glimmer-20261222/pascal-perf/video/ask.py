#!/usr/bin/env python3
"""Send one GEN to a running strata-glimmer --serve (through two FIFOs) and stream the answer text.
Prints no paths. Shows only the answer channel; the short private reasoning block is not printed."""
import json, os, sys, time
V = "/tmp/glimmer-video"
sys.path.insert(0, "/home/dino/engines/strata-glimmer-pr/harness")
import bench  # tokenizer + chat template helpers

PROMPT = open(f"{V}/prompt.txt").read().strip()
WIDTH = int(os.environ.get("ASK_WIDTH", "96"))
MARK = "to=user<|message|>"

def main():
    n = int(open(f"{V}/max_tokens").read().strip())
    silent = "--silent" in sys.argv
    tok = bench.load_tok()
    ids, _ = bench.render_user(tok, PROMPT, "low")
    fin = open(f"{V}/eng.in", "w")
    fout = open(f"{V}/eng.out", "r")
    if not silent:
        sys.stdout.write("\033[2m> " + PROMPT + "\033[0m\n\n"); sys.stdout.flush()
    fin.write(f"GEN {n} temperature=0 top_k=1 ignore_eos=0 cache_prompt=0 seed=1 {','.join(map(str, ids))}\n"); fin.flush()
    toks, shown, col, word, done, t_first_vis, t0 = [], 0, 0, "", None, None, time.time()
    def put(s):
        nonlocal col, word
        for ch in s:
            if ch == "\n":
                if col + len(word) > WIDTH: sys.stdout.write("\n"); col = 0
                sys.stdout.write(word + "\n"); col = 0; word = ""
            elif ch == " ":
                if col + len(word) > WIDTH: sys.stdout.write("\n"); col = 0
                sys.stdout.write(word + " "); col += len(word) + 1; word = ""
            elif ord(ch) >= 32:
                word += ch
        sys.stdout.flush()
    while True:
        line = fout.readline()
        if not line: break
        if line.startswith("T "):
            toks.append(int(line.split()[1]))
            text = tok.decode(toks)
            i = text.find(MARK)
            if i >= 0:
                vis = text[i + len(MARK):]
                for sp in ("<|eom|>", "<|end|>", "<|start|>", "<|return|>"):
                    j = vis.find(sp)
                    if j >= 0: vis = vis[:j]
                if vis.endswith("\ufffd"): continue
                if t_first_vis is None: t_first_vis = time.time() - t0
                if not silent and len(vis) > shown: put(vis[shown:])
                shown = max(shown, len(vis))
        elif line.startswith("DONE"):
            done = line.split(); break
        elif line.startswith(("ERR", "FAIL")):
            print("\n" + line.strip()); return 1
    gen, n_prompt, prompt_ms, decode_ms = int(done[1]), int(done[2]), float(done[3]), float(done[4])
    rate = gen / (decode_ms / 1000.0)
    if not silent:
        put("\n")
        sys.stdout.write(f"\n\033[1m{rate:.1f} tok/s\033[0m\n"); sys.stdout.flush()
    text = tok.decode(toks)
    i = text.find(MARK)
    rec = {"generated": gen, "n_prompt": n_prompt, "prompt_ms": prompt_ms, "decode_ms": decode_ms, "tok_s": rate,
           "finish": done[5], "acc": done[6], "off": done[7], "reason_tokens": None, "t_first_visible_s": t_first_vis,
           "wall_s": time.time() - t0, "ids": toks, "text": text, "raw": " ".join(done)}
    if i >= 0:
        for k in range(1, len(toks) + 1):
            if MARK in tok.decode(toks[:k]): rec["reason_tokens"] = k; break
    tag = os.environ.get("ASK_TAG", "run")
    json.dump(rec, open(f"{V}/{tag}.json", "w"))
    open(f"{V}/{tag}.done", "w").write("1")
    return 0
if __name__ == "__main__":
    sys.exit(main())
