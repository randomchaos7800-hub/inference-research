#!/home/dino/engines/strata-venv/bin/python
"""
Apples-to-apples stock (580.178.04) vs nvdriver (v3.6.8) benchmark & loaded-idle power harness
for Tesla P40 (0000:0b:00.0) and GTX 1080 Ti (0000:0a:00.0 / 0000:41:00.0).

Covers all 3 Dino items:
  1. Long-context prefill (4K / 16K / 32K on P40; 4K / 8K / 16K on 1080 Ti) with needle check
  2. Decode with normal sampling (temp=0.7 top_p=0.9 top_k=40 seed=42 & temp=0.8 seed=1337)
     plus temp=0.0 greedy parity baseline
  3. 60 s loaded-idle power (model resident in VRAM, 1 Hz telemetry):
     - Qwen4-35B-A3B IQ4_NL on both P40 and 1080 Ti
     - NemoChonk-Nano-95B Compact on P40 (production 95B, directly testing the 51 W loaded-idle question)

Usage:
  bench_stock_vs_ours.py run --driver ours|stock --card p40|1080ti|1080ti-die1 --out <dir> [--suite all|qwen4|nemo95b]
  bench_stock_vs_ours.py compare <ours_dir> <stock_dir> --out <report.md>
"""
import argparse
import csv
import glob
import hashlib
import json
import os
import random
import signal
import statistics
import subprocess
import sys
import threading
import time

# Card topology on Threadripper bench
CARDS = {
    "p40":         {"bdf": "0000:0b:00.0", "gpu_node": "1=/dev/nvidia-rs-rmapi-gpu1", "bdf_flag": "1=0000:0b:00.0", "default_prefill": [4096, 16384, 32768]},
    "1080ti":      {"bdf": "0000:0a:00.0", "gpu_node": "0=/dev/nvidia-rs-rmapi-gpu0", "bdf_flag": "0=0000:0a:00.0", "default_prefill": [4096, 8192, 16384]},
    "1080ti-die1": {"bdf": "0000:41:00.0", "gpu_node": "2=/dev/nvidia-rs-rmapi-gpu2", "bdf_flag": "2=0000:41:00.0", "default_prefill": [4096, 8192, 16384]},
}

LAUNCHER = "/home/dino/nvdriver/tools/rmapi_namespace_launcher.py"

# Qwen4-35B-A3B IQ4_NL (same binary & pack as strata-w0/q4_bench_stock.py)
Q4_ENG = "/home/dino/engines/strata-w0/q4/engine/strata"
Q4_DATA = "/home/dino/engines/strata-data/iqnl"
Q4_PACK = f"{Q4_DATA}/pack-trunk40"
Q4_NATIVE = f"{Q4_DATA}/trunk40.gguf"
Q4_PLE = "/home/dino/llama/models/qwen4/UD-IQ4_NL/Qwen4-35B-A3B-UD-IQ4_NL-00002-of-00002.gguf"
Q4_PROFILE = f"{Q4_DATA}/expert-profile-40x256.bin"
Q4_MTP = f"{Q4_DATA}/mtp-rt"
Q4_TOK_DIR = f"{Q4_PACK}/tokenizer"

# NemoChonk-Nano-95B Compact (exact production cfg-serve-big.json)
NCX_ENG = "/home/dino/engines/strata-big/engine/strata-nemochonk"
NCX_LIBDIR = "/home/dino/engines/strata-big/engine"
NCX_DIR = "/home/dino/models/nemochonk-strata-0236"
NCX_MODEL = f"{NCX_DIR}/NemoChonk-Nano-95B-A7B-Compact.strata"
NCX_DMTP5 = f"{NCX_DIR}/NemoChonk-Nano-95B-A7B-DMTP5.strata"
NCX_TOK = f"{NCX_DIR}/tokenizer/tokenizer.json"

NEEDLE = "amber-falcon-1863"
MAX_TEMP_C = 80


def die(msg):
    print(f"ERROR: {msg}", file=sys.stderr, flush=True)
    sys.exit(1)


