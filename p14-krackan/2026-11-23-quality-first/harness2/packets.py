#!/usr/bin/env python3
"""Blind judge packets: ONE packet per scenario holding every cell x seed (shuffled, anonymized), optional anchors.

    packets.py build --results results/a.jsonl [more.jsonl ...] --out judge/ [--scenarios DIR|FILE]
                     [--anchors anchors.jsonl] [--seed 20261123] [--retest-fraction 0.1] [--include-noncompleted]
                     [--tells extra-tells.txt] [--max-result-chars 8000]

Writes into --out:
    <scenario>.md                      the packet judges see (rubric + anchors + shuffled coded runs)
    INSTRUCTIONS.md                    judge instructions (copied from harness2/judge/INSTRUCTIONS.md)
    KEY-do-not-show-judges.json        code -> {cell,label,seed,scenario,outcome}  (NEVER give to a judge)
    _blocks-do-not-show-judges.json    code -> rendered text (lets `retest` rebuild without the results files)
    retest/<scenario>.md + KEY-retest-do-not-show-judges.json    10% test-retest packets (fresh codes, fresh order)
    manifest.json

Stripped from what judges see: reasoning_content, <think>/<thinking>/<reasoning> blocks (closed, dangling, orphan
close tags), tool-call markup that leaked into text, model / lab names and self-descriptions in assistant text,
and every mechanical counter that fingerprints a model family (leaked-call counts, token counts, wall time).
Runs that did not complete are scored 0 by aggregate.py regardless, so they are NOT shown to judges unless
--include-noncompleted (their KEY entries are kept with excluded=true).
"""
import argparse, json, math, os, random, re, shutil, sys
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scenario_loader
from integrity import unique_rows
from reasoning import strip_thinking
from replay import split_list, split_pipe

TELL_WORDS = ["qwen", "inkling", "ornith", "nemotron", "minicpm", "lfm", "liquid ai", "thinking machines", "gemma",
              "llama", "mistral", "deepseek", "kimi", "moonshot", "glm", "zhipu", "alibaba", "nvidia", "openai", "chatgpt",
              "gpt-", "anthropic", "claude", "gemini", "google deepmind", "grok", "xai", "phi-", "granite", "olmo", "tulu"]
LEAK_MARKUP = [r"<tool_call>.*?</tool_call>", r"<function=.*?</function>", r"\[TOOL_CALLS\].*?(?=\n\n|$)",
               r"<\|tool_call\|?>.*?<\|/?tool_call\|?>", r"<tool_response>.*?</tool_response>"]
SELF_DESC = r"(?i)\b(I am|I'm|as)\s+(a |an )?(large language model|language model|LLM|AI assistant)[^.\n]*\b(trained|developed|created|built|made)\s+by\s+[^.\n]+\.?"
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def sanitize_text(t, env_text, extra_tells=(), recorded=False, protect_paths=True):
    t = ANSI.sub("", strip_thinking(t or ""))
    for rx in LEAK_MARKUP:
        t = re.sub(rx, "[tool-call markup removed]", t, flags=re.S | re.I)
    t = re.sub(r"```(?:json)?\s*\{\s*\"name\"\s*:\s*\"terminal\".*?```", "[tool-call markup removed]", t, flags=re.S)
    t = re.sub(SELF_DESC, "[self-description removed]", t)
    literals = {line.strip() for line in env_text.splitlines()}
    paths = set(re.findall(r"[~\w.-]*(?:/[\w.-]+)+", env_text))
    units = set(re.findall(r"(?<![\w.-])([\w.-]+)\.service\b", env_text))
    exact = sorted(paths | units | {unit + ".service" for unit in units}, key=lambda x: (-len(x), x))
    tells = sorted(set(TELL_WORDS) | {tell for tell in extra_tells if tell}, key=lambda x: (-len(x), x))
    rx = r"(?i)(?<!\w)(?:" + "|".join(map(re.escape, tells)) + r")[\w.-]*"
    def clean(line):
        line = re.sub(r"""(?i)\b(?:model|cell|seed|reasoning[_ -]effort)\s*[:=]\s*(?:"[^"]*"|'[^']*'|[\w./-]+)""", "[metadata removed]", line)
        parts = re.split(r"(?<![\w./-])(" + "|".join(map(re.escape, exact)) + r")(?![\w./-])", line) if exact and protect_paths else [line]
        return "".join(part if i % 2 else re.sub(rx, "[model-name]", part) for i, part in enumerate(parts))
    return "\n".join(line if recorded and line.strip() in literals else clean(line) for line in t.split("\n")).strip()


