#!/usr/bin/env python3
"""Summarize fan-vs-stock nvidia-smi CSVs. Read-only."""
import json
import re
import statistics
import sys
from pathlib import Path

THRESHOLDS = (60.0, 70.0, 80.0)


def num(text):
    if text is None:
        return None
    s = text.strip()
    if not s or s.upper() in {"[N/A]", "[NOT SUPPORTED]", "N/A", "ERR"}:
        return None
    m = re.search(r"-?\d+(?:\.\d+)?", s)
    return float(m.group()) if m else None


def load_smi(path: Path):
    rows = []
    for line in path.read_text(errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 4:
            continue
        ts = num(parts[0])
        temp = num(parts[1])
        fan = num(parts[2])
        clock = num(parts[3])
        power = num(parts[4]) if len(parts) > 4 else None
        if ts is None or temp is None:
            continue
        rows.append(
            {"t": ts, "temp": temp, "fan": fan, "clock": clock, "power": power}
        )
    rows.sort(key=lambda r: r["t"])
    return rows


def load_markers(path: Path):
    marks = {}
    for line in path.read_text(errors="replace").splitlines():
        parts = line.split()
        if len(parts) >= 2:
            name = parts[0]
            ts = num(parts[1])
            if ts is not None:
                marks[name] = ts
    return marks


def between(rows, t0, t1):
    return [r for r in rows if t0 <= r["t"] < t1]


def stat(rows, key):
    vals = [r[key] for r in rows if r.get(key) is not None]
    if not vals:
        return None
    return {
        "n": len(vals),
        "start": vals[0],
        "end": vals[-1],
        "min": min(vals),
        "max": max(vals),
        "mean": sum(vals) / len(vals),
        "median": statistics.median(vals),
    }


def first_cross(rows, thr, direction):
    """Return bracketing samples and linearly interpolated fan/clock at thr."""
    if len(rows) < 2:
        return None
    for a, b in zip(rows, rows[1:]):
        ta, tb = a["temp"], b["temp"]
        if direction == "rising" and ta < thr <= tb:
            pass
        elif direction == "falling" and ta > thr >= tb:
            pass
        else:
            continue
        span = tb - ta
        frac = 0.0 if span == 0 else (thr - ta) / span
        def interp(k):
            if a[k] is None or b[k] is None:
                return None
            return a[k] + frac * (b[k] - a[k])
        return {
            "temp_c": thr,
            "fan_pct": interp("fan"),
            "clock_mhz": interp("clock"),
            "power_w": interp("power"),
            "t": a["t"] + frac * (b["t"] - a["t"]),
            "from_temp": ta,
            "to_temp": tb,
            "from_fan": a["fan"],
            "to_fan": b["fan"],
        }
    return None


def phase_block(rows, t0, t1):
    seg = between(rows, t0, t1)
    return {
        "seconds": round(t1 - t0, 3),
        "samples": len(seg),
        "temp_c": stat(seg, "temp"),
        "fan_pct": stat(seg, "fan"),
        "clock_mhz": stat(seg, "clock"),
        "power_w": stat(seg, "power"),
    }


def summarize(tag, csv_path, marker_path):
    rows = load_smi(csv_path)
    marks = load_markers(marker_path)
    need = ["IDLE_START", "SERVER_START", "GEN_START", "GEN_END", "COOLDOWN_END"]
    missing = [k for k in need if k not in marks]
    out = {"tag": tag, "samples": len(rows), "markers": marks, "missing_markers": missing}
    if missing or not rows:
        return out
    idle0, server, gen0, gen1, cool1 = (marks[k] for k in need)
    phases = {
        "idle": (idle0, server),
        "model_load": (server, gen0),
        "ramp_up_first_2min": (gen0, min(gen0 + 120.0, gen1)),
        "sustained": (min(gen0 + 120.0, gen1), gen1),
        "cooldown": (gen1, cool1),
    }
    out["phases"] = {k: phase_block(rows, *span) for k, span in phases.items()}
    peak = max(rows, key=lambda r: r["temp"])
    out["peak"] = peak
    # Rising search covers model load + generation (the heat-up).
    rise_rows = between(rows, idle0, gen1 + 1)
    # Falling search starts at the peak sample so a late peak during cooldown still counts.
    fall_rows = [r for r in rows if r["t"] >= peak["t"] - 0.001]
    crossings = {}
    for thr in THRESHOLDS:
        crossings[str(int(thr))] = {
            "rising": first_cross(rise_rows, thr, "rising"),
            "falling": first_cross(fall_rows, thr, "falling"),
        }
    out["crossings"] = crossings
    if len(rows) >= 2:
        dts = [b["t"] - a["t"] for a, b in zip(rows, rows[1:]) if 0 < b["t"] - a["t"] < 10]
        out["median_sample_s"] = statistics.median(dts) if dts else None
    idle_temps = [r["temp"] for r in between(rows, idle0, server)]
    out["idle_mean_c"] = (sum(idle_temps) / len(idle_temps)) if idle_temps else None
    out["idle_start_c"] = idle_temps[0] if idle_temps else None
    return out


def main():
    logdir = Path(sys.argv[1])
    result = {
        "ours": summarize("ours", logdir / "ours-smi.csv", logdir / "ours-markers.txt"),
        "stock": summarize("stock", logdir / "stock-smi.csv", logdir / "stock-markers.txt"),
    }
    text = json.dumps(result, indent=2)
    (logdir / "summary.json").write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
