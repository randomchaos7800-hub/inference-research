#!/usr/bin/env python3
"""Drive isolated Strata 0.1.89 (app 0.2.37, CUDA 12 fat binary, sm_61 included)
over the engine's own --serve GEN protocol. No STRATA_* environment is set.
The process that launches the engine is `sudo -n`, which resets the environment.
"""
import glob
import argparse, json, os, signal, statistics, subprocess, sys, threading, time

BASE = "/home/dino/engines/strata-w0/q4"
ENG = f"{BASE}/engine/strata"
DATA = os.environ.get("Q4_DATA", "/home/dino/engines/strata-data/iqnl")
TOK_DIR = f"{DATA}/pack-trunk40/tokenizer"
PACK = f"{DATA}/pack-trunk40"
NATIVE = f"{DATA}/trunk40.gguf"
PLE = "/home/dino/llama/models/qwen4/UD-IQ4_NL/Qwen4-35B-A3B-UD-IQ4_NL-00002-of-00002.gguf"
PROFILE = f"{DATA}/expert-profile-40x256.bin"
MTP = f"{DATA}/mtp-rt"
NEEDLE = "amber-falcon-1863"
MILE = f"{BASE}/milestones.log"
STOP = f"{BASE}/STOP"
# STOCK driver: no namespace launcher. A clean environment, and only the P40 visible (by UUID).
SMI = os.environ.get("NVSMI", "/usr/bin/nvidia-smi")
LAUNCH = ["env", "-i", "HOME=/home/dino", "PATH=/usr/bin:/bin", "CUDA_DEVICE_ORDER=PCI_BUS_ID"]  # --gpu overrides CUDA_VISIBLE_DEVICES, so the card is chosen with --gpu
# Help's "SHARD1" is the path metavar. The engine opens that path. A literal
# "SHARD1" fails with "cannot open SHARD1". The IQ pack also refuses to start
# unless --spec is >= 2 and --prefill is set. spec 2 matches production.
# prefill auto is the engine's own chunk (largest up to 8192).
COMMON = [
    "--pack", PACK,
    "--native", NATIVE,
    "--native-dense-gguf", NATIVE,
    "--ple-gguf", PLE,
    "--expert-profile", PROFILE,
    "--expert-cache", "auto",
    "--kv", "int8",
    "--max-context", "131072",
    "--spec", "2",
    "--prefill", "auto",
]

_x = os.environ.get("Q4_EXTRA", "").split()
for _i, _f in enumerate(_x):
    if not _f.startswith("--"): continue
    _v = _x[_i+1:_i+2] if _i+1 < len(_x) and not _x[_i+1].startswith("--") else []
    if _f in COMMON:
        COMMON[COMMON.index(_f)+1:COMMON.index(_f)+2] = _v
    else:
        COMMON += [_f] + _v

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

def load_tok():
    sys.path.insert(0, "/home/dino/engines/strata-0237/control/tools")
    from strata_tokenizer import Tokenizer
    vocab = json.load(open(f"{TOK_DIR}/vocab.json"))
    n = max(vocab.values()) + 1
    if n != len(vocab):
        raise SystemExit(f"vocab is not dense: max+1={n} len={len(vocab)}")
    tokens = [None] * n
    for text, idx in vocab.items():
        tokens[idx] = text
    if any(t is None for t in tokens):
        raise SystemExit("vocab has a missing id")
    merges = open(f"{TOK_DIR}/merges.txt", encoding="utf-8").read().splitlines()
    types = json.load(open(f"{TOK_DIR}/token_type.json"))
    if len(types) != n:
        raise SystemExit(f"token_type length {len(types)} != vocab {n}")
    return Tokenizer(tokens, merges, types, pre="qwen4")

def chat(tok, user, uniq, effort):
    if effort == "off":
        assistant = "<|im_start|>assistant\n<think></think>"
    elif effort == "high":
        assistant = "<|im_start|>assistant\n<think>"
    else:
        raise ValueError(effort)
    text = (
        f"<|im_start|>system\nReasoning effort is set to {effort}. Request {uniq}.<|im_end|>\n"
        f"<|im_start|>user\n{user}<|im_end|>\n"
        f"{assistant}"
    )
    return tok.encode(text, parse_special=True), text