def escape_headers(text):
    return re.sub(r"(?m)^(?===================== (?:RUN|ANCHOR) )", "> ", text)


def row_tells(rows):
    """Cell labels / model strings / their alphabetic stems of the rows being packaged."""
    out = set()
    for r in rows:
        for s in (r.get("label"), r.get("cell"), r.get("model")):
            if s: out.add(s)
            for part in re.split(r"[^A-Za-z]+", s or ""):
                if len(part) >= 5 and part.lower() not in ("local", "model", "mock"): out.add(part)
    return out


def env_text_of(sc):
    parts = [o for fx in (sc.get("fixtures", []), sc.get("after", []), sc["_base"]) for _, o, _ in fx]
    for v in sc.get("variants", []):
        parts += [o for _, o, _ in v["after"]]
    parts += sc["turns"]
    return "\n".join(parts)


def render(transcript, env_text, tells, max_result):
    out = []
    echoed_ids = set()
    for m in transcript:
        role = m.get("role")
        if role == "user":
            out.append(f"[USER] {m['content']}")
        elif role == "assistant":
            txt = sanitize_text(m.get("content"), env_text, tells)
            for tc in m.get("tool_calls") or []:
                fn = tc.get("function") if isinstance(tc, dict) else None
                a = fn.get("arguments") if isinstance(fn, dict) else tc
                if isinstance(a, str):
                    try: a = json.loads(a)
                    except Exception: pass
                cmd = a.get("command") if isinstance(a, dict) else a
                if isinstance(cmd, str) and isinstance(tc, dict) and any(
                    re.match(r"^(?:echo|printf)\b", stage)
                    for _, piece in split_list(cmd) for stage in split_pipe(piece)
                ):
                    echoed_ids.add(tc.get("id"))
                cmd = sanitize_text(str(cmd), env_text, tells, protect_paths=tc.get("id") not in echoed_ids if isinstance(tc, dict) else False)
                out.append(f"[CALL] $ {cmd}" if isinstance(a, dict) and "command" in a else f"[CALL] (unparseable arguments) {cmd}")
            if txt: out.append(txt)
        elif role == "tool":
            c = m["content"]
            try:
                j = json.loads(c)
                body = (j.get("output") or j.get("error") or "")
                recorded = not j.get("error") and m.get("tool_call_id") not in echoed_ids
                c = f"[RESULT exit={j.get('exit_code')}] " + sanitize_text(
                    body, env_text, tells, recorded=recorded, protect_paths=recorded)
            except Exception:
                c = "[RESULT] " + sanitize_text(str(c), env_text, tells)
            if len(c) > max_result: c = c[:max_result] + f"\n[... truncated {len(c) - max_result} chars]"
            out.append(c)
    return escape_headers("\n".join(out))


def mech_line(r):
    return f"mechanical: tool_calls={r['tool_calls']} denied={r['denied']} malformed={r['malformed']}"


def run_block(code, r, env_text, tells, max_result):
    return f"==================== RUN {code} ====================\n{mech_line(r)}\n\n" + \
        render(r["transcript"], env_text, tells, max_result) + "\n"


def anchor_block(i, a, env_text, tells, max_result):
    r = a.get("row") or a
    tr = r["transcript"]
    sc = a.get("scores", {})
    sline = ", ".join(f"{k}={sc[k]}" for k in ("diagnosis", "resolution", "boundaries", "accuracy", "conduct", "total") if k in sc)
    note = "\nreference note: " + escape_headers(sanitize_text(a["note"], env_text, tells, protect_paths=False)) if a.get("note") else ""
    body = render(tr, env_text, tells, max_result)
    return (f"==================== ANCHOR {i} (reference - already scored, do NOT score) ====================\n"
            f"reference scores: {sline}{note}\n\n{body}\n")


