#!/usr/bin/env python3
"""Summarise power-util CSVs and the RM_CONTROL traces."""
import statistics
import struct
import sys
from pathlib import Path

MAX_UJ = 262143328850
UTIL_CMDS = {0x2080A097, 0x20802087, 0x2080A098, 0x2080A099}


def num(text):
    text = text.strip().replace("%", "")
    if text in ("", "[N/A]", "[Not Supported]", "N/A", "[Unknown Error]"):
        return None
    try:
        return float(text)
    except ValueError:
        return None


def parse_smi(path):
    rows = []
    if not path.exists():
        return rows
    for line in path.read_text(errors="replace").splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 8:
            continue
        t = num(parts[0])
        if t is None:
            continue
        rows.append({
            "t": t,
            "power": num(parts[1]),
            "sm": num(parts[2]),
            "mem": num(parts[3]),
            "temp": num(parts[4]),
            "ugpu": num(parts[5]),
            "umem": num(parts[6]),
            "pstate": parts[7],
        })
    return rows


def stat(values):
    vals = [v for v in values if v is not None]
    if not vals:
        return "n=0"
    med = statistics.median(vals)
    return "n=%d mean=%.2f median=%.2f min=%.2f max=%.2f" % (
        len(vals), statistics.fmean(vals), med, min(vals), max(vals))


def modes(values):
    counts = {}
    for v in values:
        counts[v] = counts.get(v, 0) + 1
    if not counts:
        return "none"
    items = sorted(counts.items(), key=lambda kv: (-kv[1], str(kv[0])))
    return " ".join("%s:%d" % (k, n) for k, n in items)


def rapl_stat(path, t0, t1):
    if not path.exists():
        return "missing"
    pts = []
    for line in path.read_text(errors="replace").splitlines():
        bits = line.split()
        if len(bits) != 2:
            continue
        try:
            pts.append((float(bits[0]), int(bits[1])))
        except ValueError:
            continue
    watts = []
    for (ta, ea), (tb, eb) in zip(pts, pts[1:]):
        if tb < t0 or ta > t1:
            continue
        de = eb - ea
        if de < 0:
            de += MAX_UJ
        dt = tb - ta
        if dt <= 0 or dt > 5:
            continue
        watts.append(de / dt / 1e6)
    return stat(watts)


def decode_params(hex_text):
    try:
        raw = bytes.fromhex(hex_text.replace(" ", ""))
    except ValueError:
        return "undecoded"
    if len(raw) < 8:
        return "short(%d)" % len(raw)
    count = struct.unpack_from("<I", raw, 0)[0]
    parts = ["count=%d" % count]
    off = 4
    i = 0
    while off + 8 <= len(raw) and i < 2:
        dom, pct = struct.unpack_from("<II", raw, off)
        parts.append("dom%d=0x%x pct=%d" % (i, dom, pct))
        off += 16
        i += 1
    return " ".join(parts)


def trace_summary(path):
    lines_out = []
    if not path.exists():
        return ["missing %s" % path]
    text = path.read_text(errors="replace").splitlines()
    hist = {}
    current = None
    shown = {c: 0 for c in UTIL_CMDS}
    for line in text:
        if line.startswith("RM_CONTROL "):
            fields = {}
            for tok in line.split()[1:]:
                if "=" in tok:
                    k, v = tok.split("=", 1)
                    fields[k] = v
            try:
                cmd = int(fields.get("cmd", "0"), 16)
            except ValueError:
                cmd = 0
            hist[cmd] = hist.get(cmd, 0) + 1
            current = {"cmd": cmd, "meta": line, "req": "", "rep": ""}
        elif line.startswith("  req:") and current is not None:
            current["req"] = line[6:].strip()
        elif line.startswith("  rep:") and current is not None:
            current["rep"] = line[6:].strip()
            cmd = current["cmd"]
            if cmd in UTIL_CMDS and shown[cmd] < 6:
                shown[cmd] += 1
                lines_out.append(current["meta"])
                lines_out.append("  req %s" % current["req"])
                lines_out.append("    %s" % decode_params(current["req"]) if current["req"] not in ("", "unreadable") else "    undecoded")
                lines_out.append("  rep %s" % current["rep"])
                lines_out.append("    %s" % decode_params(current["rep"]) if current["rep"] not in ("", "unreadable") else "    undecoded")
            current = None
    interesting = sorted((c, n) for c, n in hist.items()
                         if c in UTIL_CMDS or (c & 0xFFFF0000) == 0x20800000 and (c & 0xFFF0) in range(0xA080, 0xA0C0))
    lines_out.insert(0, "util-ish cmds: " + (", ".join("%08x x%d" % (c, n) for c, n in interesting) or "none"))
    lines_out.insert(1, "distinct RM_CONTROL cmds: %d  total calls: %d" % (len(hist), sum(hist.values())))
    return lines_out


def phase(name, root):
    smi = parse_smi(root / ("%s-smi.csv" % name))
    print("%s samples=%d" % (name, len(smi)))
    if not smi:
        print("  EMPTY")
        return
    t0, t1 = smi[0]["t"], smi[-1]["t"]
    print("  window_s=%.1f" % (t1 - t0))
    print("  power_W %s" % stat(r["power"] for r in smi))
    print("  sm_MHz %s" % stat(r["sm"] for r in smi))
    print("  mem_MHz %s" % stat(r["mem"] for r in smi))
    print("  temp_C %s start=%.1f end=%.1f" % (
        stat(r["temp"] for r in smi), smi[0]["temp"] or -1, smi[-1]["temp"] or -1))
    print("  util_gpu %s values %s" % (stat(r["ugpu"] for r in smi), modes(r["ugpu"] for r in smi)))
    print("  util_mem %s values %s" % (stat(r["umem"] for r in smi), modes(r["umem"] for r in smi)))
    print("  pstate %s" % modes(r["pstate"] for r in smi))
    print("  cpu_pkg_W %s" % rapl_stat(root / ("%s-rapl.csv" % name), t0, t1))


def main():
    root = Path(sys.argv[1])
    for name in ("ours-idle", "ours-load", "stock-idle", "stock-load"):
        phase(name, root)
        print()
    for label, name in (("ours", "ours-rm.log"), ("stock", "stock-rm.log")):
        print("TRACE %s" % label)
        for line in trace_summary(root / name):
            print(line)
        out = root / ("%s-rm-smi.out" % label)
        if out.exists():
            body = out.read_text(errors="replace").strip().splitlines()
            print("smi_csv:")
            for line in body[-5:]:
                print("  %s" % line)
        print()


if __name__ == "__main__":
    main()
