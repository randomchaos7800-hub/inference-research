#!/usr/bin/env python3
# run.py TAG EXE MODE REPS SERVER_ROOT [KEY=VAL ...]
# MODE is sample or det. Run on cha0tikbench after bench-gpu take.
# Does not modify production, the pack, or EP2_b3.json. Writes a private copy of the config.
import sys, os, json, time, subprocess, urllib.request, urllib.error, pathlib, shlex, hashlib, glob, socket

H = pathlib.Path("/home/dino")
W = H / "engines/strata-ep2-update-20261221/run"
W.mkdir(parents=True, exist_ok=True)
tag, exe, mode, reps_s, server_root = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]
reps = int(reps_s)
if mode not in ("sample", "det"):
    raise SystemExit(f"MODE must be sample or det, got {mode}")
extra = dict(a.split("=", 1) for a in sys.argv[6:])

s = socket.socket()
if s.connect_ex(("127.0.0.1", 8099)) == 0:
    raise SystemExit("port 8099 is already open")
s.close()

HW = sorted(h for h in glob.glob("/sys/class/hwmon/hwmon*") if open(h + "/name").read().strip() == "nvdriver")

def temps():
    t = []
    for h in HW:
        try:
            t.append(int(open(h + "/temp1_input").read().split()[0]) // 1000)
        except Exception:
            t.append(-1)
    return t

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

c = json.loads((H / "engines/strata-2card/ep2/mtp14/cfg/EP2_b3.json").read_text())
c["exe"] = exe
c["log"] = str(W / f"engine-{tag}.log")
c["cwd"] = server_root
for k in ["STRATA_VERIFY_NODES", "STRATA_SPLIT_TIMING", "STRATA_COMMIT_TIMING", "STRATA_DRAFT_TIMING", "STRATA_EP2"]:
    c["env"].pop(k, None)
c["env"]["STRATA_DECODE_TIMING"] = "1"
xa = extra.pop("XARGS", "")
if xa:
    c["args"] += xa.split("+")
c["env"].update(extra)
cp = W / f"cfg-{tag}.json"
cp.write_text(json.dumps(c, indent=2))

launch_py = W / f"launch-{tag}.py"
launch_py.write_text(
    "import runpy, sys\n"
    f"sys.path.insert(0, {server_root!r})\n"
    "from serve.server_parts import engines\n"
    "_orig = engines.layer_split_of\n"
    "def layer_split_of(cfg):\n"
    "    if str((cfg.get('env') or {}).get('STRATA_EP2')) == '1':\n"
    "        return False\n"
    "    return _orig(cfg)\n"
    "engines.layer_split_of = layer_split_of\n"
    "runpy.run_module('serve.server', run_name='__main__')\n"
)

launch = ["sudo", "python3", str(H / "nvdriver/tools/rmapi_namespace_launcher.py"),
          "--gpu-node", "0=/dev/nvidia-rs-rmapi-gpu0", "--gpu-node", "1=/dev/nvidia-rs-rmapi-gpu1",
          "--bdf", "0=0000:01:00.0", "--bdf", "1=0000:02:00.0", "--user", "1000:1000", "--"]
server = [str(H / "engines/strata-venv/bin/python"), str(launch_py),
          "--engine", "strata", "--host", "127.0.0.1", "--port", "8099", "--no-api-key", "--offline",
          "--config", str(cp)]
pidf = W / f"{tag}.pid"
shell = "echo $$ > " + shlex.quote(str(pidf)) + "; exec " + shlex.join(server)
env = dict(os.environ)
env.update(PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1")
out = open(W / f"server-{tag}.log", "w")
d0 = subprocess.run("sudo dmesg | wc -l", shell=True, capture_output=True, text=True).stdout.strip() or "0"
proc = subprocess.Popen(launch + ["env", "PYTHONNOUSERSITE=1", "PYTHONDONTWRITEBYTECODE=1", "bash", "-c", shell],
                        cwd=server_root, env=env, stdout=out, stderr=subprocess.STDOUT)

SAMPLE_BODY = {
    "temperature": 1.0,
    "top_p": 0.95,
    "top_k": 20,
    "presence_penalty": 1.5,
    "repetition_penalty": 1.0,
    "penalty_last_n": 128,
    "seed": 1,
    "stream": False,
    "reasoning_effort": "none",
    "chat_template_kwargs": {"enable_thinking": False},
}
SAMPLE_PROMPT = "In plain English, explain how a bicycle gear works. Three short paragraphs."

DET_PROMPTS = {
    "prose": "Write a detailed essay of about 300 words on how the printing press changed European society.",
    "code": "Write a Python module implementing an LRU cache class with get, put and delete methods, full docstrings, type hints, and a small set of unit tests using unittest.",
    "count": "Write a numbered list of the first 60 prime numbers, one per line, each followed by a short remark about it (for example whether it is a twin prime).",
}

def post(body, timeout):
    data = json.dumps(body).encode()
    req = urllib.request.Request("http://127.0.0.1:8099/v1/chat/completions", data, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", "replace")[:2000]
        raise RuntimeError(f"HTTP {e.code}: {err_body}")
    j = json.loads(raw)
    j["content"] = j["choices"][0]["message"].get("content") or ""
    return j

def one(kind, prompt, n, sampling, timeout=180):
    if max(temps() or [0]) > 85:
        raise RuntimeError(f"TEMP {temps()} > 85")
    body = {"messages": [{"role": "user", "content": prompt}], "max_tokens": n}
    body.update(sampling)
    t = time.time()
    j = post(body, timeout)
    wall = time.time() - t
    tm = j.get("timings") or {}
    txt = j["content"]
    row = dict(kind=kind, sha=hashlib.sha256(txt.encode()).hexdigest(), n=tm.get("predicted_n"),
               tg=None if tm.get("predicted_per_second") is None else round(float(tm["predicted_per_second"]), 2),
               draft_n=tm.get("draft_n"), acc=tm.get("draft_n_accepted"), cache_n=tm.get("cache_n"),
               prompt_n=tm.get("prompt_n"), wall=round(wall, 2), temps=temps(), text=txt)
    print(tag, kind, row["sha"][:12], row["n"], row["tg"], "temps", row["temps"], flush=True)
    return row

res = {"tag": tag, "mode": mode, "exe": exe, "exe_sha256": sha256_file(exe), "server_root": server_root,
       "reps": reps, "xargs": xa, "env_extra": extra, "mtp_in_cfg": "--mtp" in c["args"], "runs": [],
       "hwmon": HW}
try:
    t_up = time.monotonic()
    end = t_up + 420
    while time.monotonic() < end:
        if proc.poll() is not None:
            raise RuntimeError(f"server exited {proc.returncode}")
        try:
            h = json.load(urllib.request.urlopen("http://127.0.0.1:8099/health", timeout=2))
            if h.get("status") == "ok" and h.get("loaded") is True:
                break
        except Exception:
            pass
        time.sleep(1)
    else:
        raise RuntimeError("startup timeout")
    res["startup_s"] = round(time.monotonic() - t_up, 1)
    if mode == "sample":
        one("warmup", "Say hello.", 8, SAMPLE_BODY)
        for r in range(reps):
            row = one("sample", SAMPLE_PROMPT, 128, SAMPLE_BODY)
            row["rep"] = r
            res["runs"].append(row)
    else:
        one("warmup", "Say hello.", 4, {"temperature": 0, "seed": 1, "stream": False,
                                        "reasoning_effort": "none",
                                        "chat_template_kwargs": {"enable_thinking": False}})
        for r in range(reps):
            for k, p in DET_PROMPTS.items():
                row = one(k, p, 384, {"temperature": 0, "seed": 1, "stream": False,
                                      "reasoning_effort": "none",
                                      "chat_template_kwargs": {"enable_thinking": False}})
                row["rep"] = r
                res["runs"].append(row)
    res["status"] = "ok"
except BaseException as e:
    res["status"] = "FAIL"
    res["error"] = repr(e)
    print("FAIL", repr(e), flush=True)
finally:
    try:
        pid = int(pidf.read_text())
        subprocess.run(["sudo", "kill", "-TERM", str(pid)])
    except Exception as e:
        res["stop_err"] = repr(e)
        pid = None
    t = time.monotonic() + 60
    while proc.poll() is None and time.monotonic() < t:
        time.sleep(0.5)
    if proc.poll() is None and pid:
        subprocess.run(["sudo", "kill", "-KILL", str(pid)])
        time.sleep(2)
    res["server_exited"] = proc.poll()
    try:
        dm = subprocess.run(f"sudo dmesg | tail -n +{int(d0)+1} | grep -E 'Xid|NVRM' | head",
                            shell=True, capture_output=True, text=True).stdout
    except Exception as e:
        dm = repr(e)
    res["dmesg_xid"] = dm
    try:
        lines = []
        for line in open(c["log"], errors="replace"):
            if ("strata ep2:" in line) or ("deterministic mode" in line) or ("transport=" in line) or ("gather logits" in line):
                lines.append(line.rstrip())
                if len(lines) >= 40:
                    break
        res["engine_marks"] = lines
    except Exception as e:
        res["engine_marks_err"] = repr(e)
    shas = {}
    tgs = []
    for r_ in res["runs"]:
        shas.setdefault(r_["kind"], []).append(r_["sha"])
        if r_["tg"] is not None:
            tgs.append(r_["tg"])
    res["summary"] = {k: {"unique": len(set(v)), "n": len(v), "shas": v} for k, v in shas.items()}
    if tgs:
        srt = sorted(tgs)
        res["tg_median"] = srt[len(srt)//2]
        res["tg_min"] = srt[0]
        res["tg_max"] = srt[-1]
        res["tg_n"] = len(srt)
    (W / f"result-{tag}.json").write_text(json.dumps(res, indent=1))
    print("SUMMARY", tag, res["status"], res.get("summary"), "median", res.get("tg_median"), "xid", bool(str(dm).strip()), flush=True)
    if res.get("status") != "ok":
        sys.exit(1)
