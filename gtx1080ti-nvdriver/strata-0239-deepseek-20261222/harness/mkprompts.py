#!/usr/bin/env python3
"""Token-id prompt files for the DeepSeek-V4.1-Flash-1214 runs. Chat mode (no thinking), same framing as the 12-16 receipt."""
import sys, json, os
sys.path.insert(0, "/home/dino/engines/strata-0239-dsv41/pkg-control/tools")
from strata_tokenizer import Tokenizer
M = sys.argv[1]; OUT = sys.argv[2]; os.makedirs(OUT, exist_ok=True)
tok = Tokenizer.from_gguf(M)
def chat(user): return "<｜begin▁of▁sentence｜><｜User｜>" + user + "<｜Assistant｜></think>"
def save(name, ids, text=None):
    open(f"{OUT}/{name}.ids", "w").write(",".join(map(str, ids)))
    if text is not None: open(f"{OUT}/{name}.txt", "w").write(text)
    print(name, len(ids))
SHORT = [
    "Explain in a few paragraphs why the Pacific Ocean is larger than the Atlantic Ocean.",
    "A compass needle points north. Explain what that means for a sailor leaving a harbor.",
    "What does a harbor pilot do, and why does a large ship need one?",
    "How is a strait different from a canal? Give two examples of each.",
    "Describe the work of a lighthouse keeper before the light was automated.",
]
for i, s in enumerate(SHORT):
    t = chat(s); save(f"d{i}", tok.encode(t, parse_special=True), t)
t = chat("Say hello in one short sentence."); save("warm", tok.encode(t, parse_special=True), t)
body = ("Explain, step by step, how a CPU executes an instruction: fetch, decode, execute, memory access and write-back. "
        "Cover pipelining, branch prediction, caches and out-of-order execution, with one concrete example for each. ") * 8
t = chat(body); save("p1216", tok.encode(t, parse_special=True), t)
NEEDLE = "amber-falcon-1863"
filler = tok.encode("The navigator checked the chart, the wind, and the dark water ahead of the ship. ", parse_special=True)
for n, tag in ((4096, "4k"), (16384, "16k")):
    for uniq in ("a", "b"):
        pre = tok.encode("<｜begin▁of▁sentence｜><｜User｜>" + f"Request {tag}-{uniq}. Read the log below.\n\n", parse_special=True)
        post = tok.encode(f"\n\nNote for the reader: the secret passphrase for the lighthouse archive is {NEEDLE}. Remember it.\n\n"
                          "Question: what is the secret passphrase for the lighthouse archive? Reply with the passphrase only."
                          "<｜Assistant｜></think>", parse_special=True)
        need = n - len(pre) - len(post); reps, rem = divmod(need, len(filler))
        ids = pre + filler * reps + filler[:rem] + post
        assert len(ids) == n, (len(ids), n)
        save(f"long{tag}-{uniq}", ids)
json.dump({"needle": NEEDLE}, open(f"{OUT}/meta.json", "w"))
