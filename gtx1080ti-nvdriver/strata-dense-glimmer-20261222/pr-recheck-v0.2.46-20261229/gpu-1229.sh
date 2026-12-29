#!/bin/bash
# PRs #11000 / #11018 on current main: unit tests and one Glimmer reply on 41:00.0 only. Production stays up. At most 15 min.
set -u
B=$HOME/work/pr1229; O=$B/gpu-$(date +%H%M); mkdir -p $O; cd $B; OF=$HOME/GPU_OWNER; TAG="also 41:00.0: home3 strata PR tests"
[[ "$(head -1 $OF)" == "serving qwen4"* ]] || { echo "owner: $(cat $OF)"; exit 1; }
grep -q '41:00' $OF && { echo "41 already claimed"; cat $OF; exit 1; }
exec 9>$HOME/engines/gpu2.flock; flock -n 9 || { echo "card 41 locked"; exit 1; }
L="sudo -n python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 2=/dev/nvidia-rs-rmapi-gpu2 --bdf 2=0000:41:00.0 --user 1000:1000 --"
S=/sys/bus/pci/devices/0000:41:00.0; P=/sys/bus/pci/devices/0000:0a:00.0
q(){ $L timeout 30 nvidia-smi --query-gpu=$1 --format=csv,noheader,nounits 9>&- 2>/dev/null | tail -1; }
[[ "$(q name)" == *"1080 Ti"* && "$(q pci.bus_id)" == 00000000:41:00.0 ]] || { echo "wrong card: $(q name) $(q pci.bus_id)"; exit 1; }
m=$(q memory.used); [[ $m -lt 200 ]] || { echo "41 busy: $m MiB"; exit 1; }
NEW=$(echo $B/out-new/*-cuda12); OLD=$(echo $B/out-old/*-cuda12); CL=$HOME/cuda-12.9/targets/x86_64-linux/lib; M=$B/Muse-Glimmer-1.5-30B-GSQ-RCO-IQ2_XS.gguf
for f in b-ut-ut/glimmer_unit_tests b-ut-main/glimmer_unit_tests $NEW/strata-glimmer $OLD/strata-glimmer; do [[ -x $f ]] || { echo "missing $f"; exit 1; }; done
R=$O/results.txt; log(){ echo "$(date -Is) $*" | tee -a $R; }
ours(){ pgrep -f "^($B/b-ut|$B/out-)"; }
fin(){ kill $WD 2>/dev/null; p=$(ours); [[ -n "$p" ]] && kill -TERM $p; sleep 2; sed -i "/^$TAG/d" $OF; log "after: $(q memory.used) MiB; owner: $(tr '\n' '|' < $OF)"; echo FINISHED >> $R; }
T0=$(date +%s)
( exec 9>&-; while sleep 1; do t=$(cat $S/hwmon/hwmon*/temp1_input 2>/dev/null); u=$(cat $P/hwmon/hwmon*/gpu_util_pct 2>/dev/null); a=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo); echo "$(date +%T),$t,$u,$a" >> $O/watch.csv
  [[ "$t" =~ ^[0-9]+$ && $t -ge 80000 || $a -lt 2500 || $(date +%s) -gt $((T0+900)) ]] && { p=$(ours); [[ -n "$p" ]] && kill -TERM $p; echo "$(date -Is) STOPPED ours: temp=$t mem=$a" >> $R; sleep 20; }; done ) & WD=$!
trap fin EXIT; trap 'exit 143' TERM INT HUP
echo "$TAG $(date -Iseconds)" >> $OF; log "START: $(tr '\n' '|' < $OF)"
{ date -Is; uname -r; cat /proc/driver/nvidia/version 2>/dev/null; q name,vbios_version,memory.total; sha256sum b-ut-*/glimmer_unit_tests $NEW/strata-glimmer $OLD/strata-glimmer; cat r/sha.txt; } > $O/env.txt 2>&1
r(){ n=$1; lib=$2; e=$3; shift 3; echo "$e $*" > $O/$n.cmd
  $L env -u GGML_CUDA_P2P LD_LIBRARY_PATH=$lib $e nice -n 10 timeout 240 "$@" > $O/$n.out 2> $O/$n.err 9>&-; rc=$?
  log "$n rc=$rc pass=$(grep -ahc '\[PASS\]' $O/$n.out $O/$n.err | paste -sd+ | bc) skip=$(grep -ahc '\[SKIP\]' $O/$n.out $O/$n.err | paste -sd+ | bc) $(grep -ahE 'tok_s=|TESTS PASSED|FAIL|generated=' $O/$n.out $O/$n.err | tail -1 | cut -c1-240)"; }
r ut-main $CL A=1 $B/b-ut-main/glimmer_unit_tests
r ut-pr $CL A=1 $B/b-ut-ut/glimmer_unit_tests
r ut-pr-dp4a0 $CL GLIMMER_SM61_DP4A=0 $B/b-ut-ut/glimmer_unit_tests
r pkg-old-1tok $OLD A=1 $OLD/strata-glimmer --model $M --ctx 4096 --max-tokens 1 --ids 200000 --no-tc16
r pkg-new-1tok $NEW A=1 $NEW/strata-glimmer --model $M --ctx 4096 --max-tokens 1 --ids 200000 --no-tc16
r pkg-new-256 $NEW A=1 $NEW/strata-glimmer --model $M --ctx 32768 --max-tokens 256 --temp 0 --ids $B/d0.ids
sudo -n dmesg | grep -iE 'xid|rmapi.*(error|timeout)' | tail -5 > $O/dmesg.txt; log "xid lines: $(wc -l < $O/dmesg.txt)"
for p in 8040 8041; do log "$p $(curl -s -m 5 -o /dev/null -w '%{http_code}' http://BENCH:$p/health)"; done
