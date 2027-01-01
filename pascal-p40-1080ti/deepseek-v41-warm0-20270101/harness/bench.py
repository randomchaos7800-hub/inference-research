#!/usr/bin/env python3
"""Serve-mode driver for strata-dsv41 on cha0tikbench (GTX 1080 Ti, nvdriver). One engine load, a list of steps.
Engine protocol: GEN <max_new> [key=value ...] <ids>  ->  T <id> / STAT ... / DONE <produced> <prompt> <prompt ms> <decode ms> <finish> <acc> <off> <reused> 0 0
"""
import argparse, json, os, queue, statistics, subprocess, sys, threading, time
sys.path.insert(0, "/home/dino/engines/strata-0239-dsv41/pkg-control/tools")
B = "/home/dino/engines/strata-0239-dsv41"
MEM = "/home/dino/engines/strata-0238/harness/meminfo-wrap.sh"
L1 = ["sudo", "-n", "/usr/bin/python3", "/home/dino/nvdriver/tools/rmapi_namespace_launcher.py",
      "--gpu-node", "0=/dev/nvidia-rs-rmapi-gpu0", "--bdf", "0=0000:01:00.0"]
L2 = L1 + ["--gpu-node", "1=/dev/nvidia-rs-rmapi-gpu1", "--bdf", "1=0000:02:00.0"]
TAIL = ["--user", "1000:1000", "--"]

def pids(binp):
    out = []
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                if os.readlink(f"/proc/{d}/exe") == binp: out.append(int(d))
            except OSError: pass
    return out

class Mon:
    def __init__(self, binp, path):
        self.binp, self.f, self.stop = binp, open(path, "w"), False
        self.peak = {"t0": 0, "t1": 0, "rss_kb": 0, "anon_kb": 0, "file_kb": 0, "shmem_kb": 0, "min_avail_kb": 1 << 60, "swap_kb": 0}
        self.t = threading.Thread(target=self.run, daemon=True); self.t.start()
    def run(self):
        while not self.stop:
            r = {"ts": round(time.time(), 1)}
            for k, h in (("t0", 2), ("t1", 3)):
                try: r[k] = int(open(f"/sys/class/hwmon/hwmon{h}/temp1_input").read()) // 1000
                except OSError: r[k] = 0
            agg = {"VmRSS": 0, "RssAnon": 0, "RssFile": 0, "RssShmem": 0, "VmSwap": 0}
            for p in pids(self.binp):
                try:
                    for line in open(f"/proc/{p}/status"):
                        k = line.split(":")[0]
                        if k in agg: agg[k] += int(line.split()[1])
                except OSError: pass
            r.update(rss_kb=agg["VmRSS"], anon_kb=agg["RssAnon"], file_kb=agg["RssFile"], shmem_kb=agg["RssShmem"], swap_kb=agg["VmSwap"])
            for line in open("/proc/meminfo"):
                if line.startswith("MemAvailable:"): r["avail_kb"] = int(line.split()[1])
                if line.startswith("Cached:"): r["cached_kb"] = int(line.split()[1])
            for k in ("t0", "t1", "rss_kb", "anon_kb", "file_kb", "shmem_kb", "swap_kb"): self.peak[k] = max(self.peak[k], r[k])
            self.peak["min_avail_kb"] = min(self.peak["min_avail_kb"], r.get("avail_kb", 1 << 60))
            self.f.write(json.dumps(r) + "\n"); self.f.flush(); time.sleep(2)

