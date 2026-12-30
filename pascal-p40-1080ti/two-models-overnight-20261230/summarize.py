# Summarize the overnight receipt from the files in this folder only.
import csv, re, statistics as st
for name in ("qwen4", "big"):
    n = tok = cap = 0; rates = []; first = last = None; bad = 0
    for line in open(f"replies-{name}.txt"):
        m = re.match(r"(\S+) ([\d,]+) tokens in (\d+) s \(([\d.]+) tok/s\) \((\w+)", line)
        if not m:
            if " 1 tokens in" in line: bad += 1  # one-token health checks (no speed shown)
            continue
        t = int(m.group(2).replace(",", "")); n += 1; tok += t
        first = first or m.group(1); last = m.group(1)
        if m.group(5) == "length": cap += 1
        if t >= 200: rates.append(float(m.group(4)))
    print(f"{name}: replies {n}, tokens {tok}, hit max_tokens {cap}, median tok/s on replies >=200 tokens {st.median(rates):.1f} (n={len(rates)}), first {first}, last {last}, one-token health checks left out {bad}")
rows = list(csv.DictReader(open("temps.csv")))
print(f"temps: {len(rows)} samples, {rows[0]['time']} to {rows[-1]['time']}")
for k, label in [("g0a_c","GTX 1080 Ti (Qwen4) C"),("g0a_w","GTX 1080 Ti W"),("g0b_c","Tesla P40 (95B) C"),("g0b_w","Tesla P40 W"),("cpu_tdie","CPU C")]:
    v = [float(r[k]) for r in rows if r[k]]
    print(f"{label}: min {min(v):.0f} mean {st.mean(v):.1f} max {max(v):.0f}")