def check_driver_guards(driver, bdf):
    mods = open("/proc/modules").read()
    has_ours = any(l.startswith("nvidia_rs ") for l in mods.splitlines())
    has_stock = any(l.startswith("nvidia ") for l in mods.splitlines())
    has_uvm = any(l.startswith("nvidia_uvm ") for l in mods.splitlines())
    if driver == "ours":
        if not has_ours:
            die("nvidia_rs is not loaded")
        if has_stock:
            die("stock nvidia module is loaded alongside nvidia_rs")
        return None  # launcher isolates to index 0
    else:
        if has_ours:
            die("nvidia_rs is still loaded (refusing to run stock benchmark)")
        if not has_stock or not has_uvm:
            die("stock nvidia + nvidia_uvm must both be loaded")
        out = subprocess.check_output(
            ["/usr/bin/nvidia-smi", "-i", bdf, "--query-gpu=index,name,memory.used", "--format=csv,noheader,nounits"],
            text=True,
        ).strip()
        parts = [p.strip() for p in out.split(",")]
        idx = int(parts[0])
        used = int(parts[2])
        if used > 400:
            die(f"GPU {bdf} ({parts[1]}) already has {used} MiB in use")
        return idx


class TelemetryMonitor:
    """1 Hz power/clock/temp/PCIe logger with 80 C thermal watchdog.
    Uses sysfs hwmon on nvdriver (zero device opens!) and nvidia-smi on stock."""

    def __init__(self, driver, bdf, csv_path, on_overheat):
        self.driver = driver
        self.bdf = bdf
        self.csv_path = csv_path
        self.on_overheat = on_overheat
        self.stop_evt = threading.Event()
        self.phase = "init"
        self.rows = []
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self):
        self.thread.start()

    def set_phase(self, name):
        self.phase = name

    def stop(self):
        self.stop_evt.set()
        self.thread.join(timeout=5)

    def _read_ours(self):
        s = f"/sys/bus/pci/devices/{self.bdf}"
        hm = glob.glob(f"{s}/hwmon/hwmon*")
        h = hm[0] if hm else None
        def rd(p):
            try:
                return open(p).read().strip()
            except OSError:
                return ""
        temp_m = rd(f"{h}/temp1_input") if h else ""
        temp_c = round(int(temp_m) / 1000.0, 1) if temp_m.isdigit() else None
        gpc = rd(f"{h}/gpc_clock_mhz") if h else ""
        mem = rd(f"{h}/mem_clock_mhz") if h else ""
        uw = rd(f"{h}/power1_average") if h else ""
        watts = round(int(uw) / 1e6, 2) if uw.isdigit() else None
        mv = rd(f"{h}/in0_input") if h else ""
        util = rd(f"{h}/gpu_util_pct") if h else ""
        spd = rd(f"{s}/current_link_speed")
        wid = rd(f"{s}/current_link_width")
        return {
            "ts": round(time.time(), 2),
            "phase": self.phase,
            "temp_c": temp_c,
            "gpc_mhz": int(gpc) if gpc.isdigit() else None,
            "mem_mhz": int(mem) if mem.isdigit() else None,
            "power_w": watts,
            "mv": int(mv) if mv.isdigit() else None,
            "util_pct": int(util) if util.isdigit() else None,
            "pstate": "",
            "link": f"{spd} x{wid}",
        }

    def _read_stock(self):
        q = "temperature.gpu,clocks.current.graphics,clocks.current.memory,power.draw,utilization.gpu,pstate,pcie.link.gen.current,pcie.link.width.current"
        try:
            out = subprocess.check_output(
                ["/usr/bin/nvidia-smi", "-i", self.bdf, f"--query-gpu={q}", "--format=csv,noheader,nounits"],
                text=True, timeout=5
            ).strip()
        except Exception:
            return None
        p = [x.strip() for x in out.split(",")]
        if len(p) < 8:
            return None
        def fnum(v):
            try:
                return float(v)
            except ValueError:
                return None
        def inum(v):
            try:
                return int(float(v))
            except ValueError:
                return None
        return {
            "ts": round(time.time(), 2),
            "phase": self.phase,
            "temp_c": fnum(p[0]),
            "gpc_mhz": inum(p[1]),
            "mem_mhz": inum(p[2]),
            "power_w": fnum(p[3]),
            "mv": None,
            "util_pct": inum(p[4]),
            "pstate": p[5],
            "link": f"Gen{p[6]} x{p[7]}",
        }

    def _run(self):
        fields = ["ts", "phase", "temp_c", "gpc_mhz", "mem_mhz", "power_w", "mv", "util_pct", "pstate", "link"]
        stale = 0
        with open(self.csv_path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            while not self.stop_evt.is_set():
                t0 = time.time()
                row = self._read_ours() if self.driver == "ours" else self._read_stock()
                if row and row["temp_c"] is not None:
                    stale = 0
                    self.rows.append(row)
                    w.writerow(row)
                    f.flush()
                    if row["temp_c"] >= MAX_TEMP_C:
                        self.on_overheat(f"OVERHEAT {row['temp_c']} C >= {MAX_TEMP_C} C")
                        return
                else:
                    stale += 1
                    if stale >= 10:
                        self.on_overheat("TELEMETRY_STALE >= 10 s")
                        return
                dt = time.time() - t0
                self.stop_evt.wait(max(0.05, 1.0 - dt))

    def summarize_phase(self, phase_prefix):
        sub = [r for r in self.rows if r["phase"].startswith(phase_prefix)]
        if not sub:
            return {}
        pw = [r["power_w"] for r in sub if r["power_w"] is not None]
        gpc = [r["gpc_mhz"] for r in sub if r["gpc_mhz"] is not None]
        mem = [r["mem_mhz"] for r in sub if r["mem_mhz"] is not None]
        tmp = [r["temp_c"] for r in sub if r["temp_c"] is not None]
        links = sorted(set(r["link"] for r in sub if r["link"]))
        return {
            "samples": len(sub),
            "power_avg_w": round(statistics.mean(pw), 2) if pw else None,
            "power_min_w": round(min(pw), 2) if pw else None,
            "power_max_w": round(max(pw), 2) if pw else None,
            "power_over_250w": sum(1 for x in pw if x > 250.0),
            "gpc_min_mhz": min(gpc) if gpc else None,
            "gpc_max_mhz": max(gpc) if gpc else None,
            "mem_min_mhz": min(mem) if mem else None,
            "mem_max_mhz": max(mem) if mem else None,
            "temp_min_c": min(tmp) if tmp else None,
            "temp_max_c": max(tmp) if tmp else None,
            "links": links,
        }


def load_q4_tok():
    sys.path.insert(0, "/home/dino/engines/strata-0237/control/tools")
    from strata_tokenizer import Tokenizer
    vocab = json.load(open(f"{Q4_TOK_DIR}/vocab.json"))
    n = max(vocab.values()) + 1
    tokens = [None] * n
    for text, idx in vocab.items():
        tokens[idx] = text
    merges = open(f"{Q4_TOK_DIR}/merges.txt", encoding="utf-8").read().splitlines()
    types = json.load(open(f"{Q4_TOK_DIR}/token_type.json"))
    return Tokenizer(tokens, merges, types, pre="qwen4")


def q4_chat(tok, user, uniq):
    text = (
        f"<|im_start|>system\nReasoning effort is set to off. Request {uniq}.<|im_end|>\n"
        f"<|im_start|>user\n{user}<|im_end|>\n"
        "<|im_start|>assistant\n<think></think>"
    )
    return tok.encode(text, parse_special=True)


def q4_long(tok, target_n, uniq):
    pre = tok.encode(
        f"<|im_start|>system\nReasoning effort is set to off. Request {uniq}.<|im_end|>\n"
        "<|im_start|>user\nBelow is a long collection of documents.\n\n",
        parse_special=True,
    )
    note = tok.encode(
        f"\n\nNote for the reader: the secret passphrase for the lighthouse archive is {NEEDLE}. Remember it.\n\n",
        parse_special=True,
    )
    tail = tok.encode(
        "\n\nQuestion: what is the secret passphrase for the lighthouse archive? "
        "Reply with the passphrase only.<|im_end|>\n<|im_start|>assistant\n<think></think>",
        parse_special=True,
    )
    fill = tok.encode("The navigator checked the chart, the wind, and the dark water ahead of the ship. ", parse_special=True)
    need = target_n - len(pre) - len(note) - len(tail)
    reps, rem = divmod(need, len(fill))
    body = fill * reps + fill[:rem]
    cut = len(body) * 4 // 10
    return pre + body[:cut] + note + body[cut:] + tail


class ServeEngine:
    def __init__(self, cmd, log_path):
        self.log = open(log_path, "w")
        self.p = subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.log, text=True, bufsize=1
        )
        self.info = None

    def wait_ready(self, timeout=300):
        t0 = time.time()
        while True:
            if time.time() - t0 > timeout:
                raise TimeoutError("engine READY timeout")
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError(f"engine exited before READY rc={self.p.poll()}")
            if line.startswith("INFO"):
                self.info = line.strip()
            if line.startswith("READY"):
                return round(time.time() - t0, 2)

    def gen(self, ids, max_new, sampler_keys="", timeout=600):
        t0 = time.time()
        ks = (sampler_keys.strip() + " ") if sampler_keys.strip() else ""
        self.p.stdin.write(f"GEN {int(max_new)} {ks}{','.join(str(int(x)) for x in ids)}\n")
        self.p.stdin.flush()
        toks, ttft, done = [], None, None
        while True:
            if time.time() - t0 > timeout:
                raise TimeoutError("GEN timeout")
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError(f"engine died mid-GEN rc={self.p.poll()}")
            if line.startswith("T "):
                if ttft is None:
                    ttft = time.time() - t0
                toks.append(int(line.split()[1]))
            elif line.startswith("ERR"):
                raise RuntimeError(line.strip())
            elif line.startswith("DONE"):
                f = line.split()
                done = {
                    "generated": int(f[1]),
                    "prompt_tokens": int(f[2]),
                    "prompt_ms": float(f[3]),
                    "decode_ms": float(f[4]),
                    "finish": f[5],
                    "drafts_accepted": int(f[6]) if len(f) >= 8 else None,
                    "drafts_offered": int(f[7]) if len(f) >= 8 else None,
                    "reused": int(f[8]) if len(f) >= 9 else 0,
                    "prompt_read": int(f[14]) if len(f) >= 15 else None,
                }
                break
        wall = time.time() - t0
        read = done["prompt_read"] if done["prompt_read"] is not None else (done["prompt_tokens"] - done["reused"])
        done["pp_tps"] = round(read / (done["prompt_ms"] / 1000.0), 2) if done["prompt_ms"] > 0 and read > 0 else None
        done["tg_tps"] = round(done["generated"] / (done["decode_ms"] / 1000.0), 2) if done["decode_ms"] > 0 and done["generated"] > 0 else None
        done["ttft_s"] = round(ttft if ttft is not None else wall, 3)
        done["wall_s"] = round(wall, 2)
        done["tokens"] = toks
        return done

    def close(self):
        try:
            if self.p.poll() is None:
                self.p.terminate()
                try:
                    self.p.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    self.p.kill()
                    self.p.wait(timeout=5)
        finally:
            self.log.close()


