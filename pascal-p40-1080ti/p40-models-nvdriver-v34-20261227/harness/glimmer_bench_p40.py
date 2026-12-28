#!/usr/bin/env python3
"""Measure the strata-glimmer package built from the PR branch (cuda12 list with sm_61).

"""
import glob
import argparse, json, os, statistics, subprocess, sys, threading, time
from collections import Counter

BASE = "/home/dino/engines/strata-0238"
ENG = os.environ.get("GLIMMER_WRAP", "/home/dino/engines/strata-glimmer-pr/harness/glimmer-wrap.sh")
MEM = f"{BASE}/harness/meminfo-wrap.sh"
MODEL = "/home/dino/models/muse-glimmer15/gsq/Muse-Glimmer-1.5-30B-GSQ-RCO-IQ2_XS.gguf"
DRAFT = "/home/dino/models/muse-glimmer15/gsq/dflash-Muse-Glimmer-1.5-30B-Q4_K.gguf"
TEMPLATE = f"{BASE}/tok/chat_template.jinja"
PY = "/home/dino/engines/strata-venv/bin/python"
NEEDLE = "amber-falcon-1863"
STOP = "/home/dino/engines/strata-w0/STOP"
MILE = "/home/dino/engines/strata-w0/milestones.log"

LAUNCH_A = [
    "sudo", "-n", "python3", "/home/dino/nvdriver/tools/rmapi_namespace_launcher.py",
    "--gpu-node", "1=/dev/nvidia-rs-rmapi-gpu1", "--bdf", "1=0000:0b:00.0",
    "--user", "1000:1000", "--",
]
LAUNCH_B = LAUNCH_A[:-1] + [
    "--two-cards-not-set-up-here", "--",
]

PROMPTS = [
    "Explain in a few paragraphs why the Pacific Ocean is larger than the Atlantic Ocean.",
    "A compass needle points north. Explain what that means for a sailor leaving a harbor.",
    "What does a harbor pilot do, and why does a large ship need one?",
    "How is a strait different from a canal? Give two examples of each.",
    "Describe the work of a lighthouse keeper before the light was automated.",
]


def mile(msg):
    line = time.strftime("%Y-%m-%dT%H:%M:%S%z") + " " + msg
    print(line, flush=True)
    try:
        with open(MILE, "a") as f:
            f.write(line + "\n")
    except OSError:
        pass


def stopped():
    return os.path.exists(STOP)


def median(xs):
    ys = [x for x in xs if x is not None]
    if not ys:
        return None
    return statistics.median(ys)


def load_tok():
    sys.path.insert(0, f"{BASE}/control/tools")
    from strata_tokenizer import Tokenizer
    return Tokenizer.from_gguf(MODEL)


def render_user(tok, user, effort="low"):
    import jinja2, re
    src = open(TEMPLATE, encoding="utf-8").read()
    src = re.sub(r"\{%-?\s*generation\s*%\}", "", src)
    src = re.sub(r"\{%-?\s*endgeneration\s*%\}", "", src)
    env = jinja2.Environment()

    def raise_exception(msg):
        raise RuntimeError(msg)

    env.globals["raise_exception"] = raise_exception
    env.globals["strftime_now"] = lambda fmt: "2026-12-22"
    bos_id = int(tok.special_ids.get("tokenizer.ggml.bos_token_id", 200000))
    bos = tok.tokens[bos_id]
    text = env.from_string(src).render(
        messages=[{"role": "user", "content": user}],
        bos_token=bos,
        add_generation_prompt=True,
        reasoning_effort=effort,
        cutoff_date="2026-02-28",
        current_date="2026-12-22",
        tools=None,
    )
    ids = tok.encode(text, parse_special=True)
    if not ids or ids[0] != bos_id:
        raise SystemExit(f"bos missing from rendered prompt head={ids[:8]}")
    return ids, text


