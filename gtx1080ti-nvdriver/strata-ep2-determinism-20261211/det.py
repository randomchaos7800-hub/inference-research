#!/usr/bin/env python3
# det.py TAG EXE MTP(0|1) REPS [ENV=VAL ...]   run ON THE BENCH, GPUs already claimed via bench-gpu.
# Starts a 2-card server (EP2 iff STRATA_EP2=1 in env, else layer split), runs 3 prompts x REPS greedy (temp 0, seed 1), records sha + text.
import sys, os, json, time, subprocess, urllib.request, pathlib, shlex, hashlib, glob
H = pathlib.Path("/home/dino"); W = H/"engines/overnight/e1"; W.mkdir(parents=True, exist_ok=True)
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
PROMPTS = {
 "prose": "Write a detailed essay of about 300 words on how the printing press changed European society.",
 "code": "Write a Python module implementing an LRU cache class with get, put and delete methods, full docstrings, type hints, and a small set of unit tests using unittest.",
 "count": "Write a numbered list of the first 60 prime numbers, one per line, each followed by a short remark about it (for example whether it is a twin prime).",
}
res = {"tag": tag, "env": extra, "mtp": mtp, "runs": []}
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
    chat("Say hello.", 4)
    for r in range(reps):
        for k, p in PROMPTS.items():
            if max(temps()) > 85: raise RuntimeError(f"TEMP {temps()} > 85")
            t = time.time(); j = chat(p, 384); wall = time.time()-t; tm = j.get("timings", {})
            txt = j["content"]
            res["runs"].append(dict(rep=r, kind=k, sha=hashlib.sha256(txt.encode()).hexdigest()[:12], n=tm.get("predicted_n"), tg=round(tm.get("predicted_per_second") or 0, 2), draft_n=tm.get("draft_n"), acc=tm.get("draft_n_accepted"), cache_n=tm.get("cache_n"), prompt_n=tm.get("prompt_n"), wall=round(wall, 2), temps=temps(), text=txt))
            print(tag, r, k, res["runs"][-1]["sha"], res["runs"][-1]["n"], res["runs"][-1]["tg"], flush=True)
    res["status"] = "ok"
except BaseException as e:
    res["status"] = "FAIL"; res["error"] = repr(e); print("FAIL", repr(e), flush=True)
finally:
    try:
        pid = int(pidf.read_text()); subprocess.run(["sudo","kill","-TERM",str(pid)])
    except Exception as e: res["stop_err"] = repr(e)
    t = time.monotonic()+60
    while proc.poll() is None and time.monotonic() < t: time.sleep(0.5)
    if proc.poll() is None: subprocess.run(["sudo","kill","-KILL",str(pid)]); time.sleep(2)
    res["server_exited"] = proc.poll()
    dm = subprocess.run(f"sudo dmesg | tail -n +{int(d0)+1} | grep -E 'Xid|NVRM' | head", shell=True, capture_output=True, text=True).stdout
    res["dmesg_xid"] = dm
    shas = {}
    for r_ in res["runs"]: shas.setdefault(r_["kind"], []).append(r_["sha"])
    res["summary"] = {k: (len(set(v)), len(v)) for k, v in shas.items()}
    (W/f"result-{tag}.json").write_text(json.dumps(res, indent=1))
    print("SUMMARY", tag, res["summary"], "xid:", bool(dm.strip()), flush=True)
