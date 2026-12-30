# Split Qwen4's replies into our 15-minute speed check (512-token replies inside a speed-check request) and real traffic.
import re, statistics as st, datetime as dt
pr = [tuple(map(float, l.split())) for l in open("speedcheck-requests.txt")]
groups = {"speed check": [], "real traffic": []}
for line in open("replies-qwen4.txt"):
    m = re.match(r"(\S+) ([\d,]+) tokens in (\d+) s \(([\d.]+) tok/s\)", line)
    if not m: continue
    t = dt.datetime.fromisoformat(m.group(1)).timestamp(); tok = int(m.group(2).replace(",", ""))
    key = "speed check" if tok == 512 and any(a - 5 <= t <= b + 5 for a, b in pr) else "real traffic"
    groups[key].append((tok, float(m.group(4))))
for k, L in groups.items():
    r = [s for t, s in L if t >= 200]
    print(f"{k}: {len(L)} replies, {sum(t for t, _ in L)} tokens, median tok/s on replies >=200 tokens {st.median(r):.1f} (n={len(r)})")
