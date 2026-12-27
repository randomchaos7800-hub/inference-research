#!/bin/bash
# Two-card window: win2.sh plan3.jsonl. Production is DOWN while this runs and is brought back however it ends.
# Only start it when home 1 calls the window. "touch STOP" ends it early.
set -u
T=$HOME/engines/strata-t26; cd $T; mkdir -p runs; PY=$HOME/engines/strata-venv/bin/python; R=$T/window.log; LIMIT=${2:-7200}
export PATH=$HOME/bin:/usr/local/bin:$PATH
log(){ echo "$(date -Is) $*" | tee -a $R; }
hw(){ echo /sys/bus/pci/devices/0000:$1:00.0/hwmon/hwmon*/temp1_input; }
temp(){ local a b; a=$(cat $(hw 01)) || return 1; b=$(cat $(hw 02)) || return 1; echo $(( (a>b?a:b)/1000 )); }
o=$(/usr/local/bin/gpu-owner-ctl status); [[ $(grep -c . $HOME/GPU_OWNER) -le 1 && ( "$o" == free* || "$o" == "serving qwen4"* ) ]] || { log "REFUSED owner: $(tr '\n' ';' < $HOME/GPU_OWNER)"; exit 1; }
[[ -e STOP ]] && { log "REFUSED: STOP file is present"; exit 1; }
[[ -e $HOME/.local/state/qwen4-play.disabled ]] || { log "REFUSED qwen4-play is enabled"; exit 1; }
[[ -e nemo/pr11172/DO_NOT_USE_rebuild_first || ! -x nemo/pr11172/ncx ]] && { log "REFUSED pr11172 build not clean"; exit 1; }
temp >/dev/null || { log "REFUSED temperature sensors not readable"; exit 1; }
exec 9>$HOME/engines/card0.flock; flock -n 9 || { log "REFUSED card0 locked"; exit 1; }
ours(){ local d e; for d in /proc/[0-9]*; do e=$(readlink $d/exe 2>/dev/null); case "$e" in $T/nemo/*/ncx|$T/nemo/*/ncx_cpu_expert_test|$T/glim/*/strata-glimmer) echo ${d#/proc/};; esac; done; }
stopours(){ local p=$(ours); [[ -n "$p" ]] && { kill -CONT $p; kill -TERM $p; sleep 5; p=$(ours); [[ -n "$p" ]] && kill -KILL $p; }; sleep 2; }
BAD=""; WD=""
fin(){ trap - EXIT; trap '' TERM INT HUP; [[ -n "$WD" ]] && kill $WD 2>/dev/null; stopours
  if [[ -n "$BAD" ]]; then log "BROKEN $BAD, production NOT restarted, home 1 must look"; bench-gpu free 9>&- >> $R 2>&1; echo "BROKEN $BAD" >> $HOME/GPU_OWNER; exit 2; fi
  bench-gpu free --resume 9>&- >> $R 2>&1; log "END production rc=$? owner: $(cat $HOME/GPU_OWNER)"; }
trap fin EXIT; trap 'exit 143' TERM INT HUP
T0=$(date +%s); log "START $1 link: $(cat /sys/bus/pci/devices/0000:0{1,2}:00.0/current_link_speed | tr '\n' ' ')"
bench-gpu take home3-strata "two-card PR tests" 9>&- >> $R 2>&1 || { log "take failed"; exit 1; }
sleep 3; for c in 0 1; do m=$(nvidia-smi -i $c --query-gpu=memory.used --format=csv,noheader,nounits); [[ "$m" =~ ^[0-9]+$ && $m -lt 200 ]] || { log "card $c not empty: $m"; exit 1; }; done
( exec 9>&-; st=0; while sleep 2; do g=$(temp) || g=99; m=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo); p=$(ours)
  if [[ $g -ge 83 && $st = 0 && -n "$p" ]]; then kill -STOP $p; st=1; echo "$(date -Is) PAUSE temp=$g (this arm's timing is void)" >> $R
  elif [[ $g -le 72 && $st = 1 ]]; then [[ -n "$p" ]] && kill -CONT $p; st=0; echo "$(date -Is) RESUME" >> $R; fi
  [[ $m -lt 1500 && -n "$p" ]] && { kill -TERM $p; echo "$(date -Is) LOWMEM $m MiB" >> $R; }
  [[ -e $T/STOP && -n "$p" ]] && { kill -CONT $p; kill -TERM $p; echo "$(date -Is) STOP" >> $R; }
done ) & WD=$!
xid(){ sudo -n dmesg 2>/dev/null | grep -ciE 'xid'; }; X0=$(xid); declare -A F
while IFS= read -r l <&3; do [[ -z "$l" ]] && continue; [[ -e STOP ]] && { log "STOP set"; break; }
  [[ $(( $(date +%s) - T0 )) -gt $LIMIT ]] && { log "TIME LIMIT, the rest was not run"; break; }
  n=$(echo "$l" | $PY -c 'import json,sys;print(json.load(sys.stdin)["name"])'); g=$(echo $n | cut -d- -f2)
  [[ -e runs/$n/result.json ]] && { log "skip $n (done)"; continue; }; [[ ${F[$g]:-0} -ge 2 ]] && { log "skip $n, two failures in #$g"; continue; }
  mkdir -p runs/$n; for i in $(seq 30); do [[ $(temp) -le 60 ]] && break; sleep 2; done
  timeout -k 10 900 $PY arm3.py "$l" 9>&- > runs/$n/out.txt 2>&1; rc=$?; log "$n rc=$rc $(grep -E '^(ERROR|LINK)' runs/$n/out.txt | tr '\n' ' ')"; stopours
  sudo -n dmesg 2>/dev/null | grep -iE 'xid|nvidia_rs.*(error|fail|wedge)' | tail -3 > runs/$n/dmesg.txt
  [[ $rc != 0 ]] && F[$g]=$(( ${F[$g]:-0} + 1 ))
  [[ $(xid) -gt $X0 ]] && { log "NEW XID after $n: $(tail -1 runs/$n/dmesg.txt)"; BAD="Xid after $n"; break; }
  timeout 20 nvidia-smi --query-gpu=memory.used --format=csv,noheader >/dev/null || { BAD="nvidia-smi hung after $n"; break; }
done 3< $1
exit 0
