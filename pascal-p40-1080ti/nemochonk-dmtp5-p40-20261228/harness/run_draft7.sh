#!/bin/bash
# Baselines on 0b:00.0 (rmapi gpu1), production up on 0a:00.0. Made by mk.py from ../tr/run_tr.sh. At most 30 minutes. Run on the bench after stage.sh says STAGE_OK.
set -u
W=/home/dino/engines/strata-w0; O=$W/runs/p40-${VER:?set VER}-$(date +%H%M); mkdir -p $O; cd $W
PY=/home/dino/engines/strata-venv/bin/python; OF=$HOME/GPU_OWNER; TAG="0b:00.0: home3 strata baselines"
G=$(echo /home/dino/engines/strata-glimmer-pr/out-m44-pr1/*-cuda12)
[[ "$(head -1 $OF)" == "free"* || "$(head -1 $OF)" == "serving qwen4"* ]] || { echo "owner: $(cat $OF)"; exit 1; }
[[ $(grep -c . $OF) = 1 ]] || { echo "someone else has a line, waiting is right:"; cat $OF; exit 1; }
exec 9>$HOME/engines/gpu1.flock; flock -n 9 || { echo "spare card locked by another job"; exit 1; }
exec 8>$HOME/engines/card0.flock; flock -n 8 || { echo "old card0 lock is held"; exit 1; }
S=/sys/bus/pci/devices/0000:0b:00.0; P=/sys/bus/pci/devices/0000:0a:00.0; T4=/sys/bus/pci/devices/0000:0b:00.0
PU=$(echo $P/hwmon/hwmon*/gpu_util_pct); [[ -r $PU && -d $(echo $S/hwmon/hwmon*) ]] || { echo "sensors not found"; exit 1; }
# nvidia-smi only through the launcher, with only the spare visible
q(){ sudo -n python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 1=0000:0b:00.0 --user 1000:1000 -- timeout 30 nvidia-smi --query-gpu=$1 --format=csv,noheader,nounits 8>&- 9>&- 2>/dev/null | tail -1; }
h(){ cat $1/hwmon/hwmon*/$2 2>/dev/null; }
temp(){ local t; t=$(h $S temp1_input); [[ "$t" =~ ^[0-9]+$ ]] && echo $((t/1000)) || echo NA; }
p40(){ [[ -z "$(h $T4 temp1_input)" ]] && echo closed || echo OPEN; }
[[ "$(q name)" == *"P40"* && "$(q pci.bus_id)" == 00000000:0B:00.0 ]] || { echo "wrong card"; exit 1; }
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
D5=/home/dino/models/nemochonk-strata-0236/NemoChonk-Nano-95B-A7B-DMTP5.strata; [[ -f $D5 ]] || { log "no DMTP5 file"; exit 1; }
mkdir -p $O/nemo
d(){ # tag, extra engine flags, extra env
  room 150 $1 || return; $PY nemo_bench_one.py --tag $1 --bin $X --pack NemoChonk-Nano-95B-A7B-Compact.strata --out $O/nemo --ctx 131072 --extra "--ram-gib 30.48 --prefix-cache 0 $2" --stages chat5 --ncx-env "$3" --ready-timeout 120 --gen-timeout 120 8>&- 9>&- > $O/$1.log 2>&1
  log "$1 rc=$? $(grep -hE '^(chat5|ERROR)' $O/$1.log | cut -c7-90 | tr '\n' ';') | $(grep -hiE 'DMTP-5|speculative decode' $O/nemo/$1.engine.log | cut -c1-150 | tr '\n' ';')"; }
T="NCX_TRUNK_DP=1 NCX_EXP_I8=2"; M="NCX_SPEC_MTP=1"
# second trace asked for on #12112: MarrasFederico's build b89e65824, warm-up plus bicycle only
export ONLY=bicycle; X=$W/nemo/engine/strata-nemochonk-lookup; [[ -x $X ]] || { log "no lookup engine"; exit 1; }
C="NCX_SPEC_MTP=0 NCX_SPEC_DEBUG=1"
# third ask on #12112: same build b89e65824, baseline, no drafts from 11 on, only the draft at 11
d l-off  "--dmtp5 $D5 --spec 0" "$T $C"
d l-11-0 "--dmtp5 $D5 --spec 1" "$T $C NCX_SPEC_DEBUG_LOOKUP=11:0"
d l-11-1 "--dmtp5 $D5 --spec 1" "$T $C NCX_SPEC_DEBUG_LOOKUP=11:1"
sudo -n dmesg 2>/dev/null | grep -iE 'xid' | tail -5 > $O/xid.txt
log "BODY DONE"
