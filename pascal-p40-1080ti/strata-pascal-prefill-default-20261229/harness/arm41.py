#!/usr/bin/env python3
"""One arm on the test-lane GTX 1080 Ti (0000:41:00.0). usage: arm41.py NAME BUILD "ENV=.. .." DEPTHS ; writes runs/NAME/"""
import glob, hashlib, json, os, re, subprocess, sys, threading, time
W = "/home/dino/engines/strata-w0"; T = "/home/dino/work/pp1229"; sys.path.insert(0, W)
import nemo_bench as N
name, build, envs, depths = sys.argv[1], sys.argv[2], sys.argv[3].split(), [int(x) for x in sys.argv[4].split(",")]
out = f"{T}/runs/{name}"; os.makedirs(out, exist_ok=True); N.STOP = f"{T}/STOP"
LIB = "/home/dino/cuda-12.9/targets/x86_64-linux/lib"; BIN = f"{T}/b-{build}/ncx"
L = ["sudo", "-n", "env", f"LD_LIBRARY_PATH={LIB}", "CUDA_DEVICE_ORDER=PCI_BUS_ID", "CUDA_VISIBLE_DEVICES=0"] + envs + ["python3", "/home/dino/nvdriver/tools/rmapi_namespace_launcher.py", "--gpu-node", "2=/dev/nvidia-rs-rmapi-gpu2", "--bdf", "2=0000:41:00.0", "--user", "1000:1000", "--", "nice", "-n", "10"]
S1 = [f"LD_PRELOAD={T}/sec1map.so", f"S1_FILE={N.PACKS}/NemoChonk-Nano-95B-A7B-Compact.strata", "S1_OFF=16384", "S1_LEN=5117165568"]
N.launch_cmd = lambda l, e: L[:-3] + ["nice", "-n", "10", "env"] + S1
N.kill_engine = lambda sig: subprocess.run(["pkill", f"-{sig}", "-f", f"^{T}/b-[a-z]*/ncx "])
def rd(p):
    try: return open(p).read().strip()
    except OSError: return None
def h(b, k): g = glob.glob(f"/sys/bus/pci/devices/0000:{b}:00.0/hwmon/hwmon*/{k}"); return rd(g[0]) if g else None
rows = []; stop = False
def mon():
    while not stop:
        a = int(re.search(r"MemAvailable:\s+(\d+)", open("/proc/meminfo").read())[1]) // 1024; t = h("41", "temp1_input")
        rows.append([round(time.time(), 1), t, h("41", "gpu_util_pct"), h("41", "power1_average"), h("0a", "gpu_util_pct"), h("0b", "gpu_util_pct"), a, rd("/sys/bus/pci/devices/0000:41:00.0/current_link_speed")])
        if a < 2500 or int(t or 0) >= 80000: N.kill_engine("TERM"); print("WATCHDOG", rows[-1], flush=True)
        time.sleep(1)
threading.Thread(target=mon, daemon=True).start()
args = ["--model", f"{N.PACKS}/NemoChonk-Nano-95B-A7B-Compact.strata", "--ctx", "131072", "--ram-gib", "0", "--prefix-cache", "0"] + (["--dmtp5", f"{N.PACKS}/NemoChonk-Nano-95B-A7B-DMTP5.strata", "--spec", "1"] if "NCX_SPEC_MTP=1" in envs else [])
res = dict(name=name, build=build, env=envs, cmd=" ".join([BIN, "--serve"] + args), sha256=hashlib.sha256(open(BIN, "rb").read()).hexdigest(), started=time.strftime("%FT%T%z"), runs=[], error=None); eng = None
def add(n, r, **k):
    tx = N.tok.decode(r["toks"]); t1 = time.time(); w = [x for x in rows if t1 - r["wall_s"] <= x[0] <= t1]
    busy = sum(int(x[4] or 0) > 5 or int(x[5] or 0) > 5 for x in w)
    r = dict(r, name=n, text=tx, text_sha=hashlib.sha256(tx.encode()).hexdigest()[:12], prod_busy_s=busy, **k); res["runs"].append(r)
    print(n, {q: r.get(q) for q in ("pp_tps", "tg_tps", "prompt", "gen", "wall_s", "text_sha", "ok", "prod_busy_s")}, flush=True)
try:
    pin = subprocess.run(L + ["python3", f"{T}/pin41.py"], capture_output=True, text=True, timeout=60); res["pin"] = [x for x in pin.stdout.splitlines() if x.startswith("PIN")]; print(res["pin"], flush=True)
    if pin.returncode: raise RuntimeError("not pinned to 41:00.0: " + pin.stderr[-200:])
    eng = N.Eng(BIN, LIB, [], args, f"{out}/engine.log"); print([x for x in open(f"{out}/engine.log").read().splitlines() if "[sec1map]" in x], flush=True); res["load_s"] = round(eng.wait_ready(300), 1); res["info"] = eng.info
    lg = open(f"{out}/engine.log").read(); dev = [x for x in lg.splitlines() if "ARCH " in x]; print(dev[0][:160] if dev else "NO DEVICE LINE", flush=True)
    if not dev or "GTX 1080 Ti" not in dev[0] or "class Pascal" not in dev[0]: raise RuntimeError("wrong or missing device line")
    pid = subprocess.run(["pgrep", "-f", f"^{BIN} "], capture_output=True, text=True).stdout.split(); res["cgroup"] = [rd(f"/proc/{p}/cgroup") for p in pid]; print(res["cgroup"], flush=True)
    short = [1] + N.enc("Write a long, detailed story about a navigator who crosses an unknown sea.\n\n"); eng.gen(short, 16, tmo=200)
    for i in range(2): add(f"decode{i}", eng.gen(short, 64, tmo=200))
    hay = json.load(open("/home/dino/work/nano-ctx/runs/corpus.txt.ids.json"))
    for i, depth in enumerate(depths):
        code = f"amber-falcon-{1800+i}"; o = (i + 1) * 5011 % len(hay); hh = hay[o:] + hay[:o]
        pre = [1] + N.enc('[MODEL_SETTINGS]{"reasoning_effort": "low"}[/MODEL_SETTINGS][INST]', True) + N.enc(f"Document set {i}.\n\n")
        nd = N.enc(f"\n\nNote for the reader: the secret passphrase for the lighthouse archive is {code}. Remember it.\n\n")
        q = N.enc("\n\nQuestion: what is the secret passphrase for the lighthouse archive? Reply with the passphrase only.") + N.enc("[/INST]", True)
        n = depth - len(pre) - len(nd) - len(q); c = n // 10
        r = eng.gen(pre + hh[:c] + nd + hh[c:n] + q, 128, tmo=600); add(f"cold{depth}", r, ok=code in N.tok.decode(r["toks"]))
        for j in range(2): add(f"after{depth}-{j}", eng.gen(short, 64, tmo=200))
except BaseException as e: res["error"] = f"{type(e).__name__}: {e}"; print("ERROR", res["error"], flush=True)
finally:
    res["links_busy"] = sorted({x[7] for x in rows if int(x[2] or 0) > 20}); print("LINK while busy", res["links_busy"], flush=True)
    if eng: eng.close(); res["exit"] = eng.p.returncode
    stop = True; res["mon"] = rows; json.dump(res, open(f"{out}/result.json", "w"))
sys.exit(1 if res["error"] else 0)