def build_launch_prefix(driver, card_cfg, extra_env=None):
    env_list = ["CUDA_DEVICE_ORDER=PCI_BUS_ID"] + (extra_env or [])
    if driver == "ours":
        return [
            "sudo", "-n", "env", *env_list,
            "/usr/bin/python3", LAUNCHER,
            "--gpu-node", card_cfg["gpu_node"],
            "--bdf", card_cfg["bdf_flag"],
            "--user", "1000:1000", "--",
        ]
    else:
        return ["env", "-i", "HOME=/home/dino", "PATH=/usr/bin:/bin", *env_list]


def run_qwen4_suite(args, card_cfg, gpu_idx, mon, results):
    tok = load_q4_tok()
    prefix = build_launch_prefix(args.driver, card_cfg)
    gpu_flag = "0" if args.driver == "ours" else str(gpu_idx)
    cmd = prefix + [
        Q4_ENG, "--serve",
        "--gpu", gpu_flag,
        "--pack", Q4_PACK,
        "--native", Q4_NATIVE,
        "--native-dense-gguf", Q4_NATIVE,
        "--ple-gguf", Q4_PLE,
        "--expert-profile", Q4_PROFILE,
        "--expert-cache", "auto",
        "--kv", "int8",
        "--max-context", "131072",
        "--spec", "2",
        "--prefill", "auto",
        "--mtp", Q4_MTP,
    ]
    mon.set_phase("q4_load")
    eng = ServeEngine(cmd, os.path.join(args.out, "qwen4.engine.log"))
    results["qwen4"] = {"runs": []}
    try:
        load_s = eng.wait_ready(timeout=240)
        results["qwen4"]["load_s"] = load_s
        results["qwen4"]["info"] = eng.info
        print(f"[qwen4] READY in {load_s}s", flush=True)

        # Warmup (short)
        mon.set_phase("q4_warmup")
        eng.gen(q4_chat(tok, "Say ok.", "warm0"), 16, "temperature=0.0")

        # 1. Decode: greedy baseline + normal sampling (seeded + second seed)
        decode_cases = [
            ("greedy_code",  "temperature=0.0",                           256, "Write a Python LRU cache class using OrderedDict with get and put methods, plus a brief usage example."),
            ("greedy_math",  "temperature=0.0",                           256, "Explain step by step why the sum of the first n odd numbers equals n squared, and verify for n=7."),
            ("samp07_tech",  "temperature=0.7 top_p=0.9 top_k=40 seed=42", 256, "Explain how PCIe Gen3 link training works between a root complex and an endpoint GPU."),
            ("samp07_code",  "temperature=0.7 top_p=0.9 top_k=40 seed=42", 256, "Write a concise Rust ring buffer struct with push and pop methods and no unsafe code."),
            ("samp07_reas",  "temperature=0.7 top_p=0.9 top_k=40 seed=42", 256, "Compare GDDR5 and GDDR5X memory architectures in terms of prefetch, signaling, and bandwidth."),
            ("samp08_story", "temperature=0.8 top_p=0.95 top_k=40 seed=1337", 256, "Write a clear technical troubleshooting guide for diagnosing thermal throttling on a passive server GPU."),
        ]
        for tag, skeys, max_new, prompt in decode_cases:
            mon.set_phase(f"q4_dec_{tag}")
            ids = q4_chat(tok, prompt, tag)
            d = eng.gen(ids, max_new, skeys)
            text = tok.decode(d["tokens"])
            rec = {
                "kind": "decode",
                "tag": tag,
                "sampler": skeys,
                "prompt_tokens": len(ids),
                "generated": d["generated"],
                "pp_tps": d["pp_tps"],
                "tg_tps": d["tg_tps"],
                "ttft_s": d["ttft_s"],
                "drafts_accepted": d["drafts_accepted"],
                "drafts_offered": d["drafts_offered"],
                "text_head": text[:200],
                "token_ids_sha": hashlib.sha256(",".join(map(str, d["tokens"])).encode()).hexdigest()[:16],
                "telemetry": mon.summarize_phase(f"q4_dec_{tag}"),
            }
            results["qwen4"]["runs"].append(rec)
            print(f"[qwen4] {tag}: tg={d['tg_tps']} tok/s gen={d['generated']} pp={d['pp_tps']} tok/s W_avg={rec['telemetry'].get('power_avg_w')}", flush=True)

        # 2. Long-context prefill with needle check
        lens = [int(x) for x in args.prefill_lens.split(",")] if args.prefill_lens else card_cfg["default_prefill"]
        for plen in lens:
            tag = f"prefill_{plen}"
            mon.set_phase(f"q4_{tag}")
            ids = q4_long(tok, plen, tag)
            d = eng.gen(ids, 32, "temperature=0.0")
            text = tok.decode(d["tokens"])
            hit = NEEDLE in text
            rec = {
                "kind": "prefill",
                "tag": tag,
                "target_len": plen,
                "prompt_tokens": len(ids),
                "pp_tps": d["pp_tps"],
                "tg_tps": d["tg_tps"],
                "ttft_s": d["ttft_s"],
                "needle_hit": hit,
                "reply": text.strip()[:80],
                "telemetry": mon.summarize_phase(f"q4_{tag}"),
            }
            results["qwen4"]["runs"].append(rec)
            print(f"[qwen4] {tag}: pp={d['pp_tps']} tok/s needle={hit} W_avg={rec['telemetry'].get('power_avg_w')} W_max={rec['telemetry'].get('power_max_w')}", flush=True)

        # 3. 60 s loaded-idle power with Qwen4 resident in VRAM
        print(f"[qwen4] Sleeping {args.idle_sec}s loaded-idle (model resident)...", flush=True)
        mon.set_phase("q4_loaded_idle")
        time.sleep(args.idle_sec)
        results["qwen4"]["loaded_idle_telemetry"] = mon.summarize_phase("q4_loaded_idle")
        print(f"[qwen4] loaded-idle: {results['qwen4']['loaded_idle_telemetry']}", flush=True)
    finally:
        mon.set_phase("teardown")
        eng.close()
        time.sleep(3)


