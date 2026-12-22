#!/usr/bin/env python3
"""cubincmp.py BASE_DIR NEW_DIR: per-kernel compare of extracted cubins (ELF64). For every .text.<kernel> section in a base
cubin, is the section in the new cubin byte-identical? Lists changed kernels and counts kernels only in the new cubin."""
import hashlib, os, struct, sys
def text_sections(path):
    d = open(path, "rb").read()
    shoff, = struct.unpack_from("<Q", d, 0x28); shentsize, shnum, shstrndx = struct.unpack_from("<HHH", d, 0x3A)
    secs = []
    for i in range(shnum):
        name, typ, flags, addr, off, size = struct.unpack_from("<IIQQQQ", d, shoff + i * shentsize)
        secs.append((name, typ, off, size))
    so, ss = secs[shstrndx][2], secs[shstrndx][3]; strtab = d[so:so + ss]
    out = {}
    for name, typ, off, size in secs:
        n = strtab[name:strtab.index(b"\0", name)].decode()
        if n.startswith(".text.") and typ == 1:
            out[n[6:]] = hashlib.sha256(d[off:off + size]).hexdigest()
    return out
base, new = sys.argv[1], sys.argv[2]
tot = same = changed = newonly = missing = renamed = 0
for f in sorted(os.listdir(base)):
    if not f.endswith(".cubin") or not os.path.exists(os.path.join(new, f)): continue
    a, b = text_sections(os.path.join(base, f)), text_sections(os.path.join(new, f))
    s = sum(1 for k in a if b.get(k) == a[k]); c = [k for k in a if k in b and b[k] != a[k]]; m = [k for k in a if k not in b]; n = [k for k in b if k not in a]
    # kernels whose symbol name changed (names of internal-linkage kernels carry a build-path hash): match by content
    from collections import Counter
    hm, hn = Counter(a[k] for k in m), Counter(b[k] for k in n)
    ren = sum((hm & hn).values()); renamed += ren
    tot += len(a); same += s; changed += len(c); missing += len(m) - ren; newonly += len(n) - ren
    m_real = len(m) - ren; n_real = len(n) - ren
    print(f"{f}: base kernels {len(a)}, identical {s}, same code under a new name {ren}, changed {len(c)}, gone {m_real}, new {n_real}")
    for k in c[:6]: print("   changed:", k[:110])
print(f"TOTAL base kernels {tot}, identical {same}, same code under a new name {renamed}, changed {changed}, gone {missing}, only in new {newonly}")
