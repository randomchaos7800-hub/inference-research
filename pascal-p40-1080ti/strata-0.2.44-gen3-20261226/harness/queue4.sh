#!/bin/bash
# usage: queue.sh plan.jsonl   Card 0 only, production stays up. Skips arms already done. "touch STOP" ends it after killing our engine.
set -u
T=$HOME/engines/strata-t26; W=$HOME/engines/strata-w0; cd $T; mkdir -p runs
PY=$HOME/engines/strata-venv/bin/python; OF=$HOME/GPU_OWNER; TAG="card 0: home3 strata PR tests"; R=$T/queue.log
log(){ echo "$(date -Is) $*" | tee -a $R; }
q(){ nvidia-smi -i 0 --query-gpu=$1 --format=csv,noheader,nounits; }
[[ "$(head -1 $OF)" == "serving qwen4"* && $(grep -c . $OF) = 1 ]] || { log "REFUSED owner: $(tr '\n' ';' < $OF)"; exit 1; }
[[ -e $HOME/.local/state/qwen4-play.disabled ]] || { log "REFUSED qwen4-play is enabled on card 0"; exit 1; }
exec 9>$HOME/engines/card0.flock; flock -n 9 || { log "REFUSED card0 locked"; exit 1; }
[[ "$(q name)" == *"1080 Ti"* && $(q memory.used) -lt 200 ]] || { log "REFUSED card 0 busy or wrong card"; exit 1; }
[[ -e STOP ]] && { log "REFUSED: STOP file is present"; exit 1; }
ours(){ local d e; for d in /proc/[0-9]*; do e=$(readlink $d/exe 2>/dev/null); case "$e" in $T/nemo/*/ncx|$T/glim/*/strata-glimmer|$W/q4/engine/strata) echo ${d#/proc/};; esac; done; }
fin(){ kill $WD 2>/dev/null; p=$(ours); [[ -n "$p" ]] && { kill -CONT $p; kill -TERM $p; sleep 5; p=$(ours); [[ -n "$p" ]] && kill -KILL $p; }; sleep 2
  sed -i "/^$TAG/d" $OF; log "END card0 MiB=$(q memory.used) owner: $(cat $OF)"; }
( exec 9>&-; st=0; while sleep 2; do g=$(( $(cat /sys/bus/pci/devices/0000:01:00.0/hwmon/hwmon*/temp1_input) / 1000 )); m=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo); p=$(ours)
  if [[ $g -ge 83 && $st = 0 && -n "$p" ]]; then kill -STOP $p; st=1; echo "$(date -Is) PAUSE temp=$g (this arm's timing is void)" >> $R
  elif [[ $g -le 72 && $st = 1 ]]; then [[ -n "$p" ]] && kill -CONT $p; st=0; echo "$(date -Is) RESUME" >> $R; fi
  [[ $m -lt 2500 && -n "$p" ]] && { kill -TERM $p; echo "$(date -Is) LOWMEM $m MiB, stopped our engine to protect production" >> $R; }
  [[ -e $T/STOP && -n "$p" ]] && { kill -CONT $p; kill -TERM $p; echo "$(date -Is) STOP" >> $R; }
done ) & WD=$!
trap fin EXIT; trap 'exit 143' TERM INT HUP
echo "$TAG $(date -Iseconds)" >> $OF; log "START $1"
while IFS= read -r l <&3; do [[ -z "$l" ]] && continue; [[ -e STOP ]] && { log "STOP set"; break; }
  n=$(echo "$l" | $PY -c 'import json,sys;print(json.load(sys.stdin)["name"])'); [[ -e runs/$n/result.json ]] && { log "skip $n (done)"; continue; }
  mkdir -p runs/$n; for i in $(seq 30); do [[ $(cat /sys/bus/pci/devices/0000:01:00.0/hwmon/hwmon*/temp1_input) -le 60000 ]] && break; sleep 2; done
  $PY arm4.py "$l" 9>&- > runs/$n/out.txt 2>&1; log "$n rc=$? $(grep -E '^(ERROR|LINK)' runs/$n/out.txt | tr '\n' ' ')"
  sudo -n dmesg 2>/dev/null | grep -iE 'xid|nvidia_rs.*(error|fail|wedge)' | tail -3 > runs/$n/dmesg.txt
  grep -q "engine exited before READY\|died" runs/$n/out.txt && { F=$((${F:-0}+1)); [[ $F -ge 2 ]] && { log "two engine failures, stopping"; break; }; }
done 3< $1
exit 0
