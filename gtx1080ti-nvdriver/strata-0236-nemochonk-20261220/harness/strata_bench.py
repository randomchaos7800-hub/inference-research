#!/usr/bin/env python3
"""Drive official strata-nemochonk 0.1.87 (Strata 0.2.36, CUDA 12) over its --serve line protocol.
Same stages as the 0.2.35 receipt, plus a 16K fill and a short probe (load + one 32-token gen + nvidia-smi).
One engine launch per configuration. Needs the GPUs: only run inside bench-gpu take.
"""
import argparse, json, os, random, subprocess, sys, threading, time, signal

SRC = "/home/dino/engines/strata-0236/src"
ENG = "/home/dino/engines/strata-0236/engine"
PACKS = "/home/dino/models/nemochonk-strata-0236"
sys.path[:0] = [f"{SRC}/terminal", f"{SRC}/terminal/tools"]
import nemochonk_tokenizer as T

LAUNCH = ["sudo", "-n", "env", f"LD_LIBRARY_PATH={ENG}", "python3", "/home/dino/nvdriver/tools/rmapi_namespace_launcher.py",
          "--gpu-node", "0=/dev/nvidia-rs-rmapi-gpu0", "--bdf", "0=0000:01:00.0",
          "--gpu-node", "1=/dev/nvidia-rs-rmapi-gpu1", "--bdf", "1=0000:02:00.0", "--user", "1000:1000", "--"]
tok = T.load_hf(f"{PACKS}/tokenizer/tokenizer.json")
enc = lambda s, sp=False: tok.encode(s, parse_special=sp)

def chat_v15(u, effort="low"):
    return [1] + enc(f'[MODEL_SETTINGS]{{"reasoning_effort": "{effort}"}}[/MODEL_SETTINGS][INST]', True) + enc(u) + enc("[/INST]", True)

WORDS = ("the of and to in is that it was for on are as with his they at be this from have or by one had not but "
         "what all were when we there can an your which their said if do will each about how up out them then she "
         "many some so these would other into has more her two like him see time could no make than first been its").split()
rng = random.Random(42)
f1 = " ".join(rng.choice(WORDS) for _ in range(300)); f2 = " ".join(rng.choice(WORDS) for _ in range(2100))
dsa_user = ("Below is a long document.\n\n" + f1 + "\n\nNote for the reader: the secret passphrase for the lighthouse archive is coral-beacon-7184. Remember it.\n\n" + f2 +
            "\n\nQuestion: what is the secret passphrase for the lighthouse archive? Reply with the passphrase only.")

def parity_prompts():
    return [("raw_france", [1] + enc("The capital of France is"), 32),
            ("chat_australia", chat_v15("What is the capital of Australia? Answer in one word."), 48),
            ("chat_time_math", chat_v15("How many minutes are between 14:35 and 17:10?"), 64),
            ("chat_code_bal", chat_v15("Write a Python function is_balanced(s: str) -> bool for ()[]{}. Output code only."), 64),
            ("dsa_2500_needle", chat_v15(dsa_user), 64)]

class Eng:
    def __init__(s, args, logpath):
        s.log = open(logpath, "w")
        s.p = subprocess.Popen(LAUNCH + [f"{ENG}/strata-nemochonk", "--serve"] + args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=s.log, text=True, bufsize=1)
        s.info = None
    def wait_ready(s, timeout=3600):
        t0 = time.time()
        while True:
            l = s.p.stdout.readline()
            if not l:
                rc = s.p.poll()
                raise RuntimeError(f"engine exited before READY (code {rc})")
            if l.startswith("INFO"): s.info = l.strip()
            if l.startswith("READY"): return time.time() - t0
            if time.time() - t0 > timeout: raise TimeoutError("READY timeout")
    def gen(s, ids, n, extra="", tmo=7200):
        t0 = time.time()
        s.p.stdin.write(f"GEN {n} {extra} {','.join(map(str, ids))}\n".replace("  ", " ")); s.p.stdin.flush()
        toks, pp, resume, ttft, done = [], [], 0, None, None
        while True:
            if time.time() - t0 > tmo: raise TimeoutError("gen timeout")
            l = s.p.stdout.readline()
            if not l: raise RuntimeError("engine died mid-request")
            if l.startswith("T "):
                if ttft is None: ttft = time.time() - t0
                toks.append(int(l[2:]))
            elif l.startswith("PP "): pp.append(l.split()[1:])
            elif l.startswith("RESUME"): resume = int(l.split()[1])
            elif l.startswith("ERR"): raise RuntimeError(l)
            elif l.startswith("DONE"):
                f = l.split()
                done = dict(gen=int(f[1]), prompt=int(f[2]), pp_ms=float(f[3]), tg_ms=float(f[4]), finish=f[5], reused=int(f[8]),
                            hits=int(f[9]), lookups=int(f[10]),
                            pred_drafted=int(f[11]) if len(f) > 11 else None, pred_accepted=int(f[12]) if len(f) > 12 else None)
                break
        wall = time.time() - t0
        if ttft is None: ttft = wall
        d = done
        return dict(toks=toks, resume=resume, ttft_s=round(ttft, 3), wall_s=round(wall, 2), **d,
                    pp_tps=round((d["prompt"] - d["reused"]) / (d["pp_ms"] / 1000), 2) if d["pp_ms"] > 0 and d["prompt"] - d["reused"] > 0 else None,
                    tg_tps=round(d["gen"] / (d["tg_ms"] / 1000), 3) if d["tg_ms"] > 0 else None,
                    hit_rate=round(d["hits"] / d["lookups"], 4) if d["lookups"] else None)
    def close(s):
        try:
            s.p.stdin.write("QUIT\n"); s.p.stdin.flush()
        except Exception:
            pass
        try:
            s.p.wait(timeout=60)
        except Exception:
            kill_engine("TERM")
            try: s.p.wait(timeout=30)
            except Exception: kill_engine("KILL")

