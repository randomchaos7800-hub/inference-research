#!/usr/bin/env python3
# e3_run.py TAG MODEL(iq4|iq3) EXE ROUND   (on the bench; GPUs held via bench-gpu)  -> ~/engines/overnight/e3/resp-TAG.jsonl
import sys, os, json, time, subprocess, urllib.request, pathlib, shlex, glob, hashlib
H = pathlib.Path("/home/dino"); W = H/"engines/overnight/e3"; W.mkdir(parents=True, exist_ok=True)
tag, model, exe, rnd = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
HW = sorted(h for h in glob.glob('/sys/class/hwmon/hwmon*') if open(h+'/name').read().strip() == 'nvdriver')
def temps():
    t = []
    for h in HW:
        try: t.append(int(open(h+'/temp1_input').read().split()[0])//1000)
        except Exception: t.append(-1)
    return t
c = json.loads((H/"engines/cfg-serve-qwen4.json").read_text())
c["exe"] = exe; c["gpu"] = [0]; c["log"] = str(W/f"engine-{tag}.log")
a = c["args"]
c["args"][a.index("--max-context")+1] = "32768"
if model == "iq3":
    D = "/home/dino/engines/strata-data/gsq-iq3xxs"
    for k, v in (("--pack", D+"/pack-trunk40"), ("--native", D+"/trunk40.gguf"), ("--native-dense-gguf", D+"/trunk40.gguf"),
                 ("--ple-gguf", "/home/dino/llama/models/qwen4-gsq-rco/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00002-of-00002.gguf"),
                 ("--expert-profile", D+"/expert-profile-40x256.bin"), ("--mtp", D+"/mtp-rt")):
        a[a.index(k)+1] = v
    c["tokenizer"] = D+"/pack-trunk40/tokenizer"
c["env"]["STRATA_PLE_AUTO_RAM"] = "0"
cp = W/f"cfg-{tag}.json"; cp.write_text(json.dumps(c, indent=1))
launch = ["sudo","python3",str(H/"nvdriver/tools/rmapi_namespace_launcher.py"),"--gpu-node","1=/dev/nvidia-rs-rmapi-gpu1","--bdf","1=0000:02:00.0","--user","1000:1000","--"]
pidf = W/f"{tag}.pid"
server = [str(H/"engines/strata-venv/bin/python"),"-m","serve.server","--engine","strata","--host","127.0.0.1","--port","8099","--no-api-key","--offline","--config",str(cp)]
shell = "echo $$ > "+shlex.quote(str(pidf))+"; cd "+os.environ.get("E3_TERM", str(H/"engines/strata/terminal"))+"; exec "+shlex.join(server)
env = dict(os.environ); env.update(PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1")
out = open(W/f"server-{tag}.log", "w")
d0 = subprocess.run("sudo dmesg | wc -l", shell=True, capture_output=True, text=True).stdout.strip()
proc = subprocess.Popen(launch+["env","PYTHONNOUSERSITE=1","PYTHONDONTWRITEBYTECODE=1","bash","-c",shell], env=env, stdout=out, stderr=subprocess.STDOUT)
def chat(prompt, n, timeout=600):
    body = json.dumps({"messages":[{"role":"user","content":prompt}],"max_tokens":n,"temperature":0,"seed":1,"stream":False,"reasoning_effort":"none","chat_template_kwargs":{"enable_thinking":False}}).encode()
    j = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8099/v1/chat/completions", body, {"Content-Type":"application/json"}), timeout=timeout))
    return j
tasks = json.load(open(H/"engines/overnight/e3/tasks.json"))
res = {"tag": tag, "model": model, "exe": exe, "round": rnd}
fo = open(W/f"resp-{tag}.jsonl", "w")
try:
    end = time.monotonic()+600
    while time.monotonic() < end:
        if proc.poll() is not None: raise RuntimeError(f"server exited {proc.returncode}")
        try:
            h = json.load(urllib.request.urlopen("http://127.0.0.1:8099/health", timeout=2))
            if h.get("status") == "ok" and h.get("loaded") is True: break
        except Exception: pass
        time.sleep(1)
    else: raise RuntimeError("startup timeout")
    chat("Say hello.", 4)
    for t in tasks:
        if max(temps()) > 85: raise RuntimeError(f"TEMP {temps()} > 85")
        t0 = time.time()
        try:
            j = chat(t["prompt"], t["max_tokens"]); txt = j["choices"][0]["message"].get("content") or ""; tm = j.get("timings", {}); err = None
        except Exception as e:
            txt = ""; tm = {}; err = repr(e)
        fo.write(json.dumps(dict(tag=tag, model=model, round=rnd, id=t["id"], text=txt, err=err, prompt_n=tm.get("prompt_n"), gen_n=tm.get("predicted_n"), tg=tm.get("predicted_per_second"), pp=tm.get("prompt_per_second"), wall=round(time.time()-t0, 2)))+"\n"); fo.flush()
        print(tag, t["id"], tm.get("predicted_n"), round(tm.get("predicted_per_second") or 0, 1), err, flush=True)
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
    res["dmesg_xid"] = subprocess.run(f"sudo dmesg | tail -n +{int(d0)+1} | grep -E 'Xid|NVRM' | head", shell=True, capture_output=True, text=True).stdout
    (W/f"result-{tag}.json").write_text(json.dumps(res, indent=1))
    print("DONE", tag, res.get("status"), "xid:", bool(res["dmesg_xid"].strip()), flush=True)
