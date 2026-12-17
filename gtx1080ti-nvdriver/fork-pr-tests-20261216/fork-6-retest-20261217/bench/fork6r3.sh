#!/bin/bash
# Fork PR #6 retest (2026-12-17): read-only notes builds (REVIEW-ONLY, never pushed) of the #545 base fd1cabd45
# x2 back to back, #6 1681a46c x3, base again, then (only if that base passed) the local combo
# (#6 1681a46c + #7 a3ec1386 + #5 fca5f343, review-only merge 79be91052) x2. Both GTX 1080 Tis (GP102).
# Ends on production. Copied from fork6r.sh (2026-12-16); diff: cycle list, T, note dump, wedge-aware trap.
# Procedure copied from ~/candidate-20261214b/cand2-ab.sh + ~/candidate-20261214/lib.sh
# and ~/test-1580/run1580-v3.sh. No sysfs resets, no reboot, no pkill -f / pgrep -f.
set -u; source ~/candidate-20261214/lib.sh
T=$HOME/test-fork6r3; cd $T
# Production OPTS minus gp10x_fan_pmu, gp10x_mclk_p0, gp10x_boost3, gp102_cold_post:
# none is a parameter of fd1cabd45-based builds. Cards are warm-POSTed by production.
OPTS=(runtime_engines=1 'pci_target=*' driver_version=580.178.04)
PY=$HOME/torch-venv/bin/python
TMAX=83          # abort a load above this
TCOOL=75         # wait for this before starting CUDA work
DONE=0
safe_restore() { # load production; give the GPUs back only if production passes its smoke on both cards
  echo "[$(ts)] aborted -> restore production (no free until smoke passes)"
  [ -d /sys/module/nvidia_rs ] && unload; load_ko prod; sleep 4
  timeout -k 5 120 "${L[@]}" $PY $HOME/candidate-20261214/smoke.py > $T/prod-abort-smoke.out 2>&1
  if grep -q "SMOKE PASS" $T/prod-abort-smoke.out && grep -q "devices 2$" $T/prod-abort-smoke.out; then ~/bin/bench-gpu free --resume; echo "[$(ts)] production OK, bench freed"
  else echo "[$(ts)] PRODUCTION SMOKE FAILED -> WEDGED, bench still held, log then reboot"; fi
  echo "after restore: $(loaded_id) tainted=$(cat /proc/sys/kernel/tainted)"; }
trap 'if [ $DONE -ne 1 ]; then safe_restore; fi' EXIT
SUMMARY=$T/summary.tsv
printf 'tag\tmodule\tload_rc\tsmoke\tcard0_err\tcard1_err\tpeer_GBps\tpeer_exact\tunload_rc\tunload_s\tpeakT\tnotes_card01\tnotes_card02\tproblems\n' > $SUMMARY

clean() { # taint must stay at baseline O+E (12288); no D-state nvidia threads
  local tn=$(cat /proc/sys/kernel/tainted) d=$(ps -eLo stat,comm | awk '$1 ~ /^D/ && $2 ~ /nv_open_q|nvidia/')
  echo "[$(ts)] gate[$1]: tainted=$tn D-state='${d}'"
  if [ $(( tn & ~12288 )) -ne 0 ] || [ -n "$d" ]; then echo "[$(ts)] GATE FAIL at $1 -> stop"; exit 8; fi
}
maxtemp() { local m=0 b d t; for b in $BDFS; do d=$(ls -d /sys/bus/pci/devices/$b/hwmon/hwmon* 2>/dev/null | head -1)
  [ -n "$d" ] || continue; t=$(cat $d/temp1_input 2>/dev/null) || continue; [ -n "$t" ] || continue
  t=$((t/1000)); [ $t -gt $m ] && m=$t; done; echo $m; }
temps() { local b d; for b in $BDFS; do d=$(ls -d /sys/bus/pci/devices/$b/hwmon/hwmon* 2>/dev/null | head -1)
  printf '%s=%sC ' ${b:5:2} $(( $(cat $d/temp1_input 2>/dev/null || echo 0) / 1000 )); done; }