def run_nemo95b_suite(args, card_cfg, gpu_idx, mon, results):
    """P40-only production 95B suite: loaded-idle power (60 s) + normal-sampling decode + 16K prefill."""
    sys.path.insert(0, "/home/dino/engines/strata-0236/src/terminal")
    sys.path.insert(0, "/home/dino/engines/strata-0236/src/terminal/tools")
    import nemochonk_tokenizer as T
    tok = T.load_hf(NCX_TOK)
    enc = lambda s, sp=False: tok.encode(s, parse_special=sp)

    def chat_v15(u, effort="low"):
        return [1] + enc(f'[MODEL_SETTINGS]{{"reasoning_effort": "{effort}"}}[/MODEL_SETTINGS][INST]', True) + enc(u) + enc("[/INST]", True)

    ncx_env = [
        f"LD_LIBRARY_PATH={NCX_LIBDIR}",
        "NCX_TRUNK_DP=1",
        "NCX_EXP_I8=2",
        "NCX_SPEC_MTP=1",
        "STRATA_PEER_NO_P2P=1",
    ]
    if args.driver == "stock":
        ncx_env.append("CUDA_VISIBLE_DEVICES=GPU-REMOVED")
    prefix = build_launch_prefix(args.driver, card_cfg, extra_env=ncx_env)
    gpu_flag = "0"
    cmd = prefix + [
        NCX_ENG, "--serve",
        "--gpu", gpu_flag,
        "--model", NCX_MODEL,
        "--ctx", "131072",
        "--ram-gib", "30.48",
        "--dmtp5", NCX_DMTP5,
        "--spec", "1",
        "--conversation-cache-mib", "1024",
    ]
    mon.set_phase("nemo95b_load")
    eng = ServeEngine(cmd, os.path.join(args.out, "nemo95b.engine.log"))
    results["nemo95b"] = {"runs": []}
    try:
        load_s = eng.wait_ready(timeout=300)
        results["nemo95b"]["load_s"] = load_s
        results["nemo95b"]["info"] = eng.info
        print(f"[nemo95b] READY in {load_s}s", flush=True)

        # Warmup + normal-sampling decode
        mon.set_phase("nemo95b_dec_samp07")
        ids = chat_v15("Explain how GPU memory bandwidth affects large language model token generation speed in 4 concise bullet points.")
        d = eng.gen(ids, 160, "temperature=0.7 top_p=0.9 top_k=40 seed=42")
        text = tok.decode(d["tokens"])
        rec = {
            "kind": "decode",
            "tag": "nemo95b_samp07",
            "sampler": "temperature=0.7 top_p=0.9 top_k=40 seed=42",
            "generated": d["generated"],
            "pp_tps": d["pp_tps"],
            "tg_tps": d["tg_tps"],
            "text_head": text[:200],
            "token_ids_sha": hashlib.sha256(",".join(map(str, d["tokens"])).encode()).hexdigest()[:16],
            "telemetry": mon.summarize_phase("nemo95b_dec_samp07"),
        }
        results["nemo95b"]["runs"].append(rec)
        print(f"[nemo95b] samp07: tg={d['tg_tps']} tok/s W_avg={rec['telemetry'].get('power_avg_w')}", flush=True)

        # 60 s loaded-idle power with 95B resident (directly tests the 51 W production idle question!)
        print(f"[nemo95b] Sleeping {args.idle_sec}s loaded-idle (95B resident)...", flush=True)
        mon.set_phase("nemo95b_loaded_idle")
        time.sleep(args.idle_sec)
        results["nemo95b"]["loaded_idle_telemetry"] = mon.summarize_phase("nemo95b_loaded_idle")
        print(f"[nemo95b] loaded-idle: {results['nemo95b']['loaded_idle_telemetry']}", flush=True)
    finally:
        mon.set_phase("teardown")
        eng.close()
        time.sleep(3)


