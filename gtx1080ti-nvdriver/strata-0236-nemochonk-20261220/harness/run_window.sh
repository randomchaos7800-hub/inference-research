#!/bin/bash
# One GPU window for Strata 0.2.36. Watchdog must already be running (watchdog.pid).
# Frees the cards on the way out, including on error. Never reboots.
set -u
BASE=$HOME/engines/strata-0236
echo $$ > "$BASE/run.pid"
OUT=$BASE/runs
# Same interpreter the 0.2.35 receipt used. System python3 has no `regex`.
PY=$HOME/engines/strata-venv/bin/python
M=$HOME/models/nemochonk-strata-0236
H=$BASE/harness
mkdir -p "$OUT"
# A leftover WINDOW_DONE from a failed take would make the new watchdog exit immediately.
rm -f "$BASE/WINDOW_DONE" "$BASE/STOP"
LOG=$BASE/downtime.log

cleanup() {
  echo "$(date -Is) CLEANUP" | tee -a "$LOG"
  for p in $(ps -eo pid,stat,comm | awk '$3 ~ /^llama-perplex|^llama-imatrix/ && $2 ~ /^T/ {print $1}'); do
    kill -CONT "$p" 2>/dev/null || true
    echo "CONT $p" | tee -a "$LOG"
  done
  owner=$(/usr/local/bin/gpu-owner-ctl status 2>/dev/null || true)
  echo "owner-before-free $owner" | tee -a "$LOG"
  case "$owner" in
    grok*) "$HOME/bin/bench-gpu" free --resume >> "$LOG" 2>&1 || true ;;
  esac
  ok=""
  for _ in $(seq 1 40); do
    h=$(curl -s -m 3 http://10.0.0.20:8040/health || true)
    if echo "$h" | grep -q '"loaded": true'; then ok="$h"; break; fi
    sleep 3
  done
  if [[ -z "$ok" ]]; then
    echo "$(date -Is) HEALTH missing, retry bench-serve" | tee -a "$LOG"
    "$HOME/bin/bench-serve" on >> "$LOG" 2>&1 || true
    sleep 15
    ok=$(curl -s -m 5 http://10.0.0.20:8040/health || true)
  fi
  echo "$(date -Is) HEALTH ${ok:-MISSING}" | tee -a "$LOG"
  date +%s > "$BASE/WINDOW_DONE"
}
trap cleanup EXIT

if [[ ! -f "$BASE/watchdog.pid" ]] || ! kill -0 "$(cat "$BASE/watchdog.pid")" 2>/dev/null; then
  echo "REFUSING take: watchdog is not running" | tee -a "$LOG"
  exit 1
fi
pre=$(curl -s -m 5 http://10.0.0.20:8040/health || true)
echo "$pre" | grep -q '"loaded": true' || { echo "REFUSING take: production not loaded: $pre" | tee -a "$LOG"; exit 1; }
echo "$(date -Is) PRE $pre" | tee -a "$LOG"

echo "PREFLIGHT $(date -Is)" | tee -a "$LOG"
set -o pipefail
$PY - << 'PY' | tee -a "$LOG"
import sys
sys.path[:0] = ["/home/dino/engines/strata-0236/src/terminal", "/home/dino/engines/strata-0236/src/terminal/tools"]
import nemochonk_tokenizer as T
tok = T.load_hf("/home/dino/models/nemochonk-strata-0236/tokenizer/tokenizer.json")
ids = tok.encode("The capital of France is", parse_special=False)
assert ids
print("TOKENIZER_OK", len(ids))
PY
pf=$?
set +o pipefail
[[ $pf -eq 0 ]] || { echo "REFUSING: tokenizer preflight failed" | tee -a "$LOG"; exit 1; }

sudo -n dmesg -T 2>/dev/null | grep -E 'Xid|NVRM:' > "$OUT/xid-before.txt" || true
ps -eo pid,stat,etimes,comm,args | awk '/llama-perplex|llama-imatrix|llama-quantize/ && !/awk/' | cut -c1-300 > "$OUT/background-jobs-at-start.txt" || true

date +%s > "$BASE/TAKE_STAMP"
echo "$(date -Is) TAKE" | tee -a "$LOG"
"$HOME/bin/bench-gpu" take grok strata-0236 || exit 1

# Recompute the official planner now that serving has released its RAM.
$PY - << 'PY' > "$OUT/planner.json"
import json, sys
sys.path[:0] = ["/home/dino/engines/strata-0236/src/terminal", "/home/dino/engines/strata-0236/src/terminal/tools"]
from strata_control import nemochonk_fit as N, split_engine
total, avail = split_engine.ram_gib()
one = [{"index": 0, "vram_gb": 11.0, "compute_cap": "6.1"}]
two = one + [{"index": 1, "vram_gb": 11.0, "compute_cap": "6.1"}]
out = {"total_gib": round(total, 2), "avail_gib": round(avail, 2)}
for n, gpus in (("one", one), ("two", two)):
    out[n] = {}
    for build in ("Compact", "Ultra"):
        p = N.launch_plan(build, gpus, total, ram_available_gib=avail, vision=False, ctx=131072)
        out[n][build] = {k: p.get(k) for k in ("ctx", "mode", "tier", "fits", "note", "warnings", "args", "memory_args", "resident_pct", "experts_vram_gib", "experts_ram_gib", "ram_budget_gib", "ssd_gib", "elastic", "kv")}
print(json.dumps(out, indent=2, default=str))
PY
$PY -c "import json;json.load(open('$OUT/planner.json'))['one']['Compact']['memory_args']" || { echo "PLANNER_FAIL $(date -Is)" | tee -a "$LOG"; exit 1; }
echo "PLANNER $(date -Is)" | tee -a "$LOG"
cat "$OUT/planner.json" | tee -a "$LOG"

ram_of() {
  $PY -c "import json;a=json.load(open('$OUT/planner.json'))['one']['$1']['memory_args'];print(a[a.index('--ram-gib')+1])"
}
free -m > "$OUT/free-after-take.txt"

START=$(date +%s)
# Stop starting new configs at 72 min so the 85 min watchdog is not the thing that cuts a prefill.
budget_ok() { local now=$(date +%s); [[ $((now - START)) -lt $((72 * 60)) ]]; }

run() {
  local tag="$1" pack="$2" ctx="$3" extra="$4" stages="$5"
  if [[ -f "$BASE/STOP" ]]; then echo "STOP set, skipping $tag"; return 0; fi
  if ! budget_ok; then echo "BUDGET skip $tag $(date -Is)" | tee -a "$LOG"; return 0; fi
  echo "=== $tag ctx=$ctx extra=$extra stages=$stages $(date -Is)" | tee -a "$LOG"
  $PY "$H/strata_bench.py" --tag "$tag" --pack "$pack" --out "$OUT" --ctx "$ctx" \
    --ref "$H/ref_llama_20261217.json" --nauta-text "$H/nauta_3000.txt" \
    --extra "$extra" --stages "$stages" --pause --nsamp 5 \
    2>&1 | tee -a "$OUT/window.log" | grep -a -E "^READY|^empty|^depth|^parity|^fill16k|^fill32k|^probe|^SMI|^ERROR|^WROTE|^HOT|^STOPPED|^CONT|^TOKENIZER" || true
  rc=${PIPESTATUS[0]}
  if [[ ! -f "$OUT/${tag}.json" ]]; then
    echo "BENCH_ABORT $tag rc=$rc no json $(date -Is)" | tee -a "$LOG"
    exit 1
  fi
  # keep the lines that say what the engine decided
  if [[ -f "$OUT/${tag}.engine.log" ]]; then
    grep -a -E "peer:|CPU expert|host link|speculative|dp4a|DP4A|grouped|bf16|exit|error|Xid" "$OUT/${tag}.engine.log" | head -40 > "$OUT/${tag}.keylines.txt" || true
  fi
}

RC=$(ram_of Compact)
RU=$(ram_of Ultra)
echo "RAM compact=$RC ultra=$RU" | tee -a "$LOG"

# Two-card question. Official planner emits no --peer-device on 2x 11 GB (see planner.json).
# These two probes are the 0.2.35 command, then Adam's --peer-pool flag.
run peer-device-compact "NemoChonk-Nano-95B-A7B-Compact.strata" 131072 "--ram-gib $RC --peer-device 1" "probe"
run peer-pool-compact "NemoChonk-Nano-95B-A7B-Compact.strata" 131072 "--ram-gib $RC --peer-device 1 --peer-pool" "probe"

# Does peer-pool actually put weight on card 1?
peer_uses_gpu1=0
$PY - << 'PY'
import json, os, sys
p="/home/dino/engines/strata-0236/runs/peer-pool-compact.json"
if not os.path.exists(p):
    print("PEER_JSON_MISSING")
    raise SystemExit(2)
d=json.load(open(p))
if d.get("error"):
    print("PEER_ERROR", d["error"])
s=d.get("smi_after_load") or ""
lines=[ln for ln in s.splitlines() if "MiB" in ln]
print("SMI_LINES", len(lines))
for ln in lines: print(ln)
# second gpu memory.used is field 4 of the csv: "1, NVIDIA ..., 580.xx, NNN MiB, ..."
if len(lines) >= 2:
    used=lines[1].split(",")[3]
    n=int("".join(ch for ch in used if ch.isdigit()) or "0")
    print("GPU1_USED_MIB", n)
    raise SystemExit(0 if n > 500 else 1)
raise SystemExit(1)
PY
ec=$?
if [[ $ec -eq 0 ]]; then peer_uses_gpu1=1; echo "PEER_POOL uses GPU1" | tee -a "$LOG"
elif [[ $ec -eq 2 ]]; then echo "PEER_POOL probe json missing" | tee -a "$LOG"
else echo "PEER_POOL does not use GPU1" | tee -a "$LOG"; fi

FULL="nauta,depth,fill16k,fill32k,parity"
SHORT="nauta,depth,fill16k,parity"

run compact "NemoChonk-Nano-95B-A7B-Compact.strata" 131072 "--ram-gib $RC" "$FULL"
run compact-cpu7 "NemoChonk-Nano-95B-A7B-Compact.strata" 131072 "--ram-gib $RC --cpu-experts 7" "$FULL"
# Same ctx the 0.2.35 receipt used, so the decode/prefill rows compare directly.
run compact-cpu7-ctx32k "NemoChonk-Nano-95B-A7B-Compact.strata" 32768 "--ram-gib $RC --cpu-experts 7" "$FULL"

if [[ "$peer_uses_gpu1" -eq 1 ]]; then
  run compact-peer-pool "NemoChonk-Nano-95B-A7B-Compact.strata" 131072 "--ram-gib $RC --peer-device 1 --peer-pool" "$FULL"
fi

run ultra "NemoChonk-Nano-95B-A7B-Ultra.strata" 131072 "--ram-gib $RU" "$FULL"
run ultra-cpu7 "NemoChonk-Nano-95B-A7B-Ultra.strata" 131072 "--ram-gib $RU --cpu-experts 7" "$SHORT"

if [[ "$peer_uses_gpu1" -eq 1 ]]; then
  run ultra-peer-pool "NemoChonk-Nano-95B-A7B-Ultra.strata" 131072 "--ram-gib $RU --peer-device 1 --peer-pool" "$SHORT"
fi

sudo -n dmesg -T 2>/dev/null | grep -E 'Xid|NVRM:' > "$OUT/xid-after.txt" || true
echo "$(date -Is) WINDOW_BODY_DONE" | tee -a "$LOG"
# cleanup trap frees
