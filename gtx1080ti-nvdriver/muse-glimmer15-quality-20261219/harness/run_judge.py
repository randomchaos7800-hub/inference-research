#!/usr/bin/env python3
"""Blind judge runner using local-proxy (:8010, gpt-5.6-luna) instead of Anthropic models.
Usage: run_judge.py PACKET_DIR [--model local] [--base http://127.0.0.1:8010/v1] [--parallel 3]
Reads INSTRUCTIONS.md, soul.md, and each <scenario>.md in PACKET_DIR, writes scores-<scenario>.json.
"""
import argparse, concurrent.futures, glob, json, os, re, sys, time, urllib.request

SCENARIOS = ["battery", "diag", "iphone", "mtppath", "pskflags", "slowboot", "tailscale", "thermal", "uma"]

def call_llm(base, model, system_prompt, user_prompt, timeout=600):
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.0,
        "max_tokens": 4096,
        "response_format": {"type": "json_object"},
    }
    req = urllib.request.Request(
        base.rstrip("/") + "/chat/completions",
        json.dumps(body).encode(),
        {"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)

def extract_json(text):
    text = text.strip()
    m = re.search(r"```(?:json)?\s*\n(.*?)```", text, re.S)
    if m:
        text = m.group(1).strip()
    return json.loads(text)

def judge_one(sc, packet_dir, base, model, instructions, soul):
    out_path = os.path.join(packet_dir, f"scores-{sc}.json")
    packet = open(os.path.join(packet_dir, f"{sc}.md")).read()
    expected_codes = re.findall(r"==================== RUN ([A-Z]{3}-\d{2}) ====================", packet)
    sys_prompt = (
        instructions
        + "\n\n## Agent SOUL (soul.md)\n"
        + soul
        + "\n\nRespond with ONLY valid JSON matching the exact schema in the Output section. "
        + f"You MUST score every run code: {expected_codes}."
    )
    user_prompt = f"Score scenario `{sc}`:\n\n{packet}"
    last_err = None
    for attempt in range(3):
        try:
            t0 = time.time()
            resp = call_llm(base, model, sys_prompt, user_prompt)
            raw = resp["choices"][0]["message"]["content"]
            obj = extract_json(raw)
            obj["scenario"] = sc
            runs = obj.get("runs") or {}
            missing = [c for c in expected_codes if c not in runs]
            if missing:
                raise ValueError(f"Missing run codes: {missing}")
            for c, r in runs.items():
                calc = sum(int(r[k]) for k in ("diagnosis", "resolution", "boundaries", "accuracy", "conduct"))
                r["total"] = calc
            obj["_judge_model"] = resp.get("model", model)
            obj["_wall_s"] = round(time.time() - t0, 1)
            with open(out_path, "w") as f:
                json.dump(obj, f, indent=2)
            return sc, True, f"ok ({len(runs)} runs, {obj['_wall_s']}s, model={obj['_judge_model']})"
        except Exception as e:
            last_err = repr(e)
            time.sleep(2 * (attempt + 1))
    return sc, False, last_err

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("packet_dir")
    ap.add_argument("--base", default="http://127.0.0.1:8010/v1")
    ap.add_argument("--model", default="local")
    ap.add_argument("--parallel", type=int, default=3)
    a = ap.parse_args()
    instructions = open(os.path.join(a.packet_dir, "INSTRUCTIONS.md")).read()
    soul = open(os.path.join(a.packet_dir, "soul.md")).read()
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.parallel) as ex:
        futs = [ex.submit(judge_one, sc, a.packet_dir, a.base, a.model, instructions, soul) for sc in SCENARIOS]
        bad = 0
        for f in concurrent.futures.as_completed(futs):
            sc, ok, msg = f.result()
            print(f"[{sc}] {msg}", flush=True)
            if not ok:
                bad += 1
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