def cmd_run(args):
    card_cfg = CARDS[args.card]
    bdf = card_cfg["bdf"]
    gpu_idx = check_driver_guards(args.driver, bdf)
    os.makedirs(args.out, exist_ok=True)

    results = {
        "driver": args.driver,
        "card": args.card,
        "bdf": bdf,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "kernel": os.uname().release,
    }
    aborted = {"reason": None}

    def on_overheat(reason):
        aborted["reason"] = reason
        print(f"WATCHDOG HALT: {reason}", file=sys.stderr, flush=True)
        os.kill(os.getpid(), signal.SIGTERM)

    mon = TelemetryMonitor(args.driver, bdf, os.path.join(args.out, "telemetry.csv"), on_overheat)
    mon.start()
    try:
        # 15 s empty-idle baseline before loading any model
        mon.set_phase("empty_idle_before")
        time.sleep(120)
        results["empty_idle_before"] = mon.summarize_phase("empty_idle_before")
        print(f"[empty_idle_before] {results['empty_idle_before']}", flush=True)

        if args.suite in ("all", "qwen4"):
            run_qwen4_suite(args, card_cfg, gpu_idx, mon, results)

        if args.suite in ("all", "nemo95b") and args.card == "p40":
            run_nemo95b_suite(args, card_cfg, gpu_idx, mon, results)

        # 15 s empty-idle after models exit
        mon.set_phase("empty_idle_after")
        time.sleep(120)
        results["empty_idle_after"] = mon.summarize_phase("empty_idle_after")
        print(f"[empty_idle_after] {results['empty_idle_after']}", flush=True)
    finally:
        mon.stop()
        if aborted["reason"]:
            results["aborted"] = aborted["reason"]
        out_json = os.path.join(args.out, "summary.json")
        with open(out_json, "w") as f:
            json.dump(results, f, indent=2)
        print(f"Wrote {out_json}", flush=True)