def build_long(tok, n, uniq):
    pre_s = (
        f"<|im_start|>system\nReasoning effort is set to off. Request {uniq}.<|im_end|>\n"
        "<|im_start|>user\nBelow is a long collection of documents.\n\n"
    )
    note_s = (
        f"\n\nNote for the reader: the secret passphrase for the lighthouse archive is {NEEDLE}. Remember it.\n\n"
    )
    tail_s = (
        "\n\nQuestion: what is the secret passphrase for the lighthouse archive? "
        "Reply with the passphrase only.<|im_end|>\n"
        "<|im_start|>assistant\n<think></think>"
    )
    filler_s = "The navigator checked the chart, the wind, and the dark water ahead of the ship. "
    pre = tok.encode(pre_s, parse_special=True)
    note = tok.encode(note_s, parse_special=True)
    tail = tok.encode(tail_s, parse_special=True)
    fill = tok.encode(filler_s, parse_special=True)
    if not fill:
        raise SystemExit("filler encoded empty")
    need = n - len(pre) - len(note) - len(tail)
    if need < 64:
        raise SystemExit(f"target {n} overhead leaves {need}")
    reps, rem = divmod(need, len(fill))
    body = fill * reps + fill[:rem]
    cut = len(body) * 4 // 10
    ids = pre + body[:cut] + note + body[cut:] + tail
    if len(ids) != n:
        raise SystemExit(f"built {len(ids)} wanted {n}")
    if NEEDLE not in tok.decode(ids):
        raise SystemExit("needle missing from decoded prompt")
    return ids

def judge(text):
    if not text or not text.strip():
        return False, "empty"
    letters = sum(ch.isalpha() for ch in text)
    words = [w for w in text.split() if any(c.isalpha() for c in w)]
    if letters < 30 or len(words) < 8:
        return False, f"thin letters={letters} words={len(words)}"
    from collections import Counter
    counts = Counter(w.lower().strip(".,:;\"'") for w in words)
    top, ntop = counts.most_common(1)[0]
    if len(words) >= 12 and ntop / len(words) > 0.45 and top not in {"the", "a", "of", "to", "and"}:
        return False, f"repeat {top!r} {ntop}/{len(words)}"
    return True, "readable"

