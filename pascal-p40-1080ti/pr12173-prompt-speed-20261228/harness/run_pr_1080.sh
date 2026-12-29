#!/bin/bash
# Baselines on 41:00.0 (rmapi gpu1), production up on 0a:00.0. Made by mk.py from ../tr/run_tr.sh. At most 30 minutes. Run on the bench after stage.sh says STAGE_OK.
set -u
W=/home/dino/engines/strata-w0; O=$W/runs/pr12173-${CARD:?}-$(date +%H%M); mkdir -p $O; cd $W
PY=/home/dino/engines/strata-venv/bin/python; OF=$HOME/GPU_OWNER; TAG="41:00.0: home3 strata baselines"
G=$(echo /home/dino/engines/strata-glimmer-pr/out-m44-pr1/*-cuda12)
[[ "$(head -1 $OF)" == "free"* || "$(head -1 $OF)" == "serving qwen4"* ]] || { echo "owner: $(cat $OF)"; exit 1; }
[[ $(grep -c . $OF) = 1 ]] || { echo "someone else has a line, waiting is right:"; cat $OF; exit 1; }
exec 9>$HOME/engines/gpu2.flock; flock -n 9 || { echo "spare card locked by another job"; exit 1; }
exec 8>$HOME/engines/card0.flock; flock -n 8 || { echo "old card0 lock is held"; exit 1; }
S=/sys/bus/pci/devices/0000:41:00.0; P=/sys/bus/pci/devices/0000:0a:00.0; T4=/sys/bus/pci/devices/0000:41:00.0
PU=$(echo $P/hwmon/hwmon*/gpu_util_pct); [[ -r $PU && -d $(echo $S/hwmon/hwmon*) ]] || { echo "sensors not found"; exit 1; }
# nvidia-smi only through the launcher, with only the spare visible
q(){ sudo -n python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 2=/dev/nvidia-rs-rmapi-gpu2 --bdf 2=0000:41:00.0 --user 1000:1000 -- timeout 30 nvidia-smi --query-gpu=$1 --format=csv,noheader,nounits 8>&- 9>&- 2>/dev/null | tail -1; }
h(){ cat $1/hwmon/hwmon*/$2 2>/dev/null; }
temp(){ local t; t=$(h $S temp1_input); [[ "$t" =~ ^[0-9]+$ ]] && echo $((t/1000)) || echo NA; }
p40(){ [[ -z "$(h $T4 temp1_input)" ]] && echo closed || echo OPEN; }
[[ "$(q name)" == *"1080 Ti"* && "$(q pci.bus_id)" == 00000000:41:00.0 ]] || { echo "wrong card"; exit 1; }
[[ $(q memory.used) -lt 200 ]] || { echo "spare busy: $(q memory.used) MiB"; exit 1; }
rm -f STOP q4/STOP; T0=$(date +%s); END=$((T0 + 1740)); echo $T0 > t0; R=$O/results.txt; : > $R
log(){ echo "$(date -Is) $*" | tee -a $R; }
ours(){ local d e; for d in /proc/[0-9]*; do e=$(readlink $d/exe 2>/dev/null); case "$e" in $W/q4/engine/strata*|$W/nemo/engine/strata*|$G/strata-glimmer) echo ${d#/proc/};; esac; done; }
fin(){ touch STOP q4/STOP; kill $WD $SM $PB 2>/dev/null; p=$(ours); [[ -n "$p" ]] && { kill -CONT $p; kill -TERM $p; sleep 5; p=$(ours); [[ -n "$p" ]] && kill -KILL $p; }
  sleep 2; log "spare MiB after: $(q memory.used)"; sed -i "/^$TAG/d" $OF; log "owner now: $(cat $OF)"; echo FINISHED >> $R; }
( exec 8>&- 9>&-; echo "time,spare_temp,spare_gpc,spare_mem,spare_uW,spare_util,spare_link,spare_width,prod_temp,prod_util,prod_link,p40"
  while :; do echo "$(date +%T),$(temp),$(h $S gpc_clock_mhz),$(h $S mem_clock_mhz),$(h $S power1_average),$(h $S gpu_util_pct),$(cat $S/current_link_speed),$(cat $S/current_link_width),$(h $P temp1_input),$(h $P gpu_util_pct),$(cat $P/current_link_speed),$(p40)"; sleep 1; done ) > $O/gpu.csv & SM=$!
( exec 8>&- 9>&-; st=0; blind=0; while sleep 2; do g=$(temp)
  if [[ $g = NA ]]; then g=0; [[ -n "$(ours)" ]] && blind=$((blind+1)) || blind=0; else blind=0; fi
  if [[ $blind -ge 15 ]]; then p=$(ours); kill -TERM $p; blind=0; echo "$(date -Is) NO TEMPERATURE for 30 s, stopped our engine" >> $R; fi
  m=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
  pt=$(h $P temp1_input); [[ "$pt" =~ ^[0-9]+$ ]] && pt=$((pt/1000)) || pt=0
  if [[ $g -ge 80 || $pt -ge 83 ]]; then touch STOP q4/STOP; p=$(ours); [[ -n "$p" ]] && { kill -CONT $p; kill -TERM $p; }; echo "$(date -Is) TOO HOT p40=$g prod=$pt, stopped everything" >> $R; sleep 60; fi
  if [[ $m -lt 2500 ]]; then p=$(ours); [[ -n "$p" ]] && kill -TERM $p && echo "$(date -Is) LOWMEM $m MiB, stopped our engine to protect production" >> $R; fi
  if [[ $(date +%s) -gt $((T0 + 1800)) ]]; then touch STOP q4/STOP; p=$(ours); [[ -n "$p" ]] && kill -CONT $p && kill -TERM $p; echo "$(date -Is) TIME LIMIT" >> $R; sleep 60; fi
done ) & WD=$!
# Production first: both engines pin workers to cores 0-11, so freeze ours the moment production's card is busy.
RX="^($W/(q4|nemo)/engine/strata|$G/strata-glimmer)"
( exec 8>&- 9>&-; F=$PU; b=0; idle=0; while sleep 0.5; do read -r u < $F || u=0
  if [[ $u -gt 5 ]]; then idle=0; pkill -STOP -f "$RX"; [[ $b = 0 ]] && { b=1; echo "$(date +%T) PROD_BUSY" >> $O/prod.txt; }
  elif [[ $b = 1 ]]; then idle=$((idle+1)); t=$(temp); [[ $idle -ge 4 && ( $t = NA || $t -lt 75 ) ]] && { pkill -CONT -f "$RX"; sudo -n pkill -CONT -f "^sudo -n python3 [^ ]*rmapi_namespace_launcher.py .*strata-(w0|glimmer)"; b=0; echo "$(date +%T) PROD_IDLE" >> $O/prod.txt; }; fi
done ) & PB=$!
trap fin EXIT; trap 'exit 143' TERM INT HUP
echo "$TAG $(date -Iseconds)" >> $OF; log "ECC current/pending: $(q ecc.mode.current,ecc.mode.pending)"
log "START $(cat $OF | tail -1)"
{ uname -r; cat /proc/driver/nvidia/version; q name,vbios_version,power.limit,memory.total,ecc.mode.current; free -m; lscpu | grep -i numa; cat $S/numa_node $S/max_link_width $S/current_link_width $S/current_link_speed; sudo -n dmidecode -t memory | grep -i "speed" | sort | uniq -c; } > $O/env.txt 2>&1
pw(){ local i u; for i in $(seq 90); do read -r u < $PU; [[ $u -le 5 ]] && return; sleep 1; done; }
room(){ [[ "$2" =~ ^(${JOBS:-.*})$ ]] || return 1; [[ -f STOP ]] && { log "STOP set, skip $2"; return 1; }; [[ $((END - $(date +%s))) -ge $1 ]] || { log "SKIP $2, not enough time left"; return 1; }
  for i in $(seq 20); do t=$(temp); [[ $t = NA || $t -le 50 ]] && break; sleep 3; done
  pw; log "RUN $2 temp=$(temp) p40=$(p40) mem_avail=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)"; }
N=$HOME/work/pr12173; PK=$HOME/models/nemochonk-gsq-iq2xxs/pack.gguf; E=$W/nemo/engine; CARD=${CARD:?}; O2=$O; mkdir -p $O2/g
LA="sudo -n python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 2=/dev/nvidia-rs-rmapi-gpu2 --bdf 2=0000:41:00.0 --user 1000:1000 -- env LD_LIBRARY_PATH=$E"
r(){ # tag, seconds needed, engine, env, command and flags
  local tg=$1 n=$2 b=$3 v=$4; shift 4; room $n $tg || return; timeout $((n+60)) $LA $v $E/strata-nemochonk-$b "$@" --model $PK --ctx 32768 --ram-gib 30.48 8>&- 9>&- > $O2/$tg.out 2> $O2/$tg.log
  log "$tg rc=$? $(grep -hE '^\[bench\]' $O2/$tg.log | sed 's/\[bench\] //' | cut -c1-90 | tr '\n' ';')"; }
gold(){ r gold-$1 ${5:-150} $2 "$3" golden --prompts $N/golden.json --out $O2/g/$1 --max-prompts 99 $4; }
U="NCX_TRUNK_F32=0"; F="NCX_TRUNK_F32=1"
gold main-1 main "" "" && $PY $N/parity.py teach $O2/g/main-1 $N/golden.json; TD="--teacher-dir $O2/g/main-1"
gold pr-on pr "$F" "$TD"; gold pr-off pr "$U" "$TD"; gold main-t512 main "" "$TD --tmax 512"
for k in pr-off pr-on main-t512; do log "PARITY $($PY $N/parity.py cmp $O2/g/main-1 $O2/g/$k)"; done
for k in "main main" "on pr $F"; do set -- $k; r gen-$1 120 $2 "${3:-A=1}" gen --prompts $N/gen.json --max-prompts 9 --gen 128; done
b(){ r $1 $2 pr "$3" bench --prompts $N/bench.json --ids $4 --gen 128; }
b sp-off-1 300 "$U" 4096,16384; b sp-on-1 240 "$F" 4096,16384; b sp-on-2 120 "$F" 4096; b sp-off-2 150 "$U" 4096
sudo -n dmesg 2>/dev/null | grep -iE 'xid' | tail -5 > $O/xid.txt
log "BODY DONE"
