#!/bin/bash
# Claim the bench GPUs, run the EP2 sample and determinism arms, then resume production.
# A separate watchdog also frees at 60 minutes if this script dies.
set -u
ROOT="$HOME/engines/strata-ep2-update-20261221"
RUN="$ROOT/run"
mkdir -p "$RUN"
PY="$HOME/engines/strata-venv/bin/python"
AFTER="$ROOT/build-q4lite/strata"
BEFORE="$HOME/engines/strata-2card/build-ep2/strata"
NEWTERM="$ROOT/src/terminal"
OLDTERM="$HOME/engines/strata-2card/baseline-terminal"
TL="$RUN/timeline.txt"
log() { echo "$(date -Is) $*" | tee -a "$TL"; }

freed=0
cleanup() {
    trap - EXIT
    if [[ "$freed" -eq 0 ]]; then
        freed=1
        log "FREE_BEGIN"
        "$HOME/bin/bench-gpu" free --resume || log "FREE_ERR $?"
        log "FREE_DONE owner=$(/usr/local/bin/gpu-owner-ctl status 2>/dev/null || true)"
        local i body
        for i in $(seq 1 48); do
            body=$(curl -fsS --max-time 5 http://127.0.0.1:8040/health 2>/dev/null || true)
            if printf '%s' "$body" | "$PY" -c 'import sys,json
try:
    j=json.load(sys.stdin)
except Exception:
    sys.exit(1)
sys.exit(0 if j.get("loaded") is True else 1)' 2>/dev/null; then
                printf '%s\n' "$body" > "$RUN/health.json"
                log "HEALTH_OK"
                exit 0
            fi
            sleep 10
        done
        log "HEALTH_FAIL"
        exit 1
    fi
}

sudo -n true || { log "SUDO_FAIL"; exit 1; }
log "TAKE_BEGIN owner=$(/usr/local/bin/gpu-owner-ctl status 2>/dev/null || true)"
if ! "$HOME/bin/bench-gpu" take grok strata-ep2 | tee -a "$TL"; then
    log "TAKE_REFUSED"
    exit 75
fi
log "TAKE_DONE"
nohup bash "$ROOT/watchdog.sh" >"$RUN/watchdog.log" 2>&1 &
echo $! > "$RUN/watchdog.pid"
log "WATCHDOG_PID $(cat "$RUN/watchdog.pid")"
trap cleanup EXIT

arm() {
    local tag="$1" exe="$2" mode="$3" reps="$4" root="$5"
    shift 5
    log "ARM_BEGIN $tag"
    if ! "$PY" -u "$ROOT/run.py" "$tag" "$exe" "$mode" "$reps" "$root" "$@"; then
        log "ARM_FAIL $tag"
        return 1
    fi
    log "ARM_OK $tag"
}

arm after-sample "$AFTER" sample 1 "$NEWTERM" STRATA_EP2=1 || exit 1
arm before-sample "$BEFORE" sample 1 "$OLDTERM" STRATA_EP2=1 || exit 1
arm after-det "$AFTER" det 5 "$NEWTERM" STRATA_EP2=1 XARGS='--deterministic+--suffix-draft+0' || exit 1

take_line=$(grep -m1 'TAKE_DONE' "$TL" || true)
take_ts=${take_line%% *}
take_epoch=$(date -d "$take_ts" +%s 2>/dev/null || date +%s)
now=$(date +%s)
elapsed=$((now - take_epoch))
if (( elapsed < 2100 )); then
    arm after-det-b "$AFTER" det 5 "$NEWTERM" STRATA_EP2=1 XARGS='--deterministic+--suffix-draft+0' || exit 1
else
    log "SKIP_SECOND_DET elapsed=$elapsed"
fi
log "ARMS_DONE"
exit 0