class Eng:
    def __init__(self, a, eargs, logpath):
        self.binp = a.bin
        self.log = open(logpath, "w")
        sh = f"export CUDA_DEVICE_ORDER=PCI_BUS_ID LD_LIBRARY_PATH={a.libdir} {a.env}; exec \"$0\" \"$@\""
        self.cmd = (L2 if a.gpus == 2 else L1) + TAIL + ["/bin/bash", "-c", sh, a.bin] + eargs + ["--serve"]
        self.p = subprocess.Popen(self.cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.log, text=True, bufsize=1, start_new_session=True)
        self.info = []
        self.q = queue.Queue()
        def pump():
            for line in self.p.stdout: self.q.put(line)
            self.q.put("")
        threading.Thread(target=pump, daemon=True).start()
    def wait_ready(self, tmo):
        t0 = time.time()
        while True:
            try: line = self.q.get(timeout=5)
            except queue.Empty:
                if time.time() - t0 > tmo: raise TimeoutError("READY timeout")
                continue
            if not line: raise RuntimeError(f"engine closed stdout before READY, code {self.p.poll()}")
            if line.startswith("INFO"): self.info.append(line.strip())
            if line.startswith("READY"): return time.time() - t0, line.strip()
            if line.startswith(("ERR", "FAIL")): raise RuntimeError(line.strip())
            if time.time() - t0 > tmo: raise TimeoutError("READY timeout")
    def gen(self, ids, n, tmo, keys=""):
        t0 = time.time()
        self.p.stdin.write(f"GEN {n} temperature=0 top_k=1 seed=1 {keys} {','.join(map(str, ids))}\n".replace("  ", " ")); self.p.stdin.flush()
        toks, stat, ttft = [], None, None
        while True:
            try: line = self.q.get(timeout=5)
            except queue.Empty:
                if time.time() - t0 > tmo: raise TimeoutError(f"gen timeout {tmo}s")
                if ttft is None and len(ids) <= 512 and time.time() - t0 > 300: raise TimeoutError("HANG: no first token 300 s after a short prompt")
                continue
            if not line: raise RuntimeError(f"engine died mid-request, code {self.p.poll()}")
            if line.startswith("T "):
                if ttft is None: ttft = time.time() - t0
                toks.append(int(line.split()[1]))
            elif line.startswith("STAT"): stat = line.strip()
            elif line.startswith(("ERR", "FAIL")): raise RuntimeError(line.strip())
            elif line.startswith("DONE"):
                f = line.split()
                d = {"generated": int(f[1]), "n_prompt": int(f[2]), "prompt_ms": float(f[3]), "decode_ms": float(f[4]), "finish": f[5],
                     "drafts_accepted": int(f[6]), "drafts_offered": int(f[7]), "reused": int(f[8]), "wall_s": round(time.time() - t0, 2),
                     "ttft_s": round(ttft or 0, 2), "stat": stat}
                read = d["n_prompt"] - d["reused"]
                d["prompt_tok_s"] = round(1000.0 * read / d["prompt_ms"], 2) if d["prompt_ms"] > 0 and read > 0 else None
                d["decode_tok_s"] = round(1000.0 * d["generated"] / d["decode_ms"], 3) if d["decode_ms"] > 0 else None
                return toks, d
    def close(self):
        try:
            if self.p.poll() is None: self.p.stdin.write("QUIT\n"); self.p.stdin.flush()
        except Exception: pass
        try: self.p.wait(timeout=60)
        except Exception:
            for p in pids(self.binp): subprocess.run(["sudo", "-n", "kill", "-TERM", str(p)])
            time.sleep(3)
            for p in pids(self.binp): subprocess.run(["sudo", "-n", "kill", "-KILL", str(p)])
        self.log.close()