def median(xs):
    ys = sorted(xs)
    n = len(ys)
    if n == 0:
        return None
    if n % 2:
        return ys[n // 2]
    return (ys[n // 2 - 1] + ys[n // 2]) / 2

class Eng:
    def __init__(self, args, logpath):
        self.log = open(logpath, "w")
        cmd = LAUNCH + [ENG, "--serve"] + args
        self.cmd = cmd
        # sudo resets the environment. No STRATA_*, no CUDA_VISIBLE_DEVICES, no LD_LIBRARY_PATH.
        self.p = subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.log, text=True, bufsize=1,
        )
        self.info = None
        self.stdout_head = []

    def wait_ready(self, timeout):
        t0 = time.time()
        next_note = t0 + 60
        while True:
            if stopped():
                raise RuntimeError("STOP file set during load")
            if time.time() >= next_note:
                mile(f"LOAD_WAIT elapsed_s={int(time.time() - t0)}")
                next_note = time.time() + 60
            line = self.p.stdout.readline()
            if not line:
                rc = self.p.poll()
                raise RuntimeError(f"engine exited before READY (code {rc})")
            if len(self.stdout_head) < 30:
                self.stdout_head.append(line.rstrip("\n")[:300])
            if line.startswith("INFO"):
                self.info = line.strip()
            if line.startswith("READY"):
                return time.time() - t0
            if time.time() - t0 > timeout:
                raise TimeoutError("READY timeout")

    def gen(self, ids, n, tmo):
        t0 = time.time()
        payload = f"GEN {int(n)} {','.join(str(int(t)) for t in ids)}\n"
        self.p.stdin.write(payload)
        self.p.stdin.flush()
        toks, pp, ttft, done, raw = [], [], None, None, None
        while True:
            if time.time() - t0 > tmo:
                raise TimeoutError(f"gen timeout after {tmo}s n={n} prompt={len(ids)}")
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError("engine died mid-request")
            if line.startswith("T "):
                if ttft is None:
                    ttft = time.time() - t0
                toks.append(int(line.split()[1]))
            elif line.startswith("PP "):
                pp.append(line.split()[1:])
            elif line.startswith("ERR"):
                raise RuntimeError(line.strip())
            elif line.startswith("DONE"):
                raw = line.strip()
                f = line.split()
                done = {
                    "generated": int(f[1]),
                    "prompt_tokens": int(f[2]),
                    "prompt_ms": float(f[3]),
                    "decode_ms": float(f[4]),
                    "finish": f[5],
                    "raw": raw,
                }
                if len(f) >= 9:
                    done.update(drafts_accepted=int(f[6]), drafts_offered=int(f[7]), reused=int(f[8]))
                if len(f) >= 11:
                    done.update(hits=int(f[9]), lookups=int(f[10]))
                if len(f) >= 14:
                    done.update(ram_blobs=int(f[11]), file_blobs=int(f[12]), file_mb=float(f[13]))
                if len(f) >= 15:
                    done.update(prompt_read=int(f[14]))
                if len(f) >= 16:
                    try:
                        done.update(offloaded=int(f[15]))
                    except ValueError:
                        pass
                break
            elif line.startswith("INFO") and self.info is None:
                self.info = line.strip()
        wall = time.time() - t0
        read = done.get("prompt_read")
        if read is None:
            read = done["prompt_tokens"] - done.get("reused", 0)
        done["prompt_read_used"] = read
        done["pp_tps"] = round(read / (done["prompt_ms"] / 1000.0), 2) if done["prompt_ms"] > 0 and read > 0 else None
        done["tg_tps"] = round(done["generated"] / (done["decode_ms"] / 1000.0), 3) if done["decode_ms"] > 0 and done["generated"] else None
        done["ttft_s"] = round(ttft if ttft is not None else wall, 3)
        done["wall_s"] = round(wall, 2)
        done["pp_lines"] = len(pp)
        return toks, done

    def close(self):
        try:
            self.p.stdin.write("QUIT\n")
            self.p.stdin.flush()
        except Exception:
            pass
        try:
            self.p.wait(timeout=45)
        except Exception:
            kill_engine("TERM")
            try:
                self.p.wait(timeout=15)
            except Exception:
                kill_engine("KILL")
        try:
            self.log.close()
        except Exception:
            pass

def kill_engine(sig):
    for ent in os.listdir("/proc"):
        if not ent.isdigit():
            continue
        try:
            exe = os.readlink(f"/proc/{ent}/exe")
        except OSError:
            continue
        if exe.startswith(f"{BASE}/engine/strata"):
            subprocess.run(["kill", f"-{sig}", ent], check=False)

def hw(i, name):
    try:
        return int(open(glob.glob(f"/sys/bus/pci/devices/0000:{i}:00.0/hwmon/hwmon*/{name}")[0]).read())
    except Exception:
        return None

class Sampler(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.rows = []
        self.stop = False
        self.hot = 0
        self.tmax = 0

    def run(self):
        while not self.stop:
            row = {"t": round(time.time(), 1)}
            temps = []
            for i, key in (("0b", "g0"), ("0a", "g1")):
                temp = hw(i, "temp1_input")
                row[f"{key}_temp_mC"] = temp
                row[f"{key}_util"] = hw(i, "gpu_util_pct")
                row[f"{key}_power_uW"] = hw(i, "power1_average")
                row[f"{key}_gpc_mhz"] = hw(i, "gpc_clock_mhz")
                row[f"{key}_mem_mhz"] = hw(i, "mem_clock_mhz")
                if temp:
                    temps.append(temp)
            if temps and max(temps) > 80000:
                self.hot += 1
                mile(f"HOT {temps}")
            if temps:
                self.tmax = max(self.tmax, max(temps))
            self.rows.append(row)
            time.sleep(2)

def smi():
    r = subprocess.run(
        [SMI, "-i", "0000:0B:00.0", "--query-gpu=index,name,pci.bus_id,memory.used,memory.total,temperature.gpu,utilization.gpu", "--format=csv,noheader"],
        capture_output=True, text=True,
    )
    lines = [ln for ln in (r.stdout or "").splitlines() if "MiB" in ln or "NVIDIA" in ln or "GTX" in ln]
    if not lines:
        err = (r.stderr or "").strip().splitlines()
        return "SMI_EMPTY " + " | ".join(err[-4:])
    return "\n".join(lines)

def keylines(path):
    want = ("gpu", "GPU", "layer", "split", "mtp", "MTP", "spec", "draft", "DFlash", "dflash",
            "expert", "VRAM", "vram", "sm_", "error", "Error", "OOM", "oom", "CUDA", "Pascal",
            "cache", "KV", "int8", "context")
    out = []
    try:
        with open(path, errors="replace") as f:
            for line in f:
                if any(w in line for w in want):
                    out.append(line.rstrip("\n")[:400])
                    if len(out) >= 180:
                        break
    except OSError:
        pass
    return out

def log_tail(path, n=40):
    try:
        lines = open(path, errors="replace").read().splitlines()
    except OSError:
        return []
    return [ln[:400] for ln in lines[-n:]]

def looks_like_mtp_required(text):
    t = text.lower()
    return "mtp" in t or "draft" in t or "drafter" in t

def looks_like_oom(text):
    t = text.lower()
    return "out of memory" in t or "oom" in t or "cuda error" in t or "failed to allocate" in t

DECODE_USERS = [
    "Explain in a few paragraphs why the Pacific Ocean is larger than the Atlantic Ocean.",
    "Describe how a magnetic compass works, in plain sentences, with one short example.",
    "What does a harbor pilot do during a ship arrival? Answer in a few clear paragraphs.",
    "Explain the difference between a strait and a canal, and give two real examples.",
    "Describe how a lighthouse keeper starts a night watch. Keep it factual and concrete.",
]

def run_config(tok, tag, extra, out_dir, deadline):
    res = {
        "tag": tag,
        "extra": extra,
        "started": time.strftime("%F %T"),
        "note": (
            "Zero STRATA_* env. The 0.1.89 engine exits an IQ pack unless --native is the "
            "GGUF path, --spec is >= 2, and --prefill is set. This run passes trunk40.gguf, "
            "--spec 2 (minimum, same window as production) and --prefill auto "
            "(engine default chunk, up to 8192). "
            "--kv int8 --max-context 131072 --expert-cache auto are flags. "
            "--expert-cache default is 0 (CPU experts); auto is the fitted setting, not an env var. "
            "--vram-reserve-mib is not passed unless the tag says so. "
            "Greedy: GEN carries no sampling keys. "
            "Decode prompts use the chat template default reasoning effort high, so the 256 tokens include the think block. "
            "Prefill prompts use reasoning effort off so the answer is not buried in a think block. "
            "No --peer-pool: the 0.2.37 notes do not mention it and this binary does not have the flag. "
            "Two cards use --gpu 0,1 --layer-split auto."
        ),
    }
    argv = COMMON + extra
    res["argv"] = [ENG, "--serve"] + argv
    open(f"{out_dir}/{tag}.argv.txt", "w").write(" ".join(argv) + "\n")
    logpath = f"{out_dir}/{tag}.engine.log"
    eng = None
    smp = Sampler()
    try:
        if stopped():
            raise RuntimeError("STOP file set, not starting")
        left = deadline - time.time()
        if left < 100:
            raise RuntimeError(f"skip config, only {int(left)}s left before restore margin")
        mile(f"CONFIG_START {tag}")
        load_tmo = 150
        eng = Eng(argv, logpath)
        res["load_s"] = round(eng.wait_ready(load_tmo), 1)
        res["info"] = eng.info
        res["stdout_head"] = eng.stdout_head
        mile(f"READY {tag} load_s={res['load_s']} info={eng.info}")
        res["smi_after_load"] = smi()
        used = int(res["smi_after_load"].split(",")[3].split()[0])
        if used < 10000 or "Tesla P40" not in res["smi_after_load"]:
            raise RuntimeError(f"WRONG CARD: the P40 holds only {used} MiB")
        mile(f"SMI {tag} {res['smi_after_load'].replace(chr(10), ' | ')}")
        smp.start()

        def enough(seconds, what):
            left_now = deadline - time.time()
            if left_now < seconds or stopped():
                mile(f"SKIP {tag} {what} left_s={int(left_now)}")
                res.setdefault("skipped", []).append(what)
                return False
            return True

        # Warmup, not in the median. Effort high, same shape as the decode prompts.
        if enough(60, "decode"):
            warm_ids, _ = chat(tok, "Say hello in one short sentence.", f"{tag}-warm", "high")
            _, warm = eng.gen(warm_ids, 16, tmo=600)
            res["warmup"] = {k: v for k, v in warm.items() if k != "raw"}
            res["warmup"]["raw"] = warm["raw"]
            runs = []
            for i, user in enumerate(DECODE_USERS, start=1):
                if not enough(30, f"decode-{i}"):
                    break
                ids, _ = chat(tok, user, f"{tag}-dec-{i}", "high")
                toks, done = eng.gen(ids, 256, tmo=900)
                text = tok.decode(toks)
                ok, why = judge(text)
                runs.append({
                    "i": i,
                    "prompt_len": len(ids),
                    "text": text,
                    "coherent": ok,
                    "coherent_why": why,
                    **done,
                })
                mile(f"DECODE_ONE {tag} i={i} tg={done.get('tg_tps')} drafts={done.get('drafts_accepted')}/{done.get('drafts_offered')} coherent={ok}")
            res["decode"] = runs
            tg = [r["tg_tps"] for r in runs if r.get("tg_tps") is not None]
            res["decode_median_tg"] = median(tg)
            res["decode_n"] = len(tg)
            offered = sum(r.get("drafts_offered") or 0 for r in runs)
            accepted = sum(r.get("drafts_accepted") or 0 for r in runs)
            res["decode_drafts_accepted"] = accepted
            res["decode_drafts_offered"] = offered
            res["decode_accept_rate"] = round(accepted / offered, 4) if offered else None
            n_ok = sum(1 for r in runs if r["coherent"])
            res["decode_coherent"] = f"{n_ok}/{len(runs)}"
            mile(f"DECODE_DONE {tag} n={len(tg)} median_tg={res['decode_median_tg']} accept={res['decode_accept_rate']} coherent={res['decode_coherent']}")

        for name, ntok, need in (("p4k", 4802, 30), ("p16k", 16384, 60), ("p32k", 32768, 90)):
            if not enough(need, name):
                continue
            mile(f"PREFILL_START {tag} {name} tokens={ntok}")
            ids = build_long(tok, ntok, f"{tag}-{name}")
            # 128 new tokens: enough for a short answer after </think>, cheap next to the prefill.
            toks, done = eng.gen(ids, 128, tmo=180)
            text = tok.decode(toks)
            ok, why = judge(text)
            hit = NEEDLE in text
            res[name] = {
                "built_tokens": len(ids),
                "text": text,
                "needle_hit": hit,
                "coherent": ok,
                "coherent_why": why,
                **done,
            }
            mile(
                f"PREFILL_DONE {tag} {name} pp={done.get('pp_tps')} tg={done.get('tg_tps')} "
                f"read={done.get('prompt_read_used')} reused={done.get('reused')} "
                f"needle={hit} coherent={ok} drafts={done.get('drafts_accepted')}/{done.get('drafts_offered')}"
            )
        res["smi_end"] = smi()
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        why = [ln for ln in log_tail(logpath, 80) if ln.startswith("strata")]
        if why:
            res["error"] += " | " + why[-1][:240]
        mile(f"ERROR {tag} {res['error']}")
    finally:
        smp.stop = True
        if eng is not None:
            eng.close()
            res["exit"] = eng.p.returncode
        else:
            kill_engine("TERM")
        res["temp_max_mC"] = smp.tmax or None
        res["hot_samples"] = smp.hot
        res["samples_n"] = len(smp.rows)
        # Keep the thermal trace. 2s samples over one config are small.
        res["samples"] = smp.rows
        res["keylines"] = keylines(logpath)
        res["engine_log_tail"] = log_tail(logpath)
        res["finished"] = time.strftime("%F %T")
        json.dump(res, open(f"{out_dir}/{tag}.json", "w"))
        mile(f"WROTE {tag} exit={res.get('exit')} error={res.get('error')}")
    return res

def preflight(out_dir):
    t0 = time.time()
    for path in (ENG, NATIVE, PLE, PROFILE, f"{MTP}/dense.bin", f"{TOK_DIR}/vocab.json"):
        if not os.path.exists(path):
            raise SystemExit(f"missing {path}")
    tok = load_tok()
    ids, text = chat(tok, "What is the capital of France?", "preflight", "off")
    back = tok.decode(ids)
    if "<|im_start|>" not in back or "France" not in back:
        raise SystemExit(f"roundtrip failed: {back[:200]!r}")
    if NEEDLE in back:
        raise SystemExit("needle leaked into short prompt")
    high, _ = chat(tok, "Say hello.", "preflight-high", "high")
    high_back = tok.decode(high)
    if not high_back.endswith("<think>") and "<think>" not in high_back:
        raise SystemExit(f"high effort missing think open: {high_back[-80]!r}")
    lens = {}
    for n in (4802, 16384, 32768):
        built = build_long(tok, n, f"preflight-{n}")
        lens[str(n)] = len(built)
        if NEEDLE not in tok.decode(built):
            raise SystemExit(f"needle missing at {n}")
    # Confirm the specials survived as the template, not as broken pieces.
    info = {
        "load_s": round(time.time() - t0, 2),
        "short_tokens": len(ids),
        "short_decode_head": back[:240],
        "high_decode_tail": high_back[-80:],
        "lengths": lens,
        "engine": ENG,
        "engine_bytes": os.path.getsize(ENG),
    }
    os.makedirs(out_dir, exist_ok=True)
    json.dump(info, open(f"{out_dir}/preflight.json", "w"))
    print(json.dumps(info), flush=True)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preflight", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--out", required=True)
    ap.add_argument("--deadline-file", default="")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    if args.preflight:
        preflight(args.out)
        return
    if not args.run:
        raise SystemExit("pass --preflight or --run")
    open(f"{BASE}/bench.pid", "w").write(str(os.getpid()))
    signal.signal(signal.SIGTERM, lambda *_: open(STOP, "a").close())
    t0 = int(open(args.deadline_file).read().strip())
    # Restore margin: stop new heavy work 3 minutes before the 75 minute watchdog.
    deadline = t0 + int(os.environ["W0_BUDGET_S"])
    mile(f"DEADLINE_MARGIN {deadline} now {int(time.time())}")
    tok = load_tok()
    mile(f"TOKENIZER_RELOAD_OK {time.strftime('%H:%M:%S')}")

    plan = [
        ("one-mtp", ["--gpu", os.environ["P40_IDX"], "--mtp", MTP]),
        ("one-nomtp", ["--gpu", os.environ["P40_IDX"]]),
    ]
    want = os.environ.get("Q4_TAGS", "one-mtp,one-nomtp").split(",")
    plan = [p for p in plan if p[0] in want]
    results = []
    for tag, extra in plan:
        if stopped():
            mile(f"STOP before {tag}")
            break
        res = run_config(tok, tag, extra, args.out, deadline)
        results.append(res)
        err = res.get("error") or ""
        tail = "\n".join(res.get("engine_log_tail") or [])
        blob = err + "\n" + tail
        # One retry, labeled, only when the first attempt never reached a decode median.
        if tag == "one-mtp" and res.get("decode_median_tg") is None and looks_like_oom(blob) and not stopped():
            mile("RETRY one-mtp with --vram-reserve-mib 512 after an allocation failure")
            res2 = run_config(tok, "one-mtp-reserve512", extra + ["--vram-reserve-mib", "512"], args.out, deadline)
            results.append(res2)
        if tag == "one-nomtp" and res.get("decode_median_tg") is None and looks_like_mtp_required(blob) and not stopped():
            mile("RETRY one-nomtp as --mtp plus --spec 0 because omitting --mtp did not start")
            res2 = run_config(
                tok, "one-nomtp-spec0",
                ["--gpu", os.environ["P40_IDX"], "--mtp", MTP, "--spec", "0"],
                args.out, deadline,
            )
            results.append(res2)
    summary = {
        "tags": [r["tag"] for r in results],
        "decode_median": {r["tag"]: r.get("decode_median_tg") for r in results},
        "coherent": {r["tag"]: r.get("decode_coherent") for r in results},
        "errors": {r["tag"]: r.get("error") for r in results if r.get("error")},
        "temp_max_mC": max((r.get("temp_max_mC") or 0) for r in results) if results else None,
    }
    json.dump(summary, open(f"{args.out}/summary.json", "w"), indent=2)
    mile("SUMMARY " + json.dumps(summary))

if __name__ == "__main__":
    main()
