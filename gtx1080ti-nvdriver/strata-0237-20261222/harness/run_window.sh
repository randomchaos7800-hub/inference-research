#!/bin/bash
# One GPU window for Strata 0.2.37. Watchdog must already be running.
# Frees the cards on the way out, including on error. Never touches the production binary.
set -u
BASE=$HOME/engines/strata-0237
echo $$ > "$BASE/run.pid"
OUT=$BASE/runs
PY=$HOME/engines/strata-venv/bin/python
H=$BASE/harness
mkdir -p "$OUT"
rm -f "$BASE/WINDOW_DONE" "$BASE/STOP"
LOG=$BASE/downtime.log
MILE=$BASE/milestones.log
export XDG_RUNTIME_DIR=/run/user/1000
export DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus
export TZ=America/Los_Angeles
export PYTHONUNBUFFERED=1
EXPECTED=a981ab20644b737425918563e9b3bbb8d1663a2043547db4b5c00aa124d48459
PROD=/home/dino/engines/strata/build-q4lite/strata

mile() { echo "$(date -Is) $*" | tee -a "$LOG" >> "$MILE"; }
CLEANED=0

kill_isolated() {
  local sig=$1 d exe
  for d in /proc/[0-9]*; do
    exe=$(readlink "$d/exe" 2>/dev/null || true)
    case "$exe" in
      /home/dino/engines/strata-0237/engine/strata*)
        sudo -n kill "-$sig" "${d#/proc/}" 2>/dev/null || true
        ;;
    esac
  done
}

cleanup() {
  [[ "$CLEANED" -eq 1 ]] && return
  CLEANED=1
  mile "CLEANUP"
  touch "$BASE/STOP"
  if [[ -f "$BASE/bench.pid" ]]; then
    kill -TERM "$(cat "$BASE/bench.pid")" 2>/dev/null || true
  fi
  kill_isolated TERM
  sleep 2
  kill_isolated KILL
  sleep 1
  owner=$(/usr/local/bin/gpu-owner-ctl status 2>/dev/null || true)
  mile "owner-before-free $owner"
  case "$owner" in
    grok*) "$HOME/bin/bench-gpu" free --resume >> "$LOG" 2>&1 || true ;;
  esac
  ok=""
  for _ in $(seq 1 60); do
    h=$(curl -s -m 3 http://10.0.0.20:8040/health || true)
    if echo "$h" | grep -q '"loaded": true'; then ok="$h"; break; fi
    sleep 3
  done
  if [[ -z "$ok" ]]; then
    mile "HEALTH missing, retry bench-serve"
    "$HOME/bin/bench-serve" on >> "$LOG" 2>&1 || true
    sleep 15
    ok=$(curl -s -m 5 http://10.0.0.20:8040/health || true)
  fi
  mile "HEALTH ${ok:-MISSING}"
  play_ok=""
  for _ in $(seq 1 40); do
    systemctl --user start qwen4-play >> "$LOG" 2>&1 || true
    p=$(curl -s -m 3 http://10.0.0.20:8041/health || true)
    if echo "$p" | grep -q '"ok"'; then play_ok="$p"; break; fi
    sleep 5
  done
  mile "PLAY ${play_ok:-MISSING}"
  after=$(sha256sum "$PROD" | awk '{print $1}')
  echo "$after" > "$OUT/prod-sha-after.txt"
  if [[ "$after" == "$EXPECTED" ]]; then
    mile "PROD_SHA_OK $after"
  else
    mile "PROD_SHA_CHANGED expected $EXPECTED got $after"
  fi
  owner=$(/usr/local/bin/gpu-owner-ctl status 2>/dev/null || true)
  mile "owner-after $owner"
  if [[ -f "$BASE/TAKE_STAMP" ]]; then
    t0=$(cat "$BASE/TAKE_STAMP")
    now=$(date +%s)
    mile "DOWNTIME_S $((now - t0)) take=$(date -Is -d "@$t0") back=$(date -Is)"
  fi
  date +%s > "$BASE/WINDOW_DONE"
  mile "CLEANUP_DONE"
}
on_signal() { cleanup; exit 1; }
trap cleanup EXIT
trap on_signal TERM INT

if [[ ! -f "$BASE/watchdog.pid" ]] || ! kill -0 "$(cat "$BASE/watchdog.pid")" 2>/dev/null; then
  mile "REFUSING take: watchdog is not running"
  exit 1
fi
pre=$(curl -s -m 5 http://10.0.0.20:8040/health || true)
echo "$pre" | grep -q '"loaded": true' || { mile "REFUSING take: production not loaded: $pre"; exit 1; }
mile "PRE $pre"
sha=$(sha256sum "$PROD" | awk '{print $1}')
echo "$sha" > "$OUT/prod-sha-before.txt"
if [[ "$sha" != "$EXPECTED" ]]; then
  mile "REFUSING take: production sha is $sha"
  exit 1
fi
mile "PROD_SHA_BEFORE $sha"

mile "PREFLIGHT tokenizer"
$PY "$H/bench.py" --preflight --out "$OUT" >> "$LOG" 2>&1 || { mile "REFUSING: tokenizer preflight failed"; exit 1; }
mile "TOKENIZER_OK"

sudo -n dmesg -T 2>/dev/null | grep -E 'Xid|NVRM:' > "$OUT/xid-before.txt" || true
date +%s > "$BASE/TAKE_STAMP"
mile "TAKE"
"$HOME/bin/bench-gpu" take grok strata237 || { mile "TAKE_FAILED"; exit 1; }
mile "TAKE_OK $(/usr/local/bin/gpu-owner-ctl status)"
free -m > "$OUT/free-after-take.txt"

mile "BENCH_START"
$PY "$H/bench.py" --run --out "$OUT" --deadline-file "$BASE/TAKE_STAMP"
rc=$?
mile "BENCH_RC $rc"
sudo -n dmesg -T 2>/dev/null | grep -E 'Xid|NVRM:' > "$OUT/xid-after.txt" || true
mile "WINDOW_BODY_DONE"
# cleanup trap frees and starts qwen4-play
exit "$rc"
