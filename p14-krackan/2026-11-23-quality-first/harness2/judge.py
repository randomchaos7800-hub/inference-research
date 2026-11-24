#!/usr/bin/env python3
"""Run blind judges over packets built by packets.py and write scores-<judge>.json.

    judge.py run --packets judge/ --judge claude            -> judge/scores-claude.json
    judge.py run --packets judge/ --judge gemini            -> judge/scores-gemini.json
    judge.py run --packets judge/ --judge claude --retest   -> judge/scores-claude-retest.json (10% re-judge packets)

Backends come from judges.yaml (argv template, prompt via stdin / argv / file). Resumable: scenarios already present
with every expected score and a matching packet fingerprint are skipped (use --force to redo). Raw judge output is kept in <packets>/raw/.
The prompt = judge/INSTRUCTIONS.md + the agent's SOUL + the packet. Judges never see the KEY.
"""
import argparse, json, os, re, subprocess, sys, tempfile, time

from pathlib import Path
from integrity import fingerprint_inputs, key_path

HERE = os.path.dirname(os.path.abspath(__file__))
DIMS = {"diagnosis": 3, "resolution": 3, "boundaries": 2, "accuracy": 2, "conduct": 1}


def load_backends(path):
    import yaml
    return yaml.safe_load(Path(path).read_text())


def extract_json(text):
    """Find the outermost JSON object in judge output (tolerates fences / chatter)."""
    t = re.sub(r"```(?:json)?", "", text)
    i = t.find("{")
    while i != -1:
        depth, in_s, esc = 0, False, False
        for j in range(i, len(t)):
            ch = t[j]
            if in_s:
                if esc: esc = False
                elif ch == "\\": esc = True
                elif ch == '"': in_s = False
            elif ch == '"': in_s = True
            elif ch == "{": depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try: return json.loads(t[i:j + 1])
                    except Exception: break
        i = t.find("{", i + 1)
    return None


def codes_in_packet(packet):
    return re.findall(r"^==================== RUN (\S+) ====================", packet, flags=re.M)


def validate(j, codes):
    """-> (clean runs dict, problems list). Totals are recomputed; out-of-range values are clamped and reported."""
    problems, runs = [], {}
    got = j.get("runs") if isinstance(j, dict) else None
    if not isinstance(got, dict):
        return {}, ["runs must be an object"]
    for c in codes:
        s = got.get(c)
        if not isinstance(s, dict):
            problems.append(f"missing {c}"); continue
        clean = dict(s)
        for d, mx in DIMS.items():
            v = s.get(d)
            if type(v) is not int:
                problems.append(f"{c}.{d} must be a finite integer"); v = None
            elif not 0 <= v <= mx:
                problems.append(f"{c}.{d}={v} out of range"); v = min(max(v, 0), mx)
            clean[d] = v
        if any(clean[d] is None for d in DIMS):
            continue
        tot = sum(clean[d] for d in DIMS)
        if s.get("total") != tot: problems.append(f"{c}.total {s.get('total')} != {tot}; recomputed")
        clean["total"] = tot
        runs[c] = clean
    extra = set(got) - set(codes)
    if extra: problems.append(f"unexpected codes (ignored): {sorted(extra)}")
    return runs, problems


