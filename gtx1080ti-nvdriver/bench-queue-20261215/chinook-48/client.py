# usage: client.py MODE REPS N   MODE short|long|xl   (raw /completion, temperature 0, seed 1, as in issues #3/#4)
import json, sys, time, urllib.request, urllib.error, hashlib
short = "Write a short paragraph explaining what a GPU driver does."
def mk_long(sections):
    f = " ".join(f"Section {i}: The quick brown fox number {i} jumps over lazy dog {i*7} while the committee reviews budget item {i*13} and notes weather in city {i%17}." for i in range(1, sections + 1))
    return f + "\n\nSummarize the text above in one sentence."
P = {"short": short, "long": mk_long(111), "xl": mk_long(520)}   # ~11, ~4.4K, ~20K tokens
mode, reps, n = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
bad = 0
for i in range(reps):
    body = json.dumps({"prompt": P[mode], "n_predict": n, "cache_prompt": False, "temperature": 0, "seed": 1}).encode()
    t = time.time()
    try:
        r = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8099/completion", body, {"Content-Type": "application/json"}), timeout=900))
    except urllib.error.HTTPError as e:
        bad += 1; print(f"{mode} run{i+1}: HTTP {e.code} {e.read().decode()[:400]}", flush=True); continue
    except Exception as e:
        bad += 1; print(f"{mode} run{i+1}: FAILED {e!r}", flush=True); continue
    tm = r["timings"]; c = r.get("content", "")
    print(f"{mode} run{i+1}: prompt_n={tm['prompt_n']} pp={tm['prompt_per_second']:.1f} t/s gen_n={tm['predicted_n']} tg={tm['predicted_per_second']:.2f} t/s "
          f"draft={tm.get('draft_n')}/{tm.get('draft_n_accepted')} wall={time.time()-t:.1f}s md5={hashlib.md5(c.encode()).hexdigest()[:10]}", flush=True)
    if i == 0: print("  OUT:", repr(c[:200]), flush=True)
print(f"DONE {mode} requests={reps} failed={bad}", flush=True)
