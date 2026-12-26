#!/bin/bash
# 1080 Ti baselines on card 0, production up on card 1. At most 30 minutes. Run on the bench after stage.sh says STAGE_OK.
set -u
W=/home/dino/engines/strata-w0; O=$W/runs/1080ti; mkdir -p $O; cd $W
PY=/home/dino/engines/strata-venv/bin/python; OF=$HOME/GPU_OWNER; TAG="card 0: home3 strata baselines"
G=$(echo /home/dino/engines/strata-glimmer-pr/out-m44-pr1/*-cuda12)
h=$(TZ=America/Los_Angeles date +%H); [[ 10#$h -ge 10 && 10#$h -lt 16 ]] || { echo "outside 10:00-16:00 PT"; exit 1; }
[[ "$(head -1 $OF)" == "serving qwen4"* ]] || { echo "owner: $(cat $OF)"; exit 1; }
[[ $(grep -c . $OF) = 1 ]] || { echo "someone else has a line, waiting is right:"; cat $OF; exit 1; }
exec 9>$HOME/engines/card0.flock; flock -n 9 || { echo "card0 locked by another job"; exit 1; }
q(){ nvidia-smi -i 0 --query-gpu=$1 --format=csv,noheader,nounits; }
[[ "$(q name)" == *"1080 Ti"* && "$(q pci.bus_id)" == 00000000:01:00.0 ]] || { echo "card 0 is not the 1080 Ti"; exit 1; }
[[ $(q memory.used) -lt 200 ]] || { echo "card 0 busy: $(q memory.used) MiB"; exit 1; }
rm -f STOP q4/STOP; T0=$(date +%s); END=$((T0 + 1740)); echo $T0 > t0; R=$O/results.txt; : > $R
log(){ echo "$(date -Is) $*" | tee -a $R; }
ours(){ local d e; for d in /proc/[0-9]*; do e=$(readlink $d/exe 2>/dev/null); case "$e" in $W/q4/engine/strata*|$W/nemo/engine/strata*|$G/strata-glimmer) echo ${d#/proc/};; esac; done; }
fin(){ touch STOP q4/STOP; kill $WD $SM 2>/dev/null; p=$(ours); [[ -n "$p" ]] && { kill -CONT $p; kill -TERM $p; sleep 5; p=$(ours); [[ -n "$p" ]] && kill -KILL $p; }
  sleep 2; log "card0 MiB after: $(q memory.used)"; sed -i "/^$TAG/d" $OF; log "owner now: $(cat $OF)"; echo FINISHED >> $R; }
nvidia-smi --query-gpu=timestamp,index,temperature.gpu,clocks.gr,clocks.mem,power.draw,memory.used,utilization.gpu,pcie.link.gen.current,pcie.link.width.current --format=csv -l 2 > $O/gpu.csv 9>&- & SM=$!
( exec 9>&-; st=0; while sleep 2; do g=$(q temperature.gpu); m=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
  if [[ $g -ge 83 && $st = 0 ]]; then p=$(ours); [[ -n "$p" ]] && kill -STOP $p && st=1 && echo "$(date -Is) PAUSE temp=$g (timing of this run is void)" >> $R
  elif [[ $g -le 72 && $st = 1 ]]; then p=$(ours); [[ -n "$p" ]] && kill -CONT $p; st=0; echo "$(date -Is) RESUME" >> $R; fi
  if [[ $m -lt 2500 ]]; then p=$(ours); [[ -n "$p" ]] && kill -TERM $p && echo "$(date -Is) LOWMEM $m MiB, stopped our engine to protect production" >> $R; fi
  if [[ $(date +%s) -gt $((T0 + 1800)) ]]; then touch STOP q4/STOP; p=$(ours); [[ -n "$p" ]] && kill -CONT $p && kill -TERM $p; echo "$(date -Is) TIME LIMIT" >> $R; sleep 60; fi
done ) & WD=$!
trap fin EXIT; trap 'exit 143' TERM INT HUP
echo "$TAG $(date -Iseconds)" >> $OF; log "START $(cat $OF | tail -1)"
{ uname -r; cat /proc/driver/nvidia/version; q name,vbios_version,power.limit,memory.total,ecc.mode.current; free -m; } > $O/env.txt 2>&1
room(){ [[ -f STOP ]] && { log "STOP set, skip $2"; return 1; }; [[ $((END - $(date +%s))) -ge $1 ]] || { log "SKIP $2, not enough time left"; return 1; }
  for i in $(seq 20); do [[ $(q temperature.gpu) -le 62 ]] && break; sleep 3; done
  log "RUN $2 temp=$(q temperature.gpu) mem_avail=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)"; }
q4(){ Q4_DATA=/home/dino/engines/strata-data/$1 Q4_TAGS=$2 W0_BUDGET_S=1740 $PY q4_bench.py --run --out $O/$3 --deadline-file t0 9>&- >> $O/$3.log 2>&1; log "$3 rc=$? $(grep -h 'DECODE_DONE\|PREFILL_DONE\|ERROR' $O/$3.log | cut -c26-170 | tr '\n' ';')"; }
nemo(){ $PY nemo_bench.py --tag $1 --pack NemoChonk-Nano-95B-A7B-Compact.strata --out $O/nemo --ctx 131072 --nauta-text /home/dino/engines/strata-0236/harness/nauta_3000.txt --extra "--ram-gib 30.48 --prefix-cache 0" --stages nauta,depth,fill16k --nsamp 5 --ncx-env "$2" --ready-timeout 120 --gen-timeout 330 9>&- > $O/$1.log 2>&1; log "$1 rc=$? $(grep -hE '^(empty|depth|fill|ERROR)' $O/$1.log | cut -c1-140 | tr '\n' ';')"; }
mkdir -p $O/nemo $O/q4-iq4nl $O/q4-iq3xxs
room 200 q4-iq4nl-mtp   && q4 iqnl one-mtp q4-iq4nl
room 420 glimmer-iq2xs  && { GLIMMER_BIN=$G/strata-glimmer GLIMMER_WRAP=$W/glimmer-wrap.sh BENCH_NOTE="PR 11000 package on v0.2.44, kv fp16 chunk 256" $PY glimmer_bench.py --gpus 1 --ctx 32768 --deadline $END --out $O/glimmer 9>&- > $O/glimmer.log 2>&1; log "glimmer rc=$? $(grep -h 'WROTE\|DONE prefill\|ERROR' $O/glimmer.log | cut -c26-170 | tr '\n' ';')"; }
room 200 q4-iq3xxs-mtp  && q4 gsq-iq3xxs one-mtp q4-iq3xxs
room 370 nemo-default   && nemo nemo-default ""
room 370 nemo-dp4a      && nemo nemo-dp4a "NCX_TRUNK_DP=1 NCX_EXP_I8=2"
room 200 q4-iq4nl-nomtp && q4 iqnl one-nomtp q4-iq4nl
sudo -n dmesg 2>/dev/null | grep -iE 'xid' | tail -5 > $O/xid.txt
log "BODY DONE"
