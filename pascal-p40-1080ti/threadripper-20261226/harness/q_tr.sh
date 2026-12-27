#!/bin/bash
# runs a plan on the spare card; pauses our engines at 83 C, stops everything if the P40 opens
T=$HOME/engines/strata-t26; cd $T; PY=$HOME/engines/strata-venv/bin/python; RX="^($T/nemo/[^ ]*/ncx |$T/glim/|$HOME/engines/strata-w0/q4/engine/strata|$HOME/engines/strata-0237/engine/strata)"
systemctl is-active -q llama-qwen4 && { echo "production is up"; exit 1; }
( st=0; while sleep 2; do m=0; for b in 41 0a; do read -r t < <(cat /sys/bus/pci/devices/0000:$b:00.0/hwmon/hwmon*/temp1_input 2>/dev/null) && [[ $t -gt $m ]] && m=$t; done
 if [[ $m -ge 83000 && $st = 0 ]]; then pkill -STOP -f "$RX"; st=1; echo "$(date +%T) PAUSE $m (void)"; elif [[ $m -le 72000 && $st = 1 ]]; then pkill -CONT -f "$RX"; st=0; echo "$(date +%T) RESUME"; fi
 [[ -n "$(cat /sys/bus/pci/devices/0000:0b:00.0/hwmon/hwmon*/temp1_input 2>/dev/null)" ]] && { echo "P40 OPENED, stopping"; touch STOP; pkill -TERM -f "$RX"; sleep 30; }
done ) & W=$!; trap 'kill $W' EXIT
while read -r l; do [ -e STOP ] && { echo STOPPED; break; }; echo "== $(date +%T) $l" | cut -c1-120; $PY -u arm_tr.py "$l" 2>&1 < /dev/null; done < $1
echo "PLAN DONE $(date +%T)"
