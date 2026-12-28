#!/usr/bin/env python3
"""One arm of one PR test (Strata, 2026-12-26). usage: arm.py '<json>' ; writes runs/<name>/result.json"""
import glob, json, os, random, subprocess, sys, threading, time
T = "/home/dino/engines/strata-t26"; W = "/home/dino/engines/strata-w0"
sys.path.insert(0, W)
a = json.loads(sys.argv[1]); out = f"{T}/runs/{a['name']}"; os.makedirs(out, exist_ok=True)
LIB = "/home/dino/cuda-12.9/targets/x86_64-linux/lib"; two = a.get("cards", 1) == 2
STOP = f"{T}/STOP"
def rd(p):
    try: return open(p).read().strip()
    except OSError: return None
class Mon(threading.Thread):
    def __init__(s): super().__init__(daemon=True); s.rows = []; s.stop = False
    def run(s):
        while not s.stop:
            r = {"t": round(time.time(), 1)}
            for i, b in enumerate(("41", "0a")):
                d = f"/sys/bus/pci/devices/0000:{b}:00.0/"; m = (glob.glob(d + "hwmon/hwmon*") or [d])[0] + "/"
                r[f"g{i}"] = [rd(d + "current_link_speed"), rd(d + "current_link_width")] + [rd(m + k) for k in ("temp1_input", "gpc_clock_mhz", "mem_clock_mhz", "gpu_util_pct", "power1_average")]
            s.rows.append(r); time.sleep(2)
def launcher(env):
    L = ["sudo", "-n", "env"] + [f"{k}={v}" for k, v in env.items()] + ["python3", "/home/dino/nvdriver/tools/rmapi_namespace_launcher.py", "--gpu-node", "2=/dev/nvidia-rs-rmapi-gpu2", "--bdf", "2=0000:41:00.0"]
    if two: L += ["--gpu-node", "0=/dev/nvidia-rs-rmapi-gpu0", "--bdf", "0=0000:0a:00.0"]
    return L + ["--user", "1000:1000", "--"]
env = {"LD_LIBRARY_PATH": LIB, "CUDA_DEVICE_ORDER": "PCI_BUS_ID", **a.get("env", {})}
res = dict(a, started=time.strftime("%FT%T%z"), load1=os.getloadavg()[0], runs=[], error=None)
mon = Mon(); mon.start(); eng = None
def add(name, r, text=None):
    r = dict(r, name=name, text=text); res["runs"].append(r)
    print(name, {k: r.get(k) for k in ("pp_tps", "tg_tps", "prompt", "gen", "reused", "ok", "acc", "off")}, flush=True)