cool() { local i mt; for i in $(seq 1 24); do mt=$(maxtemp); [ $mt -le $TCOOL ] && return 0
  echo "[$(ts)] cooling: $(temps)"; sleep 5; done; mt=$(maxtemp); [ $mt -le $TMAX ] || { echo "[$(ts)] TEMP $mt > $TMAX -> stop"; exit 10; }; }
PEAK=0
gpu() { # gpu NAME TIMEOUT cmd... ; timeout or hang = stop signal
  local name=$1 to=$2; shift 2; clean "$name"; cool
  echo "[$(ts)] >> $name  $(temps)"
  "${L[@]}" timeout -k 5 $to "$@" > $T/$name.out 2>&1 &
  local pid=$! mt
  while st=$(awk '{print $3}' /proc/$pid/stat 2>/dev/null) && [ -n "$st" ] && [ "$st" != Z ]; do sleep 1; mt=$(maxtemp); [ $mt -gt $PEAK ] && PEAK=$mt
    if [ $mt -gt $TMAX ]; then echo "[$(ts)] TEMP $mt > $TMAX during $name -> stop"; sudo kill -TERM $pid; wait $pid; exit 10; fi; done
  wait $pid; local rc=$?
  grep -vE "$LQ" $T/$name.out | grep -E "card|peer|SMOKE|Error|error|unsupported"
  echo "[$(ts)] << $name rc=$rc peakT=${PEAK}C  $(temps)"
  if [ $rc -eq 124 ] || [ $rc -eq 137 ] || [ $rc -eq 3 ]; then echo "[$(ts)] TIMEOUT/HANG in $name -> stop, restore"; exit 9; fi
  return $rc
}
PROB="oops|bug:|xid|warn|error|fail|fault|timeout|timed out|unknown param|ignored|retire|quarantin|reboot required|4c4701bf|4c47003f"
cycle() { # cycle TAG KO
  local tag=$1 ko=$2 t0 t1 rc lrc urc s=FAIL e0=- e1=- gb=- ex=- n1 n2 np
  PEAK=0; t0=$(date +%s); echo; echo "======== [$(ts)] cycle $tag ($ko)"
  clean pre-load-$tag
  load_ko $T/$ko; lrc=$?
  [ $lrc -eq 0 ] || { echo "[$(ts)] load failed -> stop"; exit 11; }
  echo "-- gp102_events=$(cat /sys/module/nvidia_rs/parameters/gp102_events 2>/dev/null) runtime_engines=$(cat /sys/module/nvidia_rs/parameters/runtime_engines)"
  sleep 4
  gpu $tag-smoke 120 $PY $HOME/candidate-20261214/smoke.py; rc=$?
  # fork58 lesson: smoke.py says PASS with 0 devices, so require both cards.
  grep -q "SMOKE PASS" $T/$tag-smoke.out && grep -q "devices 2$" $T/$tag-smoke.out && s=PASS
  e0=$(grep -o 'card0 .*rel_err=[^ ]*' $T/$tag-smoke.out | sed 's/.*rel_err=//'); e1=$(grep -o 'card1 .*rel_err=[^ ]*' $T/$tag-smoke.out | sed 's/.*rel_err=//')
  gb=$(grep -o '[0-9.]* GB/s' $T/$tag-smoke.out | cut -d' ' -f1); ex=$(grep -o 'byte_exact=[A-Za-z]*' $T/$tag-smoke.out | cut -d= -f2)
  sleep 2
  t1=$(date +%s.%N); clean pre-unload-$tag; unload; urc=$?; local us=$(awk -v a=$t1 -v b=$(date +%s.%N) 'BEGIN{printf "%.1f", b-a}')
  sleep 2
  sudo journalctl -k -o short-precise --since "@$t0" > $T/$tag-journal.txt
  echo "-- diag notes $tag:"; grep -E 'note 4c470f' $T/$tag-journal.txt | sed 's/^.*kernel: nvidia_rs //' > $T/$tag-diag.txt; grep -cE 'note' $T/$tag-diag.txt
  echo "-- teardown notes $tag:"; grep -E 'note 4c4700(3[0-9a-f]|b[5-9]|6b)|note 4c4701(bf|b7)|quarantin|retire|teardown failed|reboot required' $T/$tag-journal.txt | sed 's/^.*kernel: //'
  n1=$(grep '0000:01:00.0: bringup note' $T/$tag-journal.txt | grep -oE 'note 4c4700(31|32|33|34|b5|6b|b9|35) [0-9a-f]+' | sed 's/note 4c4700\(..\) 0*\([0-9a-f]\)/\1:\2/' | tr '\n' ' ')
  n2=$(grep '0000:02:00.0: bringup note' $T/$tag-journal.txt | grep -oE 'note 4c4700(31|32|33|34|b5|6b|b9|35) [0-9a-f]+' | sed 's/note 4c4700\(..\) 0*\([0-9a-f]\)/\1:\2/' | tr '\n' ' ')
  echo "-- problems $tag:"; grep -iE "$PROB" $T/$tag-journal.txt | grep -v 'by de-fault' | sed 's/^.*kernel: //' | head -20
  np=$(grep -iE "$PROB" $T/$tag-journal.txt | grep -vc 'by de-fault')
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' $tag $ko $lrc $s "$e0" "$e1" "$gb" "$ex" $urc $us $PEAK "$n1" "$n2" $np >> $SUMMARY
  echo "-- tainted=$(cat /proc/sys/kernel/tainted) unload_rc=$urc unload_s=$us"
  [ $urc -eq 0 ] || { echo "[$(ts)] UNLOAD FAILED -> stop (no retry)"; exit 12; }
  # A failed base smoke stops the run; a failed candidate smoke is the result being measured, so
  # continue only when unload returned 0 (checked above) and the clean gate below passes.
  if [ $s != PASS ]; then case $tag in base*) echo "[$(ts)] BASE SMOKE FAILED -> stop"; exit 13;; esac
    echo "[$(ts)] candidate $tag smoke FAILED (recorded); continuing after clean gate"; fi
  clean post-unload-$tag
}