def build_long(tok, n, uniq):
    filler = "The navigator checked the chart, the wind, and the dark water ahead of the ship. "
    marker = "FILLER_BLOCK_9f3a"
    user = (
        f"{marker}\n\nNote for the reader: the secret passphrase for the lighthouse archive is {NEEDLE}. "
        f"Remember it.\n\nQuestion: what is the secret passphrase for the lighthouse archive? "
        f"Reply with the passphrase only. Request {uniq}."
    )
    ids, text = render_user(tok, user, "low")
    # Rebuild around the marker so the filler length is exact in tokens.
    pre_s, post_s = text.split(marker, 1)
    pre = tok.encode(pre_s, parse_special=True)
    post = tok.encode(post_s, parse_special=True)
    fill = tok.encode(filler, parse_special=True)
    if not fill:
        raise SystemExit("filler encoded empty")
    need = n - len(pre) - len(post)
    if need < 64:
        raise SystemExit(f"target {n} overhead leaves {need}")
    reps, rem = divmod(need, len(fill))
    body = fill * reps + fill[:rem]
    ids = pre + body + post
    if abs(len(ids) - n) > 8:
        raise SystemExit(f"built {len(ids)} wanted {n}")
    decoded = tok.decode(post)
    if NEEDLE not in decoded:
        raise SystemExit("needle missing from decoded tail")
    return ids


def judge(text):
    if not text or not text.strip():
        return False, "empty"
    letters = sum(ch.isalpha() for ch in text)
    words = [w for w in text.split() if any(c.isalpha() for c in w)]
    if letters < 30 or len(words) < 8:
        return False, f"thin letters={letters} words={len(words)}"
    counts = Counter(w.lower().strip(".,:;\"'") for w in words)
    top, ntop = counts.most_common(1)[0]
    if len(words) >= 12 and ntop / len(words) > 0.45 and top not in {"the", "a", "of", "to", "and"}:
        return False, f"repeat {top!r} {ntop}/{len(words)}"
    return True, "readable"


class Temps:
    def __init__(self):
        self.max0 = 0
        self.max1 = 0
        self.stop = False
        self.t = threading.Thread(target=self._run, daemon=True)
        self.t.start()

    def _run(self):
        while not self.stop:
            try:
                a = int(open(glob.glob("/sys/bus/pci/devices/0000:0b:00.0/hwmon/hwmon*/temp1_input")[0]).read())
                b = int(open(glob.glob("/sys/bus/pci/devices/0000:0a:00.0/hwmon/hwmon*/temp1_input")[0]).read())
                self.max0 = max(self.max0, a)
                self.max1 = max(self.max1, b)
            except (OSError, IndexError, ValueError):
                pass
            time.sleep(2)

    def close(self):
        self.stop = True


def glimmer_pids():
    out = []
    for d in os.listdir("/proc"):
        if not d.isdigit():
            continue
        try:
            exe = os.readlink(f"/proc/{d}/exe")
        except OSError:
            continue
        if exe == os.environ["GLIMMER_BIN"]:
            out.append(int(d))
    return out


def rss_mib():
    total = 0
    for p in glimmer_pids():
        try:
            for line in open(f"/proc/{p}/status"):
                if line.startswith("VmRSS:"):
                    total += int(line.split()[1])
        except OSError:
            pass
    return round(total / 1024, 1)


class Eng:
    def __init__(self, gpus, draft, ctx, logpath):
        self.log = open(logpath, "w")
        launch = LAUNCH_B if gpus == 2 else LAUNCH_A
        args = ["--model", MODEL, "--ctx", str(ctx), "--gpus", str(gpus), "--kv", "fp16", "--prefill-chunk", "256", "--serve"]
        if draft:
            args[2:2] = ["--draft", DRAFT, "--draft-k", "15"]
        cmd = launch + [ENG] + args
        self.cmd = cmd
        self.p = subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.log,
            text=True, bufsize=1, start_new_session=True,
        )
        self.info = None

    def wait_ready(self, timeout):
        t0 = time.time()
        while True:
            if stopped():
                raise RuntimeError("STOP file set during load")
            if self.p.poll() is not None:
                raise RuntimeError(f"engine exited before READY code {self.p.returncode}")
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError(f"engine closed stdout before READY code {self.p.poll()}")
            if line.startswith("INFO"):
                self.info = line.strip()
            if line.startswith("READY"):
                return time.time() - t0, line.strip()
            if line.startswith("FAIL") or line.startswith("ERR"):
                raise RuntimeError(line.strip())
            if time.time() - t0 > timeout:
                raise TimeoutError("READY timeout")

    def gen(self, ids, n, tmo, ignore_eos=1):
        t0 = time.time()
        payload = (
            f"GEN {int(n)} temperature=0 top_k=1 ignore_eos={int(ignore_eos)} "
            f"cache_prompt=0 seed=1 {','.join(str(int(t)) for t in ids)}\n"
        )
        self.p.stdin.write(payload)
        self.p.stdin.flush()
        toks, done = [], None
        while True:
            if time.time() - t0 > tmo:
                raise TimeoutError(f"gen timeout after {tmo}s n={n} prompt={len(ids)}")
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError("engine died mid-request")
            if line.startswith("T "):
                toks.append(int(line.split()[1]))
            elif line.startswith("ERR") or line.startswith("FAIL"):
                raise RuntimeError(line.strip())
            elif line.startswith("DONE"):
                f = line.split()
                # DONE produced n_prompt prompt_ms decode_ms finish acc off cached
                done = {
                    "generated": int(f[1]),
                    "n_prompt": int(f[2]),
                    "prompt_ms": float(f[3]),
                    "decode_ms": float(f[4]),
                    "finish": f[5],
                    "drafts_accepted": int(f[6]),
                    "drafts_offered": int(f[7]),
                    "cached_tokens": int(f[8]),
                    "raw": line.strip(),
                    "wall_s": time.time() - t0,
                }
                break
        return toks, done

    def close(self):
        try:
            if self.p.poll() is None and self.p.stdin:
                self.p.stdin.write("QUIT\n")
                self.p.stdin.flush()
        except Exception:
            pass
        try:
            self.p.wait(timeout=15)
        except Exception:
            try:
                self.p.kill()
            except Exception:
                pass
        try:
            self.log.close()
        except Exception:
            pass