def cmd_compare(args):
    ours = json.load(open(os.path.join(args.ours_dir, "summary.json")))
    stock = json.load(open(os.path.join(args.stock_dir, "summary.json")))

    lines = [
        f"# Stock 580.178.04 vs nvdriver v3.6.8 Benchmark Comparison ({ours['card']} / `{ours['bdf']}`)",
        "",
        f"- Ours:  `{args.ours_dir}` ({ours['timestamp']}, kernel `{ours['kernel']}`)",
        f"- Stock: `{args.stock_dir}` ({stock['timestamp']}, kernel `{stock['kernel']}`)",
        "",
        "## 1. Idle & Loaded-Idle Power Summary",
        "",
        "| State | Ours Avg W (min..max) | Stock Avg W (min..max) | Delta W | Ours Clocks (gpc/mem) | Stock Clocks (gpc/mem) |",
        "|---|---:|---:|---:|---|---|",
    ]

    def row_idle(label, o, s):
        if not o and not s:
            return
        ow = o.get("power_avg_w") if o else None
        sw = s.get("power_avg_w") if s else None
        dw = f"{ow - sw:+.2f} W" if (ow is not None and sw is not None) else "N/A"
        os_str = f"{ow} ({o.get('power_min_w')}..{o.get('power_max_w')})" if ow is not None else "N/A"
        ss_str = f"{sw} ({s.get('power_min_w')}..{s.get('power_max_w')})" if sw is not None else "N/A"
        oc = f"{o.get('gpc_min_mhz')}-{o.get('gpc_max_mhz')}/{o.get('mem_max_mhz')}" if o else "N/A"
        sc = f"{s.get('gpc_min_mhz')}-{s.get('gpc_max_mhz')}/{s.get('mem_max_mhz')}" if s else "N/A"
        lines.append(f"| {label} | {os_str} | {ss_str} | {dw} | {oc} | {sc} |")

    row_idle("Empty idle (before)", ours.get("empty_idle_before"), stock.get("empty_idle_before"))
    row_idle("Qwen4 loaded-idle (60 s)", ours.get("qwen4", {}).get("loaded_idle_telemetry"), stock.get("qwen4", {}).get("loaded_idle_telemetry"))
    row_idle("NemoChonk 95B loaded-idle (60 s)", ours.get("nemo95b", {}).get("loaded_idle_telemetry"), stock.get("nemo95b", {}).get("loaded_idle_telemetry"))
    row_idle("Empty idle (after)", ours.get("empty_idle_after"), stock.get("empty_idle_after"))
    lines.append("")

    for suite in ("qwen4", "nemo95b"):
        oruns = {r["tag"]: r for r in ours.get(suite, {}).get("runs", [])}
        sruns = {r["tag"]: r for r in stock.get(suite, {}).get("runs", [])}
        if not oruns and not sruns:
            continue
        lines.append(f"## 2. `{suite}` Prefill & Decode (Greedy + Normal Sampling)")
        lines.append("")
        lines.append("| Case | Kind | Ours pp tok/s | Stock pp tok/s | Delta pp | Ours tg tok/s | Stock tg tok/s | Delta tg | Ours W avg/max (>250) | Stock W avg/max (>250) | Parity/Needle |")
        lines.append("|---|---|---:|---:|---:|---:|---:|---:|---|---|---|")
        for tag in oruns.keys() | sruns.keys():
            o = oruns.get(tag, {})
            s = sruns.get(tag, {})
            kind = o.get("kind") or s.get("kind")
            opp, spp = o.get("pp_tps"), s.get("pp_tps")
            otg, stg = o.get("tg_tps"), s.get("tg_tps")
            dpp = f"{(opp-spp)/spp*100:+.1f}%" if (opp and spp) else "N/A"
            dtg = f"{(otg-stg)/stg*100:+.1f}%" if (otg and stg) else "N/A"
            ot, st = o.get("telemetry", {}), s.get("telemetry", {})
            ow = f"{ot.get('power_avg_w')}/{ot.get('power_max_w')} ({ot.get('power_over_250w')})"
            sw = f"{st.get('power_avg_w')}/{st.get('power_max_w')} ({st.get('power_over_250w')})"
            if kind == "prefill":
                par = f"O:{o.get('needle_hit')} S:{s.get('needle_hit')}"
            else:
                par = "EXACT" if (o.get("token_ids_sha") == s.get("token_ids_sha")) else "diff"
            lines.append(f"| `{tag}` | {kind} | {opp} | {spp} | {dpp} | {otg} | {stg} | {dtg} | {ow} | {sw} | {par} |")
        lines.append("")

    with open(args.out, "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Wrote comparison report to {args.out}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("run")
    p1.add_argument("--driver", choices=["ours", "stock"], required=True)
    p1.add_argument("--card", choices=list(CARDS.keys()), required=True)
    p1.add_argument("--suite", choices=["all", "qwen4", "nemo95b"], default="all")
    p1.add_argument("--prefill-lens", default="")
    p1.add_argument("--idle-sec", type=int, default=60)
    p1.add_argument("--out", required=True)
    p1.set_defaults(func=cmd_run)

    p2 = sub.add_parser("compare")
    p2.add_argument("ours_dir")
    p2.add_argument("stock_dir")
    p2.add_argument("--out", required=True)
    p2.set_defaults(func=cmd_compare)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
