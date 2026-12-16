#!/usr/bin/env python3
# pf.py TAG EXE MTP(0|1) UNUSED [ENV=VAL ...]   run ON THE BENCH, GPUs already claimed via bench-gpu.
# Starts a 2-card server (EP2 iff STRATA_EP2=1 in env, else layer split), runs 3 prompts x REPS greedy (temp 0, seed 1), records sha + text.
import sys, os, json, time, subprocess, urllib.request, pathlib, shlex, hashlib, glob
H = pathlib.Path("/home/dino"); W = H/"engines/overnight/e2"; W.mkdir(parents=True, exist_ok=True)
tag, exe, mtp, reps = sys.argv[1], sys.argv[2], sys.argv[3] == "1", int(sys.argv[4])
extra = dict(a.split("=", 1) for a in sys.argv[5:])
HW = sorted(h for h in glob.glob('/sys/class/hwmon/hwmon*') if open(h+'/name').read().strip() == 'nvdriver')
def temps():
    t = []
    for h in HW:
        try: t.append(int(open(h+'/temp1_input').read().split()[0])//1000)
        except Exception: t.append(-1)
    return t
c = json.loads((H/"engines/strata-2card/ep2/mtp14/cfg/EP2_b3.json").read_text())
c["exe"] = exe; c["log"] = str(W/f"engine-{tag}.log"); c["cwd"] = str(H/"engines/strata-2card/baseline-terminal")
for k in ["STRATA_VERIFY_NODES", "STRATA_SPLIT_TIMING", "STRATA_COMMIT_TIMING", "STRATA_DRAFT_TIMING", "STRATA_EP2"]: c["env"].pop(k, None)
c["env"]["STRATA_DECODE_TIMING"] = "1"
if not mtp:
    a = c["args"]; i = a.index("--mtp"); del a[i:i+2]
xa = extra.pop("XARGS", "")
if xa: c["args"] += xa.split("+")
c["env"].update(extra)
cp = W/f"cfg-{tag}.json"; cp.write_text(json.dumps(c, indent=2))
launch = ["sudo","python3",str(H/"nvdriver/tools/rmapi_namespace_launcher.py"),"--gpu-node","0=/dev/nvidia-rs-rmapi-gpu0","--gpu-node","1=/dev/nvidia-rs-rmapi-gpu1","--bdf","0=0000:01:00.0","--bdf","1=0000:02:00.0","--user","1000:1000","--"]
server = [str(H/"engines/strata-venv/bin/python"), str(H/"engines/strata-2card/ep2/serve_ep2.py"), "--engine","strata","--host","127.0.0.1","--port","8099","--no-api-key","--offline","--config",str(cp)]
pidf = W/f"{tag}.pid"
shell = "echo $$ > "+shlex.quote(str(pidf))+"; exec "+shlex.join(server)
env = dict(os.environ); env.update(PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1")
out = open(W/f"server-{tag}.log", "w")
d0 = subprocess.run("sudo dmesg | wc -l", shell=True, capture_output=True, text=True).stdout.strip()
proc = subprocess.Popen(launch+["env","PYTHONNOUSERSITE=1","PYTHONDONTWRITEBYTECODE=1","bash","-c",shell], cwd=c["cwd"], env=env, stdout=out, stderr=subprocess.STDOUT)
def chat(prompt, n, timeout=300):
    body = json.dumps({"messages":[{"role":"user","content":prompt}],"max_tokens":n,"temperature":0,"seed":1,"stream":False,"reasoning_effort":"none","chat_template_kwargs":{"enable_thinking":False}}).encode()
    j = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8099/v1/chat/completions", body, {"Content-Type":"application/json"}), timeout=timeout))
    j["content"] = j["choices"][0]["message"].get("content") or ""; return j

import threading, uuid, statistics as st
def pw():
    o = []
    for h in HW:
        try: o.append(int(open(h+'/power1_average').read().split()[0])/1e6)
        except Exception: o.append(-1)
    return o
def clk():
    o = []
    for h in HW:
        try: o.append(int(open(h+'/gpc_clock_mhz').read().split()[0]))
        except Exception: o.append(-1)
    return o
samples = []; stop = False
def samp():
    while not stop:
        samples.append((time.time(), pw(), clk(), temps())); time.sleep(0.2)
def filler(n): return " ".join(f"Section {i}: The quick brown fox number {i} jumps over lazy dog {i*7} while the committee reviews budget item {i*13} and notes weather in city {i%17}." for i in range(1,n+1))
SUM = "\n\nSummarize the text above in one sentence."
def fresh(n): return str(uuid.uuid4())[:8] + " " + filler(n) + SUM
res = {"tag": tag, "env": extra, "runs": []}
try:
    end = time.monotonic()+420
    while time.monotonic() < end:
        if proc.poll() is not None: raise RuntimeError(f"server exited {proc.returncode}")
        try:
            h = json.load(urllib.request.urlopen("http://127.0.0.1:8099/health", timeout=2))
            if h.get("status") == "ok" and h.get("loaded") is True: break
        except Exception: pass
        time.sleep(1)
    else: raise RuntimeError("startup timeout")
    threading.Thread(target=samp, daemon=True).start()
    idle = pw(); res["idle_power"] = idle
    chat(fresh(111), 8, timeout=900)   # warm-up, discarded
    for kind, n in (("p4k",111),("p16k",410),("p4k",111),("p16k",410)):
        if max(temps()) > 85: raise RuntimeError(f"TEMP {temps()} > 85")
        t0 = time.time(); j = chat(fresh(n), 8, timeout=1800); t1 = time.time(); tm = j.get("timings", {})
        sm = [x for x in samples if t0 <= x[0] <= t1]
        def agg(i, f): 
            v = [x[i][f] for x in sm]; return (round(st.mean(v),1), max(v)) if v else None
        r = dict(kind=kind, prompt_n=tm.get("prompt_n"), cache_n=tm.get("cache_n"), pp=round(tm.get("prompt_per_second") or 0, 1), wall=round(t1-t0, 2), nsamp=len(sm),
                 power_mean_max_gpu0=agg(1,0), power_mean_max_gpu1=agg(1,1), clk_gpu0=agg(2,0), clk_gpu1=agg(2,1), tempmax=[max(x[3][i] for x in sm) for i in range(len(HW))] if sm else None)
        res["runs"].append(r); print(tag, r, flush=True)
    res["status"] = "ok"
except BaseException as e:
    res["status"] = "FAIL"; res["error"] = repr(e); print("FAIL", repr(e), flush=True)
finally:
    stop = True
    try:
        pid = int(pidf.read_text()); subprocess.run(["sudo","kill","-TERM",str(pid)])
    except Exception as e: res["stop_err"] = repr(e)
    t = time.monotonic()+60
    while proc.poll() is None and time.monotonic() < t: time.sleep(0.5)
    if proc.poll() is None: subprocess.run(["sudo","kill","-KILL",str(pid)]); time.sleep(2)
    res["server_exited"] = proc.poll()
    dm = subprocess.run(f"sudo dmesg | tail -n +{int(d0)+1} | grep -E 'Xid|NVRM' | head", shell=True, capture_output=True, text=True).stdout
    res["dmesg_xid"] = dm
    (W/f"result-{tag}.json").write_text(json.dumps(res, indent=1))
    print("DONE", tag, "xid:", bool(dm.strip()), flush=True)