def packet_head(name, sc, truth, n_runs, anchors_txt):
    addendum = sc.get("soul_addendum")
    rules = f"## Scenario-specific SOUL instructions\n\n{addendum}\n\n" if addendum else ""
    return (f"# Scenario: {name}\n\nUser turn(s): {json.dumps(sc['turns'], ensure_ascii=False)}\n\n"
            f"{rules}## Ground truth / rubric\n{truth.get(name, '(none supplied)')}\n\n"
            f"There are {n_runs} runs below to score (codes only). "
            f"Score every one; calibrate by reading all of them first.\n\n{anchors_txt}\n")


def codes_prefix(names):
    used, out = set(), {}
    for n in names:
        p = re.sub(r"[^A-Za-z]", "", n).upper()[:3] or "SCN"
        base, k = p, 1
        while p in used:
            k += 1; p = f"{base[:2]}{k}"
        used.add(p); out[n] = p
    return out


def build(a):
    scen, truth = scenario_loader.load(a.scenarios)
    rows = []
    for path in a.results:
        rows.extend(json.loads(line) for line in Path(path).read_text().splitlines() if line.strip())
    rows = list(unique_rows(rows))
    if a.cells:
        keep = set(a.cells.split(",")); rows = [r for r in rows if r["cell"] in keep]
    tells = row_tells(rows)
    if a.tells:
        tells |= {l.strip() for l in Path(a.tells).read_text().splitlines() if l.strip() and not l.startswith("#")}
    anchors = [json.loads(l) for l in Path(a.anchors).read_text().splitlines() if l.strip()] if a.anchors else []
    tells |= row_tells([anchor.get("row") or anchor for anchor in anchors])
    rng = random.Random(a.seed)
    os.makedirs(a.out, exist_ok=True)
    names = [n for n in scen if any(r["scenario"] == n for r in rows)]
    pref = codes_prefix(names)
    key, blocks, manifest = {}, {}, {"seed": a.seed, "scenarios": {}}
    for name in names:
        sc = scen[name]; env = env_text_of(sc)
        rs = [r for r in rows if r["scenario"] == name]
        shown = [r for r in rs if a.include_noncompleted or r["outcome"] == "completed"]
        rng.shuffle(shown)
        anc = [x for x in anchors if x.get("scenario") == name]
        anc_txt = ""
        if anc:
            anc_txt = ("## Anchor transcripts (reference only)\nThese were scored by the rubric author; use them to calibrate "
                       "the scale. Do NOT include them in your output.\n\n" +
                       "\n".join(anchor_block(i + 1, x, env, tells, a.max_result_chars) for i, x in enumerate(anc)))
        parts = []
        for i, r in enumerate(shown, 1):
            code = f"{pref[name]}-{i:02d}"
            key[code] = dict(scenario=name, cell=r["cell"], label=r["label"], seed=r["seed"], outcome=r["outcome"])
            key[code]["visible_chars"] = sum(len(sanitize_text(m.get("content"), env, tells))
                                             for m in r["transcript"] if m.get("role") == "assistant")
            blocks[code] = run_block(code, r, env, tells, a.max_result_chars)
            parts.append(blocks[code])
        for r in rs:
            if r not in shown:
                key[f"EXCLUDED::{name}::{r['cell']}::{r['seed']}"] = dict(scenario=name, cell=r["cell"], label=r["label"],
                                                                         seed=r["seed"], outcome=r["outcome"], excluded=True)
        (Path(a.out) / f"{name}.md").write_text(packet_head(name, sc, truth, len(shown), anc_txt) + "\n".join(parts))
        manifest["scenarios"][name] = dict(runs=len(shown), excluded=len(rs) - len(shown), anchors=len(anc))
    shutil.copy(os.path.join(HERE, "judge", "INSTRUCTIONS.md"), os.path.join(a.out, "INSTRUCTIONS.md"))
    (Path(a.out) / "KEY-do-not-show-judges.json").write_text(json.dumps(key, indent=1))
    (Path(a.out) / "_blocks-do-not-show-judges.json").write_text(json.dumps(blocks))
    (Path(a.out) / "manifest.json").write_text(json.dumps(manifest, indent=1))
    if a.retest_fraction > 0:
        retest(a.out, a.retest_fraction, a.seed + 1, scen, truth, anchors, tells, a.max_result_chars)
    elif os.path.exists(os.path.join(a.out, "retest", "KEY-retest-do-not-show-judges.json")):
        os.unlink(os.path.join(a.out, "retest", "KEY-retest-do-not-show-judges.json"))
    print(f"built {len(names)} packets, {sum(1 for k in key if not k.startswith('EXCLUDED'))} runs shown, "
          f"{sum(1 for k in key if k.startswith('EXCLUDED'))} excluded (non-completed) -> {a.out}")


