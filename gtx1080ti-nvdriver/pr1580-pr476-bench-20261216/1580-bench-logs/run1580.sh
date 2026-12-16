#!/bin/bash
# PR #1580 (head 64e26bbf) event/sync smoke on both 1080 Tis vs production. Ends on production.
set -u; source ~/candidate-20261214/lib.sh
T=$HOME/test-1580; K=$T/nvidia_rs.ko; cd $T
# production OPTS minus gp102_cold_post (not a parameter of the 1580 module; cards are warm-POSTed by production)
OPTS=(runtime_engines=1 'pci_target=*' driver_version=580.178.04 gp10x_fan_pmu=1 gp10x_mclk_p0=3 gp10x_boost3=1)
PY=$HOME/torch-venv/bin/python
DONE=0
trap 'if [ $DONE -ne 1 ]; then echo "[$(ts)] aborted -> restore"; restore_prod; echo "after restore: $(loaded_id)"; fi' EXIT
clean() { # taint must stay at baseline O+E (12288); no D-state nvidia threads
  local tn=$(cat /proc/sys/kernel/tainted) d=$(ps -eLo stat,comm | awk '$1 ~ /^D/ && $2 ~ /nv_open_q|nvidia/')
  echo "[$(ts)] gate[$1]: tainted=$tn D-state='${d}'"
  if [ $(( tn & ~12288 )) -ne 0 ] || [ -n "$d" ]; then echo "[$(ts)] GATE FAIL at $1 -> stop"; exit 8; fi
}
gpu() { # gpu NAME TIMEOUT cmd... ; timeout or hang = stop signal
  local name=$1 to=$2; shift 2; clean "$name"
  echo "[$(ts)] >> $name"
  "${L[@]}" timeout -k 5 $to "$@" > $T/$name.out 2>&1; local rc=$?
  grep -vE "$LQ" $T/$name.out | grep -E "card|peer|SMOKE|EVENTS|HANG|cross|Error|error|unsupported|\] " | grep -v '^JSON'
  echo "[$(ts)] << $name rc=$rc"
  if [ $rc -eq 124 ] || [ $rc -eq 137 ] || [ $rc -eq 3 ]; then echo "[$(ts)] TIMEOUT/HANG in $name -> stop, restore"; exit 9; fi
  return $rc
}
sha256sum -c SHA256SUMS || exit 1
echo "== 1580 params check:"; /sbin/modinfo -p $K | cut -d: -f1 > $T/1580-params.txt
for o in "${OPTS[@]}"; do grep -qx "${o%%=*}" $T/1580-params.txt && echo "  ok ${o%%=*}" || { echo "  UNKNOWN ${o%%=*} -> abort"; exit 1; }; done
~/bin/bench-gpu take claude "PR #1580 event/sync smoke" || { DONE=1; exit 1; }
echo "== prod: $(loaded_id)"
gpu prod-before-events 300 $PY $T/events.py prod-before 2000
D0=$(sudo dmesg | wc -l); echo $D0 > $T/dmesg-start-line
echo "== swap to 1580"; unload || exit 1; clean post-unload; load_ko $K || exit 1
sleep 6; sudo dmesg | tail -n +$D0 > $T/dmesg-1580-load.txt
echo "-- load problems:"; grep -i -E "oops|bug:|xid|warn|error|fail|fault|timeout|timed out|unknown param|ignored|retire" $T/dmesg-1580-load.txt | head -20
echo "-- gp102_events=$(cat /sys/module/nvidia_rs/parameters/gp102_events 2>/dev/null)"
gpu 1580-smoke 120 $PY $C/smoke.py
gpu 1580-events 300 $PY $T/events.py 1580 2000
echo "== load both cards 45 s"; clean load
"${L[@]}" timeout -k 5 120 $PY $C/load.py 0 45 > $T/1580-load0.out 2>&1 & P0=$!
"${L[@]}" timeout -k 5 120 $PY $C/load.py 1 45 > $T/1580-load1.out 2>&1 & P1=$!
for i in $(seq 1 9); do sleep 5; echo -n "t=$((i*5)) "; hw; done
wait $P0; r0=$?; wait $P1; r1=$?; echo "load rc=$r0/$r1"; grep -h card $T/1580-load0.out $T/1580-load1.out; sleep 8; echo -n "idle+8s "; hw
{ [ $r0 -eq 124 ] || [ $r0 -eq 137 ] || [ $r1 -eq 124 ] || [ $r1 -eq 137 ]; } && { echo "load TIMEOUT -> stop"; exit 9; }
gpu 1580-events-postload 300 $PY $T/events.py 1580-postload 2000
sudo dmesg | tail -n +$D0 > $T/dmesg-1580-all.txt
echo "== dmesg problems on 1580:"; grep -i -E "oops|bug:|xid|warn|error|fault|timed out|retire" $T/dmesg-1580-all.txt | tail -30
echo "== restore production"; unload || exit 1; clean post-unload2; load_ko prod || exit 1
echo "prod loaded: $(loaded_id)"
D1=$(sudo dmesg | wc -l)
gpu prod-smoke 120 $PY $C/smoke.py
gpu prod-after-events 300 $PY $T/events.py prod-after 2000
sudo dmesg | tail -n +$D1 > $T/dmesg-prod-after.txt
echo "== dmesg problems on prod-after:"; grep -i -E "oops|bug:|xid|warn|error|fault|timed out|retire" $T/dmesg-prod-after.txt | tail -10
~/bin/bench-gpu free --resume; DONE=1
echo "== final module: $(loaded_id) tainted=$(cat /proc/sys/kernel/tainted)"
sleep 30; curl -s -m 10 http://10.0.0.20:8040/health; echo; ~/bin/bench-gpu status
echo "RUN COMPLETE"