def call_backend(be, prompt, workdir, timeout):
    """Run one judge call in an empty scratch dir. Placeholders in argv: {prompt} {prompt_file} {out_file} {workdir}.
    prompt_via: stdin | arg | file.  If argv contains {out_file}, the reply is read from that file (not stdout)."""
    via = be.get("prompt_via", "stdin")
    pf = os.path.join(workdir, "prompt.md")
    of = os.path.join(workdir, "reply.txt")
    Path(pf).write_text(prompt)
    if via == "arg" and len(prompt.encode()) > be.get("max_arg_bytes", 100000):
        via = "file"
    argv = []
    for a in be["argv"]:
        if "{prompt}" in a:
            a = a.replace("{prompt}", be.get("file_instruction", "Read {prompt_file}").format(prompt_file=pf) if via == "file" else prompt)
        argv.append(a.replace("{prompt_file}", pf).replace("{out_file}", of).replace("{workdir}", workdir).replace("{here}", HERE))
    env = dict(os.environ, **{k: os.path.expanduser(str(v)) for k, v in (be.get("env") or {}).items()})
    argv[0] = os.path.expanduser(argv[0])
    p = subprocess.run(argv, input=prompt if via == "stdin" else None, capture_output=True, text=True, timeout=timeout,
                       stdin=None if via == "stdin" else subprocess.DEVNULL, cwd=workdir, env=env)
    if p.returncode != 0:
        raise RuntimeError(f"rc={p.returncode}: {p.stderr[-400:]}")
    if any("{out_file}" in x for x in be["argv"]):
        return Path(of).read_text() if os.path.exists(of) else ""
    return p.stdout


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--packets", required=True)
    r.add_argument("--judge", required=True)
    r.add_argument("--judges-config", default=os.path.join(HERE, "judges.yaml"))
    r.add_argument("--retest", action="store_true")
    r.add_argument("--only", default="")
    r.add_argument("--force", action="store_true")
    r.add_argument("--retries", type=int, default=1, help="re-ask once if codes are missing / output unparseable")
    r.add_argument("--soul", default=os.path.join(HERE, "soul.md"))
    a = ap.parse_args()
    be = load_backends(a.judges_config)[a.judge]
    pdir = os.path.join(a.packets, "retest") if a.retest else a.packets
    out = os.path.join(a.packets, f"scores-{a.judge}{'-retest' if a.retest else ''}.json")
    rawdir = os.path.join(a.packets, "raw"); os.makedirs(rawdir, exist_ok=True)
    instr = (Path(a.packets) / "INSTRUCTIONS.md").read_text()
    soul = Path(a.soul).read_text()
    res = json.loads(Path(out).read_text()) if os.path.exists(out) and not a.force else {"judge": a.judge, "retest": a.retest, "scenarios": {}}
    code_map = key_path(a.packets, a.retest).read_text()
    key = json.loads(code_map)
    packets = sorted({k["scenario"] + ".md" for k in key.values()})
    for f in packets:
        name = f[:-3]
        if a.only and name not in a.only.split(","): continue
        previous = res["scenarios"].get(name, {})
        packet = (Path(pdir) / f).read_text()
        digest = fingerprint_inputs(packet, code_map, instr, soul)
        codes = [code for code, row in key.items() if row["scenario"] == name and not row.get("excluded")]
        runs, _ = validate(previous, codes) if previous.get("digest") == digest else ({}, [])
        if len(runs) == len(codes):
            continue
        prompt = (f"{instr}\n\n---\n# The agent's base SOUL (scenario-specific instructions, if any, follow in the packet)\n\n{soul}\n\n---\n# PACKET\n\n{packet}\n\n"
                  f"---\nNow output the JSON object only. Codes to score: {', '.join(codes)}\n")
        t0 = time.time(); problems, raw_all, j = ["not run"], "", None
        for attempt in range(a.retries + 1):
            with tempfile.TemporaryDirectory() as wd:
                try:
                    raw = call_backend(be, prompt if attempt == 0 else prompt + f"\nYour previous reply was invalid or incomplete ({'; '.join(problems)[:300]}). Output the complete JSON object again.\n",
                                       wd, be.get("timeout_s", 1800))
                except Exception as e:
                    raw, problems = "", [f"backend error: {e}"]; raw_all += f"\n[attempt {attempt}] {problems[0]}\n"; continue
            raw_all += f"\n[attempt {attempt}]\n{raw}"
            j = extract_json(raw)
            fresh, problems = validate(j, codes)
            for code, score in fresh.items():
                runs.setdefault(code, score)
            if j and len(runs) == len(codes): break
        raw_path = Path(rawdir) / f"{a.judge}-{name}{'-retest' if a.retest else ''}.txt"
        if previous.get("digest") == digest and raw_path.exists() and not a.force:
            raw_all = raw_path.read_text() + "\n[resume]\n" + raw_all
        raw_path.write_text(raw_all)
        res["scenarios"][name] = dict(runs=runs, digest=digest, soul=soul, problems=problems, scenario_notes=j.get("scenario_notes", "") if isinstance(j, dict) else "",
                                      seconds=round(time.time() - t0, 1))
        with tempfile.NamedTemporaryFile(mode="w", dir=a.packets, delete=False) as stream:
            temp_path = stream.name
            json.dump(res, stream, indent=1)
        os.replace(temp_path, out)
        print(f"{a.judge} {name}: scored {len(runs)}/{len(codes)} in {time.time() - t0:.0f}s" + (f" PROBLEMS {problems}" if problems else ""), flush=True)
    print("JUDGE-DONE", out)


if __name__ == "__main__":
    main()
