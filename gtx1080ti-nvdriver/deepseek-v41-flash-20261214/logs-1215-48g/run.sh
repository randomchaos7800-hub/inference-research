#!/bin/bash
# Test 1: Strata DSV41, __ldg binary vs __ldg + -Xptxas -dlcm=ca binary. 48 GB RAM baseline for the 64 GB rerun.
# Per binary: 1017 Coder (warm profile) | 1214 no DSpark cold (no expert-profile.bin) | 1214 warm | 1214 + DSpark warm.
# Both binaries start from the same expert-profile snapshots; the packs' original profiles are restored at the end.
set -u
R=~/engines/bench-queue-1215/t1-deepseek; mkdir -p $R/logs $R/profiles
W=~/engines/strata-dsv41
declare -A BIN=([ldg]=$W/build-dsv41-sm61/strata-dsv41 [dlcm]=$W/build-dsv41-sm61-dlcm/strata-dsv41)
P17=$W/pack-coder; P14=$W/pack-1214
PY=$HOME/engines/strata-venv/bin/python
CU="$HOME/cuda-12.9/targets/x86_64-linux/lib:$HOME/cuda-12.9/lib64"
LNCH="python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 1=0000:02:00.0"
SX="--cpu-threads 7 --ssd-cache 34"
ts() { date +%H:%M:%S; }
state_dump() {
  { echo "== $(date) state after timeout in $1"; ps -eo pid,stat,etime,comm,args | awk '$4 ~ /strata|llama|python/'
    lsmod | awk '$1 ~ /nvidia/'; sudo dmesg | tail -40; free -g; } >> $R/logs/wedge-state.log 2>&1
}
[ -x ${BIN[dlcm]} ] || { echo "dlcm binary missing"; exit 1; }
sha256sum ${BIN[ldg]} ${BIN[dlcm]} > $R/binaries.sha256
# snapshots (taken once; reused tonight)
[ -f $R/profiles/coder.expert-profile.bin ] || cp -p $P17/expert-profile.bin $R/profiles/coder.expert-profile.bin
[ -f $R/profiles/1214.expert-profile.bin ] || cp -p $P14/expert-profile.bin $R/profiles/1214.expert-profile.bin

bench-gpu take claude "test1 strata dsv41 ldg vs dlcm" || exit 1
trap 'cp -p $R/profiles/coder.expert-profile.bin $P17/expert-profile.bin; cp -p $R/profiles/1214.expert-profile.bin $P14/expert-profile.bin; bench-gpu free --resume' EXIT
echo "== $(ts) start"; free -g | tee $R/free-start.txt

run() {   # label binary pack extra
  local lab=$1 b=$2 p=$3 x=$4
  echo "== $(ts) $lab"; free -g | sed -n 2p | sed 's/^/   before /'
  cd $W && sudo env LD_LIBRARY_PATH=$CU EXTRA="$SX $x" $LNCH --user 1000:1000 -- timeout 1500 $PY speed.py $b $p 0,1 > $R/logs/$lab.log 2>&1
  local rc=$?; [ $rc = 124 ] && state_dump "$lab"
  grep -E "^(prompt tokens|wall s|prompt:|decode:|dspark:|store:|ds4: RAM store:)" $R/logs/$lab.log | cut -c1-300 | sed 's/^/   /'
  free -g | sed -n 2p | sed 's/^/   after  /'; echo "   rc $rc"
}
for v in ldg dlcm; do
  cp -p $R/profiles/coder.expert-profile.bin $P17/expert-profile.bin
  run $v-1017 ${BIN[$v]} $P17 ""
  rm -f $P14/expert-profile.bin
  run $v-1214-cold ${BIN[$v]} $P14 ""
  run $v-1214-warm ${BIN[$v]} $P14 ""
  run $v-1214-dspark ${BIN[$v]} $P14 "--dspark on"
done
echo "== $(ts) done"; free -g | sed -n 2p