try:
    if a["kind"] == "nemo":
        import nemo_bench as N
        N.STOP = STOP; N.launch_cmd = lambda libdir, e: launcher(env)
        N.kill_engine = lambda sig: subprocess.run(["pkill", f"-{sig}", "-f", f"^{T}/nemo/{a['build']}/ncx "])
        pack = a.get("pack", f"{N.PACKS}/NemoChonk-Nano-95B-A7B-Compact.strata")
        args = ["--model", pack, "--ctx", str(a.get("ctx", 131072))] + (a.get("extra", "--ram-gib 30.48") + " --prefix-cache 0").split()
        res["cmd"] = " ".join([f"{T}/nemo/{a['build']}/ncx", "--serve"] + args)
        eng = N.Eng(f"{T}/nemo/{a['build']}/ncx", LIB, [], args, f"{out}/engine.log")
        res["load_s"] = round(eng.wait_ready(300), 1); res["info"] = eng.info
        short = [1] + N.enc("Write a long, detailed story about a navigator who crosses an unknown sea.\n\n")
        eng.gen(short, 32, tmo=120)
        for i in range(a.get("decode", 5)):
            r = eng.gen(short, 128, tmo=120); add(f"decode{i}", r, N.tok.decode(r["toks"]))
        for i, q in enumerate(a.get("chat", [])):   # real chat turns; a bare prompt made the IQ2_XXS pack repeat itself
            ids = [1] + N.enc('[MODEL_SETTINGS]{"reasoning_effort": "low"}[/MODEL_SETTINGS][INST]', True) + N.enc(q) + N.enc("[/INST]", True)
            r = eng.gen(ids, a.get("n", 200), tmo=120); add(f"chat{i}", r, N.tok.decode(r["toks"]))
        hay = json.load(open("/home/dino/work/nano-ctx/runs/corpus.txt.ids.json"))
        for i, depth in enumerate(a.get("cold", [4802, 6114, 16384, 6114, 4802])):
            code = f"amber-falcon-{1800 + i}"; o = (i + 1) * 5011 % len(hay); h = hay[o:] + hay[:o]
            pre = [1] + N.enc('[MODEL_SETTINGS]{"reasoning_effort": "low"}[/MODEL_SETTINGS][INST]', True) + N.enc(f"Document set {i}.\n\n")
            nd = N.enc(f"\n\nNote for the reader: the secret passphrase for the lighthouse archive is {code}. Remember it.\n\n")
            q = N.enc("\n\nQuestion: what is the secret passphrase for the lighthouse archive? Reply with the passphrase only.") + N.enc("[/INST]", True)
            n = depth - len(pre) - len(nd) - len(q); c = n // 10
            r = eng.gen(pre + h[:c] + nd + h[c:n] + q, 256, tmo=400); tx = N.tok.decode(r["toks"])
            add(f"cold{depth}-{i}", dict(r, ok=code in tx), tx)
            for j in range(a.get("after", 0)):   # does decode recover once the hot experts come back?
                r = eng.gen(short, 128, tmo=120); add(f"after{depth}-{i}-{j}", r, N.tok.decode(r["toks"]))
    elif a["kind"] == "glim":
        b = f"{T}/glim/{a['build']}/strata-glimmer"; os.environ["GLIMMER_BIN"] = b; os.environ["GLIMMER_WRAP"] = b
        import glimmer_bench as G
        G.STOP = STOP; tok = G.load_tok()
        model = a.get("model", G.MODEL); args = ["--model", model] + (["--draft", G.DRAFT, "--draft-k", "15"] if a.get("draft", 1) else []) + ["--ctx", "32768", "--gpus", "2" if two else "1", "--kv", "fp16"] + a.get("extra", "--prefill-chunk 256").split() + ["--serve"]
        res["cmd"] = " ".join([b] + args)
        eng = G.Eng.__new__(G.Eng); eng.log = open(f"{out}/engine.log", "w"); eng.info = None
        eng.p = subprocess.Popen(launcher(env) + [b] + args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=eng.log, text=True, bufsize=1, start_new_session=True)
        killer = threading.Timer(a.get("limit", 420), lambda: subprocess.run(["pkill", "-TERM", "-f", f"^{b} "])); killer.daemon = True; killer.start()
        res["load_s"] = round(eng.wait_ready(240)[0], 1); res["info"] = eng.info
        ids = lambda n: [int(x) for x in open(f"/home/dino/engines/strata-glimmer-pr/exp/{n}.ids").read().replace(",", " ").split()]
        jobs = [("warm", ids("d3"), 24)] + [(n, ids(n), a.get("n", 160)) for n in a.get("prompts", ["c1", "c2", "c3", "copy", "d0", "d1"])] + [(f"cold{d}", G.build_long(tok, d, f"{d}"), 64) for d in a.get("cold", [])]
        for n, p, k in jobs:
            t, d = eng.gen(p, k, 300); tx = tok.decode(t)
            add(n, dict(toks=t, gen=d["generated"], prompt=d["n_prompt"], pp_tps=round(G.rate(d["n_prompt"], d["prompt_ms"]) or 0, 2), tg_tps=round(G.rate(d["generated"], d["decode_ms"]) or 0, 3), acc=d["drafts_accepted"], off=d["drafts_offered"], reused=d["cached_tokens"], ok=(G.NEEDLE in tx) if n.startswith("cold") else None, raw=d["raw"]), tx)
        killer.cancel()
    elif a["kind"] == "cpu":   # the PR's own kernel test and timing, no GPU
        c = [f"{T}/nemo/{a['build']}/ncx_cpu_expert_test", a["pack"], "--threads", a.get("threads", "1,4,7")] + a.get("extra", "").split()
        res["cmd"] = " ".join(c); t0 = time.time()
        p = subprocess.run(c, env={**os.environ, **env}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=a.get("limit", 240))
        open(f"{out}/engine.log", "w").write(p.stdout); print(p.stdout[-6000:]); res["exit"] = p.returncode; res["wall_s"] = round(time.time() - t0, 1)
        if p.returncode: res["error"] = f"exit {p.returncode}"
    elif a["kind"] == "gjobs":   # strata-glimmer --jobs: every prompt in one process, all defaults, --profile on every arm
        b = f"{T}/glim/{a['build']}/strata-glimmer"; X = "/home/dino/engines/strata-glimmer-pr/exp"; import re
        with open(f"{out}/jobs.jsonl", "w") as f:
            for n in a["prompts"]: f.write(json.dumps({"id": n, "prompt_ids": [int(x) for x in open(f"{X}/{n}.ids").read().replace(",", " ").split()], "gen": a.get("n", 256)}) + "\n")
        c = [b, "--model", "/home/dino/models/muse-glimmer15/gsq/Muse-Glimmer-1.5-30B-GSQ-RCO-IQ2_XS.gguf", "--ctx", "32768", "--jobs", f"{out}/jobs.jsonl", "--jobs-out", f"{out}/gen", "--profile"] + a.get("extra", "").split()
        res["cmd"] = " ".join(c); killer = threading.Timer(a.get("limit", 600), lambda: subprocess.run(["pkill", "-TERM", "-f", f"^{b} "])); killer.daemon = True; killer.start()
        with open(f"{out}/engine.log", "w") as e: p = subprocess.run(launcher(env) + c, stdout=subprocess.PIPE, stderr=e, text=True)
        killer.cancel(); res["exit"] = p.returncode; print(p.stdout[-3000:]); cur = []; blocks = []
        for l in open(f"{out}/engine.log"):
            m = re.match(r"\[WPROF\] W=(\d+) rounds=(\d+) accepted=(\d+) committed=(\d+) ms_round=([\d.]+) ms_tok=([\d.]+)", l)
            if m: cur.append([int(m[i]) for i in range(1, 5)] + [float(m[5]), float(m[6])])
            elif l.startswith("[PROFILE] rounds="): blocks.append(cur); cur = []
        for i, n in enumerate(a["prompts"]):
            q = f"{out}/gen/{n}.gen.json"
            if os.path.exists(q): d = json.load(open(q)); res["runs"].append(dict(name=n, tg_tps=d["decode_tok_s"], pp_tps=d["pp_tok_s"], gen_ids=d["gen_ids"], rounds=d["rounds"], acc=d["drafts_accepted"], off=d["drafts_offered"], widths=blocks[i] if len(blocks) == len(a["prompts"]) else None))
        if p.returncode or len(res["runs"]) != len(a["prompts"]): res["error"] = f"exit {p.returncode}, {len(res['runs'])} of {len(a['prompts'])} prompts"
    elif a["kind"] == "soak":
        import q4_bench as Q
        Q.STOP = STOP; Q.MILE = f"{out}/milestones.log"; Q.kill_engine = lambda sig: subprocess.run(["pkill", f"-{sig}", "-f", f"^{Q.ENG} --serve"])
        tok = Q.load_tok(); args = Q.COMMON + ["--gpu", "0", "--mtp", Q.MTP]; res["cmd"] = " ".join([Q.ENG, "--serve"] + args)
        eng = Q.Eng(args, f"{out}/engine.log"); res["load_s"] = round(eng.wait_ready(300), 1); res["info"] = eng.info
        P = ["Explain how a harbor pilot brings a large ship into port.", "Write a Python function that merges two sorted lists, then explain it.", "Describe how tides work and why they differ between places.", "Compare a strait and a canal with two examples of each.", "Write a short story about a lighthouse keeper in winter."]
        t0 = time.time(); k = 0
        while time.time() - t0 < a["minutes"] * 60 and not os.path.exists(STOP):
            long = k % 12 == 11
            ids = Q.build_long(tok, 4096, f"soak{k}") if long else Q.chat(tok, P[k % 5], f"soak{k}", "off")
            ids = ids[0] if isinstance(ids, tuple) else ids
            t, d = eng.gen(ids, 64 if long else 256, 300); tx = tok.decode(t); good, why = (Q.NEEDLE in tx, "needle") if long else Q.judge(tx)
            res["runs"].append(dict(d, name="long4k" if long else "chat", k=k, at=round(time.time() - t0, 1), ok=good, why=why, avail_mib=int(open("/proc/meminfo").read().split("MemAvailable:")[1].split()[0]) // 1024, text=tx if (not good or k < 5) else tx[:120])); k += 1
            if k % 20 == 0: print(k, round(time.time() - t0), d["tg_tps"], d["pp_tps"], good, flush=True)
except BaseException as e:
    res["error"] = f"{type(e).__name__}: {e}"; print("ERROR", res["error"], flush=True)
finally:
    if eng is not None:
        try: eng.close(); res["exit"] = eng.p.returncode
        except Exception as e: res["close_error"] = str(e)
    mon.stop = True; res["mon"] = mon.rows; res["links"] = sorted({f"card{i} {r[f'g{i}'][0]} x{r[f'g{i}'][1]}" for r in mon.rows for i in (0, 1)})
    res["finished"] = time.strftime("%FT%T%z"); json.dump(res, open(f"{out}/result.json", "w")); print("LINK", res["links"], flush=True)
sys.exit(1 if res["error"] else 0)
