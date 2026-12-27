#!/bin/bash
# PR #11385 retest (head 693e0a692) on the SPARE 1080 Ti (41:00.0, rmapi gpu2). usage: run_85b.sh up|off <plan>
#  up  = production is running: freeze our engine whenever production's card is busy
#  off = production must be stopped already (home 1's window); this script never stops or starts it
# Stops at 80 C. Never opens the P40.
set -u
MODE=$1; PLAN=$2; T=$HOME/engines/strata-t26; cd $T; O=$T/runs/11385b-$MODE; mkdir -p $O
PY=$HOME/engines/strata-venv/bin/python; OF=$HOME/GPU_OWNER; TAG="spare 41:00.0: home3 PR 11385 retest"; RX="^$T/nemo/[^ ]*/(ncx|ncx_cpu_expert_test) "
S=/sys/bus/pci/devices/0000:41:00.0; P=/sys/bus/pci/devices/0000:0a:00.0; Q=/sys/bus/pci/devices/0000:0b:00.0
exec 9>$HOME/engines/gpu2.flock; flock -n 9 || { echo "spare locked"; exit 1; }
h(){ cat $1/hwmon/hwmon*/$2 2>/dev/null; }
ours(){ pgrep -f "$RX"; }
grep -q "41:00.0" $OF && { echo "spare has an owner:"; cat $OF; exit 1; }
[[ -n "$(h $Q temp1_input)" ]] && { echo "P40 is open, not starting"; exit 1; }
[[ -n "$(ours)" ]] && { echo "an engine of ours is still there"; exit 1; }
t=$(h $S temp1_input); [[ "$t" =~ ^[0-9]+$ ]] || { echo "no temperature on the spare"; exit 1; }
A=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
if [[ $MODE = off ]]; then systemctl is-active -q llama-qwen4 && { echo "production is up"; exit 1; }; [[ $A -gt 52000 ]] || { echo "only $A MiB free"; exit 1; }
else [[ $A -gt 36000 ]] || { echo "only $A MiB free"; exit 1; }; fi
rm -f STOP; T0=$(date +%s); LIM=${LIM:-1200}
echo "$TAG $(date -Iseconds)" >> $OF
( exec 9>&-; echo "time,temp,gpc,mem,uW,util,link,width,prod_temp,prod_util,avail_mib"
  while sleep 2; do echo "$(date +%T),$(h $S temp1_input),$(h $S gpc_clock_mhz),$(h $S mem_clock_mhz),$(h $S power1_average),$(h $S gpu_util_pct),$(cat $S/current_link_speed),$(cat $S/current_link_width),$(h $P temp1_input),$(h $P gpu_util_pct),$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)"; done ) > $O/gpu.csv & W1=$!
( exec 9>&-; while sleep 1; do w=""; t=$(h $S temp1_input); [[ "$t" =~ ^[0-9]+$ && $t -ge 80000 ]] && w="spare at $t"
  [[ -n "$(h $Q temp1_input)" ]] && w="P40 opened"; m=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo); [[ $m -lt 3500 ]] && w="low memory $m MiB"
  [[ $(( $(date +%s)-T0 )) -gt $LIM ]] && w="time limit"
  [[ -n "$w" ]] && { touch STOP; pkill -CONT -f "$RX"; pkill -TERM -f "$RX"; echo "$(date +%T) STOPPED: $w" | tee -a $O/events.txt; sleep 20; }; done ) & W2=$!
W3=; if [[ $MODE = up ]]; then ( exec 9>&-; b=0; i=0; while sleep 0.5; do u=$(h $P gpu_util_pct); [[ "$u" =~ ^[0-9]+$ ]] || u=0
  if [[ $u -gt 5 ]]; then i=0; pkill -STOP -f "$RX"; [[ $b = 0 ]] && { b=1; echo "$(date +%T) PROD_BUSY" >> $O/events.txt; }
  elif [[ $b = 1 ]]; then i=$((i+1)); [[ $i -ge 4 ]] && { pkill -CONT -f "$RX"; b=0; echo "$(date +%T) PROD_IDLE" >> $O/events.txt; }; fi; done ) & W3=$!; fi
fin(){ kill $W1 $W2 $W3 2>/dev/null; pkill -CONT -f "$RX"; pkill -TERM -f "$RX"; sleep 2; sed -i "/^$TAG/d" $OF; echo "OWNER $(cat $OF)"; echo "FINISHED $(date +%T)"; }
trap fin EXIT; trap 'exit 143' TERM INT HUP
while read -r l; do [[ -z "$l" ]] && continue; [ -e STOP ] && { echo STOPPED; break; }
  for i in $(seq 30); do t=$(h $S temp1_input); [[ "$t" =~ ^[0-9]+$ && $t -le 60000 ]] && break; sleep 2; done
  echo "== $(date +%T) t=$t $l" | cut -c1-130; $PY -u arm_tr.py "$l" 2>&1 < /dev/null 9>&-; done < $PLAN
sudo -n dmesg | grep -iE "xid|oom" | tail -5 > $O/xid.txt
