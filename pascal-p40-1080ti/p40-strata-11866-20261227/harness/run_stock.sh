#!/bin/bash
# Same P40 Qwen4 test as runs/p40-v335, on NVIDIA's own driver 580.178.04. Loads and unloads no modules.
# usage: bash run_stock.sh   (DRY=1 with NVSMI=<fake> tests the stops only)
set -u
W=/home/dino/engines/strata-w0; KIT=${KIT:-iq4nl}; O=$W/runs/p40-stock-$KIT-$(date +%m%d-%H%M)${DRY:+-dry}; cd $W; OF=$HOME/GPU_OWNER; TAG="0b:00.0: home3 stock P40 test"
PY=/home/dino/engines/strata-venv/bin/python; export NVSMI=${NVSMI:-/usr/bin/nvidia-smi}; B=0000:0B:00.0
die(){ echo "NOT STARTED: $*"; exit 1; }
if [[ -z "${DRY:-}" ]]; then
  # the guard: plain nvidia-smi must never run on nvdriver
  grep -q '^nvidia_rs' /proc/modules && die "nvdriver is still loaded"
  grep -q '^nvidia ' /proc/modules || die "stock nvidia module is not loaded"
  grep -q '^nvidia_uvm ' /proc/modules || die "nvidia_uvm is not loaded (CUDA needs it)"
  [[ -e /dev/nvidiactl && -e /dev/nvidia-uvm ]] || die "device files missing: need /dev/nvidiactl and /dev/nvidia-uvm"
fi
grep -q '^serving' $OF && die "production is up"
[[ -e $O ]] && die "$O exists already"
q(){ timeout 30 $NVSMI -i $B --query-gpu=$1 --format=csv,noheader,nounits | tail -1; }
[[ "$(q name)" == *P40* ]] || die "0b is not the P40"
[[ $(q memory.used) -lt 300 ]] || die "P40 memory in use: $(q memory.used) MiB"
export P40_UUID=$(q uuid); [[ "$P40_UUID" == GPU-* ]] || die "no UUID"
export P40_IDX=$(q index); [[ "$P40_IDX" =~ ^[0-9]$ ]] || die "no index"
mkdir -p $O/q4-iq4nl; rm -f STOP q4/STOP; T0=$(date +%s); echo $T0 > t0; R=$O/results.txt
log(){ echo "$(date -Is) $*" | tee -a $R; }
ours(){ local d e; for d in /proc/[0-9]*; do e=$(readlink $d/exe 2>/dev/null); case "$e" in $W/q4/engine/strata*) echo ${d#/proc/};; esac; done; }
halt(){ touch q4/STOP; local p; p=$(ours); [[ -n "$p" ]] && kill -TERM $p; echo "$(date -Is) $*" >> $R; }
fin(){ touch q4/STOP; p=$(ours); [[ -n "$p" ]] && { kill -TERM $p; sleep 4; p=$(ours); [[ -n "$p" ]] && kill -KILL $p; }
  kill $WD $SM 2>/dev/null; sleep 1; sed -i "/^$TAG/d" $OF; log "P40 MiB after: $(q memory.used); owner now: $(cat $OF)"; echo FINISHED >> $R; }
echo "$TAG $(date -Is)" >> $OF
F=timestamp,temperature.gpu,clocks.current.graphics,clocks.current.memory,power.draw,utilization.gpu,pstate,pcie.link.gen.current,pcie.link.width.current,clocks_throttle_reasons.active
echo $F > $O/gpu.csv; $NVSMI -i $B --query-gpu=$F --format=csv,noheader,nounits -l 1 >> $O/gpu.csv 2>&1 & SM=$!
( bad=0; while sleep 1; do t=$(tail -1 $O/gpu.csv | cut -d, -f2 | tr -d ' '); age=$(( $(date +%s) - $(stat -c %Y $O/gpu.csv) ))
  if [[ "$t" =~ ^[0-9]+$ && $age -lt 5 ]]; then bad=0; [[ $t -ge 80 ]] && { halt "TOO HOT $t C, stopped"; sleep 30; }; else bad=$((bad+1)); [[ $bad -ge 10 ]] && { halt "NO TEMPERATURE for 10 s, stopped"; sleep 30; }; fi
  [[ $(date +%s) -gt $((T0+600)) ]] && { halt "TIME LIMIT 10 min"; sleep 30; }; done ) & WD=$!
trap fin EXIT; trap 'exit 143' TERM INT HUP
{ uname -r; cat /proc/driver/nvidia/version; q name,vbios_version,driver_version,power.limit,memory.total,ecc.mode.current,ecc.mode.pending,clocks.max.graphics,clocks.max.memory; free -m; } > $O/env.txt 2>&1
log "START driver $(q driver_version) ECC current/pending $(q ecc.mode.current,ecc.mode.pending) memory $(q memory.total) MiB"
if [[ -n "${DRY:-}" ]]; then cp /usr/bin/sleep q4/engine/strata-dry; q4/engine/strata-dry 60; log "dry engine ended rc=$?"; rm -f q4/engine/strata-dry
else
  # KIT=bal: the #11866 test with the reporter's pack and flags, stops after the short replies
  D=iqnl; G=one-mtp; X=; B2=560; [[ $KIT = bal ]] && { D=balanced-v3; G=one-nomtp; B2=330; X="--ple-gguf $HOME/models/qwen4-balanced-v3/Qwen4-35B-A3B-PLE-Q8_0.gguf --kv-grow --prefill 4096 --ple-io direct --vision --conversation-cache-mib 4096"; }
  Q4_EXTRA="$X" Q4_DATA=/home/dino/engines/strata-data/$D Q4_TAGS=$G W0_BUDGET_S=$B2 $PY q4_bench_stock.py --run --out $O/q4-iq4nl --deadline-file t0 >> $O/q4-iq4nl.log 2>&1; log "rc=$? $(grep -h 'DECODE_DONE\|PREFILL_DONE\|ERROR' $O/q4-iq4nl.log | cut -c26-170 | tr '\n' ';')"; fi
grep -hE "verify: captured|window warm-up|never rang|fatal" $O/q4-iq4nl/*.engine.log 2>/dev/null | cut -c1-200 | tee -a $R
sudo -n dmesg | grep -iE 'xid' | tail -5 > $O/xid.txt
