# Copy of ~/engines/strata-dsv41/speed.py (same prompt, same flags); only change: the full stdout (generated ids) is also
# written to $IDS_OUT so outputs can be compared run to run. Run with cwd ~/engines/strata-dsv41.
import sys, time, subprocess, tempfile, os
from pathlib import Path
W = Path.cwd()   # run.sh cds to ~/engines/strata-dsv41 (Path.home() is /root under the launcher)
sys.path.insert(0, str(W / "tools" / "dsv41")); sys.path.insert(0, str(W / "tools"))
import smoke
exe, pack, gpus = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
tok = smoke.tokenizer(pack)
body = ("Explain, step by step, how a CPU executes an instruction: fetch, decode, execute, memory access and write-back. "
        "Cover pipelining, branch prediction, caches and out-of-order execution, with one concrete example for each. ") * 8
prompt = "<｜begin▁of▁sentence｜><｜User｜>" + body + "<｜Assistant｜></think>"
ids = tok.encode(prompt, parse_special=True)
f = tempfile.NamedTemporaryFile("w", delete=False, suffix=".ids"); f.write(",".join(map(str, ids))); f.close()
print("prompt tokens:", len(ids), flush=True)
t = time.time()
r = subprocess.run([exe, "--pack", str(pack), "--ids", "@" + f.name, "--n", "200", "--max-context", "4096", "--dspark", "none", "--gpus", gpus] + os.environ.get("EXTRA","").split(),
                   capture_output=True, text=True, errors="replace")
print("wall s: %.1f  exit %d" % (time.time() - t, r.returncode))
print("--- stderr tail"); print("\n".join(r.stderr.strip().splitlines()[-120:]))
print("--- stdout tail"); print(r.stdout.strip()[-600:])
if os.environ.get("IDS_OUT"):
    Path(os.environ["IDS_OUT"]).write_text(r.stdout)
    try:
        out = [int(x) for x in r.stdout.strip().split(",") if x.strip()]
        Path(os.environ["IDS_OUT"] + ".txt").write_text(tok.decode(out) if hasattr(tok, "decode") else "")
    except Exception as e:
        print("decode of output ids failed:", e)