def kill_engine(sig):
    for l in subprocess.run(["ps", "-eo", "pid,comm"], capture_output=True, text=True).stdout.split(chr(10))[1:]:
        f = l.split()
        if len(f) == 2 and f[1].startswith("strata-nemochon"):
            subprocess.run(["sudo", "-n", "kill", f"-{sig}", f[0]])

paused = set()
def pause_scan():
    out = subprocess.run(["ps", "-eo", "pid,comm"], capture_output=True, text=True).stdout.split("\n")[1:]
    for l in out:
        f = l.split()
        if len(f) == 2 and (f[1].startswith("llama-perplex") or f[1].startswith("llama-imatrix")) and int(f[0]) not in paused:
            os.kill(int(f[0]), signal.SIGSTOP); paused.add(int(f[0])); print("STOPPED", f, flush=True)
def resume_all():
    for pid in list(paused):
        try: os.kill(pid, signal.SIGCONT); print("CONT", pid, flush=True)
        except ProcessLookupError: pass
        paused.discard(pid)

def hw(i, f):
    try: return int(open(f"/sys/class/hwmon/hwmon{i}/{f}").read())
    except Exception: return None

class Sampler(threading.Thread):
    def __init__(s):
        super().__init__(daemon=True); s.rows = []; s.stop = False; s.hot = 0
    def run(s):
        while not s.stop:
            if args_g.pause: pause_scan()
            row = dict(t=round(time.time(), 1), **{f"g{i}_{k}": hw(h, f) for i, h in enumerate((2, 3)) for k, f in (("temp_mC", "temp1_input"), ("gpc_mhz", "gpc_clock_mhz"), ("mem_mhz", "mem_clock_mhz"), ("util", "gpu_util_pct"), ("power_uW", "power1_average"))})
            # The on-box watchdog SIGSTOPs the engine above 85 C. Count it here so the receipt shows it.
            temps = [row.get("g0_temp_mC") or 0, row.get("g1_temp_mC") or 0]
            if max(temps) > 85000:
                s.hot += 1
                print("HOT", temps, flush=True)
            s.rows.append(row)
            time.sleep(2)

def smi():
    r = subprocess.run(LAUNCH + ["nvidia-smi", "--query-gpu=index,name,driver_version,memory.used,memory.total,temperature.gpu", "--format=csv,noheader"], capture_output=True, text=True)
    return chr(10).join(l for l in (r.stdout + r.stderr).splitlines() if "MiB" in l or "NVIDIA-SMI" in l)

def needle_fill(eng, corpus, depth, ctx):
    hay = json.load(open(corpus + ".ids.json"))
    code = "amber-falcon-1863"
    prefix = [1] + enc('[MODEL_SETTINGS]{"reasoning_effort": "low"}[/MODEL_SETTINGS][INST]', True)
    intro = enc("Below is a long collection of documents.\n\n")
    needle = enc(f"\n\nNote for the reader: the secret passphrase for the lighthouse archive is {code}. Remember it.\n\n")
    q = enc("\n\nQuestion: what is the secret passphrase for the lighthouse archive, mentioned somewhere in the documents above? Reply with the passphrase only.") + enc("[/INST]", True)
    n_hay = depth - len(prefix) - len(intro) - len(needle) - len(q) - 512
    cut = n_hay // 10
    prompt = prefix + intro + hay[:cut] + needle + hay[cut:n_hay] + q
    if ctx < len(prompt) + 512:
        raise RuntimeError(f"ctx {ctx} < prompt {len(prompt)}+512")
    r = eng.gen(prompt, 512)
    toks = r["toks"]; end = enc("[/THINK]", True)[0]
    ans = tok.decode(toks[toks.index(end) + 1:]) if end in toks else None
    return dict(prompt_tokens=len(prompt), needle_pos=len(prefix) + len(intro) + cut, passed=bool(ans and code in ans), answer=ans,
                **{k: v for k, v in r.items() if k != "toks"})