sha256sum -c SHA256SUMS || exit 1
for k in $(awk '{print $2}' SHA256SUMS); do /sbin/modinfo -p $T/$k | cut -d: -f1 > $T/$k.params
  for o in "${OPTS[@]}"; do grep -qx "${o%%=*}" $T/$k.params || { echo "UNKNOWN ${o%%=*} in $k -> abort"; exit 1; }; done
  echo "$k: vermagic $(/sbin/modinfo -F vermagic $T/$k) buildid $(readelf -n $T/$k | awk '/Build ID/{print $3}')"; done
clean start
echo "== prod before: $(loaded_id)  $(temps)"
~/bin/bench-gpu take claude "fork PR #6 retest: 1681a46c x3 (+ #6/#7/#5 combo x2) vs #545 base, read-only notes builds" || { DONE=1; exit 1; }
echo "== prod: $(loaded_id)"
gpu prod-before-smoke 120 $PY $HOME/candidate-20261214/smoke.py
unload || exit 1; clean post-prod-unload
cycle base1a basediag.ko
cycle base1b basediag.ko
cycle r6a pr6diag.ko
cycle r6b pr6diag.ko
cycle r6c pr6diag.ko
cycle base2 basediag.ko
cycle cmb1 combodiag.ko
cycle cmb2 combodiag.ko

echo; echo "== restore production"; T0=$(date +%s); load_ko prod || exit 1
echo "prod loaded: $(loaded_id)"; sleep 4
gpu prod-after-smoke 120 $PY $HOME/candidate-20261214/smoke.py
grep -q "SMOKE PASS" $T/prod-after-smoke.out && grep -q "devices 2$" $T/prod-after-smoke.out || { echo "[$(ts)] PROD-AFTER SMOKE FAILED -> stop"; exit 14; }
sudo journalctl -k -o short-precise --since "@$T0" > $T/prod-after-journal.txt
echo "== problems on prod-after:"; grep -iE "$PROB" $T/prod-after-journal.txt | grep -v 'by de-fault' | sed 's/^.*kernel: //' | head
~/bin/bench-gpu free --resume; DONE=1
echo "== final module: $(loaded_id) tainted=$(cat /proc/sys/kernel/tainted)"
sleep 30; curl -s -m 10 http://10.0.0.20:8040/health; echo; ~/bin/bench-gpu status
echo; column -t -s $'\t' $SUMMARY
echo "RUN COMPLETE"
