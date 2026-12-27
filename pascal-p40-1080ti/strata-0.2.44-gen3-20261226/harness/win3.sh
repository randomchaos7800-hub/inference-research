#!/bin/bash
# Qwen4 IQ4_NL + MTP with production DOWN (approved by home 1, 12-26). $1 = PID of the job to wait for.
# Replies only (no long prompts). Hard stop 7 min after the take. Production is brought back however this ends.
set -u
while kill -0 $1 2>/dev/null; do sleep 2; done; sleep 4
W=$HOME/engines/strata-w0; O=$W/runs/alone; mkdir -p $O; cd $W; PY=$HOME/engines/strata-venv/bin/python; R=$O/results.txt; export PATH=$HOME/bin:/usr/local/bin:$PATH
log(){ echo "$(date -Is) $*" | tee -a $R; }
temp(){ local a b; a=$(cat /sys/bus/pci/devices/0000:01:00.0/hwmon/hwmon*/temp1_input) || return 1; b=$(cat /sys/bus/pci/devices/0000:02:00.0/hwmon/hwmon*/temp1_input) || return 1; echo $(( (a>b?a:b)/1000 )); }
[[ "$(head -1 $HOME/GPU_OWNER)" == "serving qwen4"* && $(grep -c . $HOME/GPU_OWNER) = 1 ]] || { log "REFUSED owner: $(tr '\n' ';' < $HOME/GPU_OWNER)"; exit 1; }
[[ -e $HOME/engines/strata-t26/STOP ]] && { log "REFUSED: STOP file is present"; exit 1; }
temp >/dev/null || { log "REFUSED no temperature sensors"; exit 1; }
exec 9>$HOME/engines/card0.flock; flock -n 9 || { log "REFUSED card0 locked"; exit 1; }
for b in q4 q4old; do sed -e 's/for name, ntok, need in (("p4k".*:$/for name, ntok, need in ():/' -e "s#^BASE = .*#BASE = \"$W/$b\"#" q4_bench.py > alone_${b}_c0.py
  sed -e 's#"--gpu-node", "0=/dev/nvidia-rs-rmapi-gpu0", "--bdf", "0=0000:01:00.0",#&"--gpu-node", "1=/dev/nvidia-rs-rmapi-gpu1", "--bdf", "1=0000:02:00.0",#' -e 's/"--gpu", "0"/"--gpu", "1"/' alone_${b}_c0.py > alone_${b}_c1.py; done
[[ $(grep -c 'need in ():' alone_q4_c0.py) = 1 && $(grep -c '"--gpu", "1", "--mtp"' alone_q4old_c1.py) -ge 1 && $(grep -c 'rmapi-gpu1' alone_q4old_c1.py) = 1 ]] || { log "REFUSED script edit failed"; exit 1; }
ours(){ local d e; for d in /proc/[0-9]*; do e=$(readlink $d/exe 2>/dev/null); case "$e" in $W/q4/engine/strata*|$HOME/engines/strata-0237/engine/strata*) echo ${d#/proc/};; esac; done; }
stopours(){ local p=$(ours); [[ -n "$p" ]] && { kill -CONT $p; kill -TERM $p; sleep 4; p=$(ours); [[ -n "$p" ]] && kill -KILL $p; }; }
xid(){ sudo -n dmesg 2>/dev/null | grep -ciE 'xid'; }; X0=$(xid); BAD=""; WD=""; SM=""
fin(){ trap - EXIT; trap '' TERM INT HUP; touch q4/STOP q4old/STOP; kill $WD $SM 2>/dev/null; stopours; sleep 1
  if [[ -n "$BAD" ]]; then log "BROKEN $BAD, production NOT restarted"; bench-gpu free 9>&- >> $R 2>&1; echo "BROKEN $BAD" >> $HOME/GPU_OWNER; exit 2; fi
  bench-gpu free --resume 9>&- >> $R 2>&1; log "END production rc=$? owner: $(cat $HOME/GPU_OWNER)"; }
trap fin EXIT; trap 'exit 143' TERM INT HUP
rm -f STOP q4/STOP q4old/STOP; T0=$(date +%s); echo $T0 > t0alone; log "TAKE link: $(cat /sys/bus/pci/devices/0000:0{1,2}:00.0/current_link_speed | tr '\n' ' ')"
bench-gpu take home3-strata "Qwen4 alone, 8 min" 9>&- >> $R 2>&1 || { log "take failed"; exit 1; }
sleep 2; for c in 0 1; do m=$(nvidia-smi -i $c --query-gpu=memory.used --format=csv,noheader,nounits); [[ "$m" =~ ^[0-9]+$ && $m -lt 200 ]] || { log "card $c not empty: $m"; exit 1; }; done
( exec 9>&-; st=0; while sleep 2; do g=$(temp) || g=99; p=$(ours)
  if [[ $g -ge 83 && $st = 0 && -n "$p" ]]; then kill -STOP $p; st=1; echo "$(date -Is) PAUSE temp=$g (void)" >> $R
  elif [[ $g -le 72 && $st = 1 ]]; then [[ -n "$p" ]] && kill -CONT $p; st=0; echo "$(date -Is) RESUME" >> $R; fi
  [[ $(( $(date +%s) - T0 )) -gt 420 || -e $HOME/engines/strata-t26/STOP ]] && { touch q4/STOP q4old/STOP; [[ -n "$p" ]] && { kill -CONT $p; kill -TERM $p; }; echo "$(date -Is) TIME LIMIT or STOP" >> $R; sleep 30; }
done ) & WD=$!
nvidia-smi --query-gpu=timestamp,index,temperature.gpu,clocks.gr,memory.used,utilization.gpu,pcie.link.gen.current --format=csv -l 2 > $O/gpu.csv 9>&- & SM=$!
n=0; for a in "q4old c0" "q4old c1" "q4 c0" "q4old c1" "q4old c0"; do set -- $a; n=$((n+1)); N=$n-$1-$2
  [[ $(( $(date +%s) - T0 )) -gt 360 ]] && { log "SKIP $N, not enough time"; continue; }
  for i in $(seq 8); do [[ $(temp) -le 62 ]] && break; sleep 2; done; mkdir -p $O/$N
  Q4_DATA=$HOME/engines/strata-data/iqnl Q4_TAGS=one-mtp W0_BUDGET_S=480 $PY alone_$1_$2.py --run --out $O/$N --deadline-file t0alone 9>&- > $O/$N.log 2>&1; log "$N rc=$? $(grep -h 'DECODE_DONE\|ERROR' $O/$N.log | cut -c26-170 | tr '\n' ';')"; stopours
  [[ $(xid) -gt $X0 ]] && { BAD="Xid after $N"; break; }
  timeout 20 nvidia-smi --query-gpu=memory.used --format=csv,noheader >/dev/null || { BAD="nvidia-smi hung after $N"; break; }
done
exit 0
