#!/bin/bash
# One session: prod baseline events -> master 77a2df42 control -> PR #476 topo guard -> production. Ends on production.
set -u; source ~/candidate-20261214/lib.sh
T=$HOME/test-control; cd $T
EV=$HOME/test-1580/events.py; PY=$HOME/torch-venv/bin/python
PRODOPTS=(runtime_engines=1 'pci_target=*' driver_version=580.178.04 gp10x_fan_pmu=1 gp10x_mclk_p0=3 gp10x_boost3=1 gp102_cold_post=1)
DONE=0
trap 'if [ $DONE -ne 1 ]; then echo "[$(ts)] aborted -> restore"; restore_prod; echo "after restore: $(loaded_id)"; fi' EXIT
mark() { echo "MARK $1 $(date "+%F %T")" | tee -a $T/marks.txt; }
clean() {
  local tn=$(cat /proc/sys/kernel/tainted) d=$(ps -eLo stat,comm | awk '$1 ~ /^D/ && $2 ~ /nv_open_q|nvidia/')
  echo "[$(ts)] gate[$1]: tainted=$tn D-state='${d}'"
  if [ $(( tn & ~12288 )) -ne 0 ] || [ -n "$d" ]; then echo "[$(ts)] GATE FAIL at $1 -> stop"; exit 8; fi
}
gpu() {
  local name=$1 to=$2; shift 2; clean "$name"; echo "[$(ts)] >> $name"
  "${L[@]}" timeout -k 5 $to "$@" > $T/$name.out 2>&1; local rc=$?
  grep -vE "$LQ" $T/$name.out | grep -E "card|peer|SMOKE|EVENTS|HANG|cross|Error|error|unsupported|\] " | grep -v '^JSON'
  echo "[$(ts)] << $name rc=$rc"
  if [ $rc -eq 124 ] || [ $rc -eq 137 ] || [ $rc -eq 3 ]; then echo "[$(ts)] TIMEOUT/HANG in $name -> stop, restore"; exit 9; fi
  return $rc
}
optsfor() { # build OPTS for a .ko from PRODOPTS, recording drops
  local ko=$1 tag=$2; /sbin/modinfo -p $ko | cut -d: -f1 > $T/$tag-params.txt; OPTS=()
  for o in "${PRODOPTS[@]}"; do if grep -qx "${o%%=*}" $T/$tag-params.txt; then OPTS+=("$o"); else echo "  $tag: DROP ${o%%=*} (unknown to module)"; fi; done
  echo "  $tag OPTS: ${OPTS[*]}"
}
desc() { local p; for p in $(ps -o pid= --ppid $1 2>/dev/null); do desc $p; echo $p; done; }
sha256sum -c SHA256SUMS || exit 1
optsfor $T/master77.ko master; MOPTS=("${OPTS[@]}")
optsfor $T/topo476.ko topo; TOPTS=("${OPTS[@]}")
~/bin/bench-gpu take claude "control: master 77a2df42 + #476 topo silicon" || { DONE=1; exit 1; }
echo "== prod: $(loaded_id)"; hw
mark prod-baseline-start
gpu ctl-prod-events 300 $PY $EV ctl-prod 2000 1500000
mark prod-baseline-end

echo "== swap to master 77a2df42"; mark master-swap
unload || exit 1; clean post-unload-prod; OPTS=("${MOPTS[@]}"); load_ko $T/master77.ko || exit 1
sleep 6; echo "-- gp102_events param: $(cat /sys/module/nvidia_rs/parameters/gp102_events 2>/dev/null || echo absent)"; hw
gpu master-smoke 120 $PY $C/smoke.py
gpu master-smoke2 120 $PY $C/smoke.py
for r in a b c; do gpu master-events-$r 300 $PY $EV master-$r 2000 1500000; echo -n "hw "; hw; done
mark master-end

echo "== swap to #476 topo"; mark topo-swap
unload || exit 1; clean post-unload-master; OPTS=("${TOPTS[@]}"); load_ko $T/topo476.ko || exit 1
sleep 6; hw
gpu topo-smoke 120 $PY $C/smoke.py
echo "== topo load both cards 45 s (thermal guard 84 C)"; clean topo-load
"${L[@]}" timeout -k 5 120 $PY $C/load.py 0 45 > $T/topo-load0.out 2>&1 & P0=$!
"${L[@]}" timeout -k 5 120 $PY $C/load.py 1 45 > $T/topo-load1.out 2>&1 & P1=$!
TRIP=0
for i in $(seq 1 18); do sleep 2.5; l=$(hw); [ $((i % 2)) -eq 0 ] && echo "t=$((i*5/2)) $l"
  for t in $(echo "$l" | grep -oE 'T=[0-9]+' | cut -d= -f2); do
    if [ "$t" -ge 84 ]; then echo "[$(ts)] THERMAL GUARD: ${t}C -> stopping load"; TRIP=1; fi; done
  if [ $TRIP -eq 1 ]; then for p in $P0 $P1; do sudo kill -TERM $(desc $p) 2>/dev/null; done; break; fi
done
wait $P0; r0=$?; wait $P1; r1=$?; echo "load rc=$r0/$r1 thermal_trip=$TRIP"; grep -h card $T/topo-load0.out $T/topo-load1.out
sleep 8; echo -n "idle+8s "; hw
{ [ $r0 -eq 124 ] || [ $r0 -eq 137 ] || [ $r1 -eq 124 ] || [ $r1 -eq 137 ]; } && { echo "load TIMEOUT -> stop"; exit 9; }
gpu topo-smoke2 120 $PY $C/smoke.py
mark topo-end

echo "== restore production"; mark prod-restore
unload || exit 1; clean post-unload-topo; load_ko prod || exit 1
echo "prod loaded: $(loaded_id)"
gpu ctl-prod-smoke 120 $PY $C/smoke.py
~/bin/bench-gpu free --resume; DONE=1
mark end
echo "== final module: $(loaded_id) tainted=$(cat /proc/sys/kernel/tainted)"
sleep 30; curl -s -m 10 http://10.0.0.20:8040/health; echo; ~/bin/bench-gpu status
echo "RUN COMPLETE"
