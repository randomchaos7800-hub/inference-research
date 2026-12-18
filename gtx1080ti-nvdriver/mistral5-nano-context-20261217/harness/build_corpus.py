"""Haystack corpus: llama.cpp markdown docs + plain-text files from /usr/share/doc, deduplicated, shuffled with a fixed seed."""
import hashlib, os, random, sys
out = sys.argv[1]
roots = [os.path.expanduser("~/llama.cpp-nemochonk"), "/usr/share/doc"]
docs, seen = [], set()
for root in roots:
    for d, _, fs in os.walk(root):
        if "/build" in d or "/.git" in d:
            continue
        for f in sorted(fs):
            if not (f.endswith((".md", ".txt", ".rst")) or f.startswith(("README", "NEWS", "ChangeLog", "CHANGES"))):
                continue
            p = os.path.join(d, f)
            try:
                if os.path.islink(p) or os.path.getsize(p) < 500 or os.path.getsize(p) > 400_000:
                    continue
                t = open(p, encoding="utf-8").read()
            except (UnicodeDecodeError, OSError):
                continue
            h = hashlib.sha256(t.encode()).hexdigest()
            if h in seen or "passphrase" in t.lower() or "lighthouse" in t.lower():
                continue
            seen.add(h); docs.append(t.strip())
random.Random(0).shuffle(docs)
text = "\n\n".join(docs)[:6_000_000]
open(out, "w").write(text)
print(len(docs), "docs", len(text), "chars", hashlib.sha256(text.encode()).hexdigest())