def main():
    global args_g
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True); ap.add_argument("--pack", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--ctx", type=int, default=131072); ap.add_argument("--extra", default=""); ap.add_argument("--ref", default="")
    ap.add_argument("--corpus", default="/home/dino/work/nano-ctx/runs/corpus.txt"); ap.add_argument("--nauta-text", default="")
    ap.add_argument("--stages", default="nauta,depth,parity,fill16k,fill32k"); ap.add_argument("--pause", action="store_true"); ap.add_argument("--nsamp", type=int, default=5)
    args_g = a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    res = dict(tag=a.tag, pack=a.pack, ctx=a.ctx, extra=a.extra, started=time.strftime("%F %T"), stages=a.stages)
    smp = Sampler()
    eng = None
    try:
        if os.path.exists("/home/dino/engines/strata-0236/STOP"):
            raise RuntimeError("STOP file set, not starting")
        eng = Eng(["--model", f"{PACKS}/{a.pack}", "--ctx", str(a.ctx)] + (a.extra.split() if a.extra.strip() else []), f"{a.out}/{a.tag}.engine.log")
        res["load_s"] = round(eng.wait_ready(), 1); res["info"] = eng.info
        print("READY", res["load_s"], eng.info, flush=True)
        res["smi_after_load"] = smi()
        print("SMI", res["smi_after_load"].replace("\n", " | "), flush=True)
        smp.start()
        if a.pause: pause_scan()
        short = [1] + enc("Write a long, detailed story about a navigator who crosses an unknown sea.\n\n")
        if "probe" in a.stages:
            r = eng.gen(short, 32)
            res["probe"] = {k: v for k, v in r.items() if k != "toks"}
            print("probe", r["tg_tps"], r["ttft_s"], flush=True)
        if "nauta" in a.stages:
            eng.gen(short, 32)
            runs = [eng.gen(short, 128) for _ in range(a.nsamp)]
            res["nauta_empty"] = [{k: v for k, v in r.items() if k != "toks"} for r in runs]
            print("empty decode", [r["tg_tps"] for r in runs], "ttft", [r["ttft_s"] for r in runs], flush=True)
        if "depth" in a.stages:
            nt = enc(open(a.nauta_text).read())
            assert len(nt) == 2440, len(nt)
            p3k = [1] + nt
            cold = eng.gen(p3k, 1)
            deep = [eng.gen(p3k, 64) for _ in range(max(3, a.nsamp - 2))]
            res["depth3000"] = dict(prefill=({k: v for k, v in cold.items() if k != "toks"}), cached_decode=[{k: v for k, v in r.items() if k != "toks"} for r in deep])
            print("depth prefill", cold["pp_tps"], "cached decode", [r["tg_tps"] for r in deep], flush=True)
        if "parity" in a.stages:
            ref = json.load(open(a.ref)) if a.ref else None
            out = []
            for name, ids, n in parity_prompts():
                r = eng.gen(ids, n)
                llama = (ref or {}).get(name, {}).get("tokens") if isinstance(ref, dict) else None
                out.append(dict(name=name, prompt_len=len(ids), n=n, **{k: v for k, v in r.items()}))
                print("parity", name, len(ids), r["gen"], r["tg_tps"], flush=True)
            res["parity"] = out
            if ref is not None:
                res["parity_ref_loaded"] = True
        if "fill16k" in a.stages:
            res["fill16k"] = needle_fill(eng, a.corpus, 16384, a.ctx)
            print("fill16k", res["fill16k"]["pp_tps"], res["fill16k"]["tg_tps"], res["fill16k"]["passed"], flush=True)
        if "fill32k" in a.stages:
            res["fill32k"] = needle_fill(eng, a.corpus, 32768, a.ctx)
            print("fill32k", res["fill32k"]["pp_tps"], res["fill32k"]["tg_tps"], res["fill32k"]["passed"], flush=True)
        res["smi_end"] = smi()
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        print("ERROR", res["error"], flush=True)
    finally:
        smp.stop = True
        resume_all()
        if eng is not None:
            eng.close()
            res["exit"] = eng.p.returncode
        res["samples_n"] = len(smp.rows)
        res["hot_samples"] = smp.hot
        temps = [x.get("g0_temp_mC") or 0 for x in smp.rows] + [x.get("g1_temp_mC") or 0 for x in smp.rows]
        res["temp_max_mC"] = max(temps) if temps else None
        res["samples"] = smp.rows
        res["finished"] = time.strftime("%F %T")
        json.dump(res, open(f"{a.out}/{a.tag}.json", "w"))
        print("WROTE", a.tag, "exit", res.get("exit"), "error", res.get("error"), flush=True)

if __name__ == "__main__":
    main()