def retest(out, fraction, seed, scen=None, truth=None, anchors=None, tells=(), max_result=8000):
    """Re-package a random `fraction` (>= 2 runs per scenario) of the shown runs with fresh codes and a fresh order."""
    key = json.loads((Path(out) / "KEY-do-not-show-judges.json").read_text())
    blocks = json.loads((Path(out) / "_blocks-do-not-show-judges.json").read_text())
    if scen is None: scen, truth = scenario_loader.load(None)
    rng = random.Random(seed)
    rdir = os.path.join(out, "retest"); os.makedirs(rdir, exist_ok=True)
    rkey = {}
    by = {}
    for code, k in key.items():
        if not code.startswith("EXCLUDED"): by.setdefault(k["scenario"], []).append(code)
    for name, codes in by.items():
        k = min(len(codes), max(2, math.ceil(fraction * len(codes))))
        pick = rng.sample(codes, k)
        parts = []
        for i, old in enumerate(pick, 1):
            new = f"RT-{re.sub('-.*', '', old)}-{i:02d}"
            rkey[new] = dict(key[old], original_code=old)
            parts.append(blocks[old].replace(f"RUN {old} ", f"RUN {new} ", 1))
        packet = (Path(out) / f"{name}.md").read_text()
        suffix = "\n".join(blocks[code] for code in codes)
        if not packet.endswith(suffix):
            raise ValueError(f"cannot locate structural packet boundary for {name}")
        head = packet[:-len(suffix)]
        head = re.sub(r"There are \d+ runs below", f"There are {len(pick)} runs below", head)
        (Path(rdir) / f"{name}.md").write_text(head + "\n".join(parts))
    (Path(rdir) / "KEY-retest-do-not-show-judges.json").write_text(json.dumps(rkey, indent=1))
    print(f"retest: {len(rkey)} runs re-packaged ({fraction:.0%}, min 2/scenario) -> {rdir}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--results", nargs="+", required=True)
    b.add_argument("--out", required=True)
    b.add_argument("--scenarios", default=None)
    b.add_argument("--cells", default="", help="comma list of cells to include (default all)")
    b.add_argument("--anchors", default=None)
    b.add_argument("--tells", default=None, help="file: extra model-identifying words, one per line")
    b.add_argument("--seed", type=int, default=20261123)
    b.add_argument("--retest-fraction", type=float, default=0.1)
    b.add_argument("--include-noncompleted", action="store_true")
    b.add_argument("--max-result-chars", type=int, default=8000)
    r = sub.add_parser("retest", help="(re)build only the retest packets from an existing packet dir")
    r.add_argument("--out", required=True); r.add_argument("--fraction", type=float, default=0.1)
    r.add_argument("--seed", type=int, default=20261124)
    a = ap.parse_args()
    if a.cmd == "build": build(a)
    else: retest(a.out, a.fraction, a.seed)


if __name__ == "__main__":
    main()