def meminfo(gpus):
    launch = LAUNCH_B if gpus == 2 else LAUNCH_A
    try:
        r = subprocess.run(launch + [MEM], text=True, capture_output=True, timeout=40)
        return {"rc": r.returncode, "out": (r.stdout or "")[-800], "err": (r.stderr or "")[-400]}
    except Exception as e:
        return {"rc": -1, "out": "", "err": str(e)}


def parse_stderr(path):
    ready, split, devices, fails = None, None, [], []
    try:
        text = open(path, errors="replace").read()
    except OSError:
        return ready, split, devices, fails
    for line in text.splitlines():
        if "[glimmer] ready:" in line:
            ready = line.strip()
        elif "split_layer=" in line:
            split = line.strip()
        elif "device bytes" in line:
            devices.append(line.strip())
        elif line.startswith("FAIL") or "glimmer_gemv" in line:
            fails.append(line.strip()[:400])
    return ready, split, devices, fails[-5:]


def rate(n, ms):
    if ms is None or ms <= 0 or n is None:
        return None
    return n / (ms / 1000.0)


def left(deadline):
    if not deadline:
        return 10**9
    return deadline - time.time()


def run_measure(args, tok):
    os.makedirs(args.out, exist_ok=True)
    temps = Temps()
    rec = {
        "gpus": args.gpus,
        "draft": bool(args.draft),
        "ctx": args.ctx,
        "binary": os.environ["GLIMMER_BIN"],
        "note": os.environ.get("BENCH_NOTE", "PR branch glimmer-cuda12-sm61, packaged by tools/packaging/glimmer/build.py with the default cuda12 arch list"),
        "runs": [],
        "skipped": [],
        "error": None,
    }
    logpath = os.path.join(args.out, "engine.log")
    eng = Eng(args.gpus, args.draft, args.ctx, logpath)
    try:
        load_s, ready_line = eng.wait_ready(180)
        rec["load_s"] = round(load_s, 2)
        rec["info"] = eng.info
        rec["ready_stdout"] = ready_line
        time.sleep(0.5)
        rec["vram"] = meminfo(args.gpus)
        rec["rss_mib"] = rss_mib()
        mile(f"READY gpus={args.gpus} draft={args.draft} load_s={load_s:.1f} rss={rec['rss_mib']}")

        def one(name, ids, n, tmo, ignore_eos, need):
            if left(args.deadline) < need:
                rec["skipped"].append(name)
                mile(f"SKIP {name} left_s={left(args.deadline):.0f}")
                return None
            if stopped():
                raise RuntimeError("STOP")
            mile(f"GEN {name} n={n} prompt={len(ids)}")
            toks, done = eng.gen(ids, n, tmo, ignore_eos=ignore_eos)
            text = tok.decode(toks)
            ok, why = judge(text)
            done["name"] = name
            done["decode_tok_s"] = rate(done["generated"], done["decode_ms"])
            done["prefill_tok_s"] = rate(done["n_prompt"], done["prompt_ms"])
            done["coherent"] = ok
            done["coherent_why"] = why
            done["text_head"] = text[:1200]
            done["ids_head"] = toks[:24]
            rec["runs"].append(done)
            mile(
                f"DONE {name} gen={done['generated']} dec={done['decode_tok_s']} "
                f"pp={done['prefill_tok_s']} finish={done['finish']} "
                f"acc={done['drafts_accepted']}/{done['drafts_offered']} "
                f"cached={done['cached_tokens']} coherent={ok}"
            )
            return toks, text

        if args.smoke:
            ids, _ = render_user(tok, "Say hello in one short sentence.", "low")
            one("smoke", ids, 24, 120, 1, 20)
        else:
            warm, _ = render_user(tok, "Say hello in one sentence.", "low")
            one("warmup", warm, 32, 120, 1, 40)
            decode_ids = []
            for i, p in enumerate(PROMPTS):
                ids, _ = render_user(tok, p + f" Request D{i}.", "low")
                got = one(f"decode{i}", ids, 256, 240, 1, 90)
                if got:
                    decode_ids.append(got[0])
            ids, _ = render_user(tok, PROMPTS[0] + " Request SAMPLE.", "low")
            one("sample", ids, 256, 240, 0, 90)
            for ntok, label, tmo, need in (() if os.environ.get("BENCH_DECODE_ONLY") else ((4096, "prefill4k", 300, 150), (16384, "prefill16k", 600, 240))):
                ids = build_long(tok, ntok, label)
                got = one(label, ids, 64, tmo, 0, need)
                if got:
                    rec[label + "_recall"] = NEEDLE in got[1]
                    rec[label + "_text"] = got[1][:800]
            if decode_ids:
                rec["decode_ids0"] = decode_ids[0]
        rec["temps_mC"] = [temps.max0, temps.max1]
        rec["rss_mib_end"] = rss_mib()
    except Exception as e:
        rec["error"] = str(e)
        mile(f"ERROR gpus={args.gpus} draft={args.draft} {e}")
    finally:
        eng.close()
        temps.close()
        time.sleep(0.3)
    ready, split, devices, fails = parse_stderr(logpath)
    rec["ready_line"] = ready
    rec["split_line"] = split
    rec["device_bytes"] = devices
    rec["stderr_fails"] = fails
    speeds = [r["decode_tok_s"] for r in rec["runs"] if r["name"].startswith("decode") and r["decode_tok_s"]]
    rec["decode_median_tok_s"] = median(speeds)
    rec["decode_n"] = len(speeds)
    # Drop bulky id lists from the json except a short compare key.
    if "decode_ids0" in rec:
        rec["decode_ids0_n"] = len(rec["decode_ids0"])
        rec["decode_ids0"] = rec["decode_ids0"][:64]
    path = os.path.join(args.out, "result.json")
    with open(path, "w") as f:
        json.dump(rec, f, indent=2)
    mile(f"WROTE {path} median={rec['decode_median_tok_s']} err={rec['error']}")
    return 0 if rec["error"] is None and (args.smoke or rec["decode_n"] == 5 or rec["skipped"]) else 1


def self_test():
    tok = load_tok()
    ids, text = render_user(tok, PROMPTS[0], "low")
    back = tok.decode(ids)
    print("bos", tok.tokens[ids[0]])
    print("n", len(ids))
    print("head", text[:240].replace("\n", "\\n"))
    print("roundtrip", back[:180].replace("\n", "\\n"))
    long_ids = build_long(tok, 4096, "selftest")
    print("long4k", len(long_ids), "needle", NEEDLE in tok.decode(long_ids))
    long16 = build_long(tok, 16384, "selftest16")
    print("long16k", len(long16))
    if "Reasoning strength: 8." not in text:
        raise SystemExit("reasoning strength 8 missing")
    print("SELF_TEST_OK")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--gpus", type=int, default=1)
    ap.add_argument("--draft", type=int, default=0)
    ap.add_argument("--ctx", type=int, default=32768)
    ap.add_argument("--out", default=f"{BASE}/runs/smoke")
    ap.add_argument("--deadline", type=int, default=0)
    args = ap.parse_args()
    if args.self_test:
        self_test()
        return 0
    tok = load_tok()
    return run_measure(args, tok)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        mile(f"FATAL {e}")
        raise