def meminfo(gpus):
    try:
        r = subprocess.run((L2 if gpus == 2 else L1) + TAIL + [MEM], text=True, capture_output=True, timeout=60)
        return (r.stdout or "").strip().splitlines() + ([f"rc={r.returncode} {r.stderr[-200:]}"] if r.returncode else [])
    except Exception as e: return [f"meminfo failed: {e}"]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", required=True); ap.add_argument("--libdir", required=True); ap.add_argument("--env", default="")
    ap.add_argument("--gpus", type=int, default=1); ap.add_argument("--out", required=True); ap.add_argument("--prompts", default=f"{B}/prompts")
    ap.add_argument("--model", required=True)
    ap.add_argument("--steps", default="warm,decode,p1216,long4k,long16k"); ap.add_argument("--n", type=int, default=256)
    ap.add_argument("--ready-timeout", type=int, default=1800); ap.add_argument("--gen-timeout", type=int, default=1500)
    ap.add_argument("--deadline", type=float, default=0, help="unix time after which no new step starts")
    ap.add_argument("eargs", nargs=argparse.REMAINDER)
    a = ap.parse_args(); eargs = [x for x in a.eargs if x != "--"]
    os.makedirs(a.out, exist_ok=True)
    from strata_tokenizer import Tokenizer
    tok = Tokenizer.from_gguf(a.model)
    ids = lambda name: [int(x) for x in open(f"{a.prompts}/{name}.ids").read().split(",")]
    needle = json.load(open(f"{a.prompts}/meta.json"))["needle"]
    rec = {"bin": a.bin, "gpus": a.gpus, "engine_args": eargs, "env": a.env, "steps": a.steps, "runs": [], "error": None, "started": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    mon = Mon(a.bin, f"{a.out}/mon.jsonl")
    eng = Eng(a, eargs, f"{a.out}/engine.log"); rec["cmd"] = eng.cmd
    def flush(): 
        rec["peak"] = mon.peak; json.dump(rec, open(f"{a.out}/result.json", "w"), indent=1)
    def one(label, name, n, keys=""):
        if a.deadline and time.time() > a.deadline:
            rec.setdefault("skipped", []).append(f"{label}:{name}"); print(f"SKIP {label} {name}: past the deadline", flush=True); return {"text": ""}
        tmo = a.gen_timeout if not a.deadline else max(20, min(a.gen_timeout, a.deadline + 90 - time.time()))
        toks, d = eng.gen(ids(name), n, tmo, keys)
        text = tok.decode(toks); d.update(label=label, prompt=name, keys=keys, text=text, ids=toks, peak_rss_gib=round(mon.peak["rss_kb"] / 2**20, 2), t0=mon.peak["t0"])
        rec["runs"].append(d); flush()
        print(f"{time.strftime('%H:%M:%S')} {label} {name} {keys} prompt={d['n_prompt']} reused={d['reused']} prompt_tok_s={d['prompt_tok_s']} gen={d['generated']} decode_tok_s={d['decode_tok_s']} finish={d['finish']} drafts={d['drafts_accepted']}/{d['drafts_offered']} | {text[:70]!r}", flush=True)
        return d
    try:
        load_s, ready = eng.wait_ready(a.ready_timeout)
        rec.update(load_s=round(load_s, 1), ready=ready, info=eng.info); print(f"READY in {load_s:.0f}s: {ready}", flush=True)
        flush()
        for step in a.steps.split(","):
            if step == "warm": one("warm", "warm", 32)
            elif step == "decode":
                for i in range(5): one("decode", f"d{i}", a.n)
            elif step == "decode0":
                for i in range(5): one("decode-spec0", f"d{i}", a.n, "spec=0")
            elif step == "decode1":
                for i in range(5): one("decode-spec1", f"d{i}", a.n, "spec=1")
            elif step == "p1216": one("p1216", "p1216", 200)
            elif step == "p1216x3":
                for i in range(3): one("p1216", "warm", 8); one("p1216", "p1216", 200)
            elif step == "long4k1":
                d = one("long4k", "long4k-a", 48); d["needle_ok"] = needle in d["text"]
            elif step in ("long4k", "long16k"):
                for u in ("a", "b"):
                    d = one(step, f"{step}-{u}", 48); d["needle_ok"] = needle in d["text"]
            flush()
        pass
        for lab in ("decode", "decode-spec0", "decode-spec1"):
            v = [r["decode_tok_s"] for r in rec["runs"] if r["label"] == lab and r["decode_tok_s"]]
            if v: rec[f"median_{lab}"] = round(statistics.median(v), 3); print(f"MEDIAN {lab} {rec[f'median_{lab}']} of {v}", flush=True)
    except Exception as e:
        rec["error"] = f"{type(e).__name__}: {e}"; print("ERROR", rec["error"], flush=True)
    finally:
        eng.close(); mon.stop = True; rec["engine_rc"] = eng.p.returncode; rec["ended"] = time.strftime("%Y-%m-%dT%H:%M:%S%z"); flush()
    print("PEAK", json.dumps(mon.peak), "rc", rec["engine_rc"], flush=True)
    return 1 if rec["error"] else 0
if __name__ == "__main__": sys.exit(main())
