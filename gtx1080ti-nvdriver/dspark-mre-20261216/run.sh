#!/bin/bash
# DSpark-MRE (MicaQuant, IQ2_XXS) vs official DSpark (Q8_0) vs no drafter, DeepSeek-V4.1-Flash-1214 pruned-192, Strata dsv41 __ldg build.
# Protocol = 12-15 64 GB run.sh: same launcher, --cpu-threads 7 --ssd-cache 48, same 389-token prompt, 200 greedy tokens.
# One warm-up run, then A B C x3. Every run starts from the same expert-profile snapshot (the 12-15 one).
# A = pack-1214 --dspark none | B = pack-1214 --dspark on (official Q8_0) | C = pack-1214-mre --dspark on (MRE IQ2_XXS).
# pack-1214-mre = pack-1214's command with only --dspark-gguf changed (pack-1214-mre.cmd).
set -u
R=~/engines/dspark-mre-1216; mkdir -p $R/logs $R/ids
W=~/engines/strata-dsv41
B=$W/build-dsv41-sm61/strata-dsv41
P14=$W/pack-1214; PM=$W/pack-1214-mre
SNAP=$R/1214.expert-profile.bin      # copy of ~/engines/bench-queue-1215-64g/t1-deepseek/profiles/1214.expert-profile.bin
PY=$HOME/engines/strata-venv/bin/python
CU="$HOME/cuda-12.9/targets/x86_64-linux/lib:$HOME/cuda-12.9/lib64"
LNCH="python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 1=0000:02:00.0"
SX="--cpu-threads 7 --ssd-cache 48"
ts() { date +%H:%M:%S; }
state_dump() {
  { echo "== $(date) state after timeout in $1"; ps -eo pid,stat,etime,comm,args | awk '$4 ~ /strata|llama|python/'
    lsmod | awk '$1 ~ /nvidia/'; sudo dmesg | tail -40; free -g; } >> $R/logs/wedge-state.log 2>&1
}
[ -f $SNAP ] || cp -p ~/engines/bench-queue-1215-64g/t1-deepseek/profiles/1214.expert-profile.bin $SNAP
CORR0=$(sudo -n btrfs device stats / | awk '/corruption/{print $2}'); CSUM0=$(sudo -n dmesg | grep -c "csum failed")
echo "baseline corr=$CORR0 csum=$CSUM0" | tee $R/csum-baseline.txt

bench-gpu take home1 "DSpark-MRE test" || exit 1
trap 'cp -p $SNAP $P14/expert-profile.bin; rm -f $PM/expert-profile.bin; kill $FP 2>/dev/null; bench-gpu free --resume; echo "== $(ts) trap: profile restored, GPU freed"' EXIT
( while sleep 20; do echo "$(date +%T) $(free -g | sed -n 2p)"; done ) >> $R/free-during.log 2>&1 & FP=$!
echo "== $(ts) start"; free -g | tee $R/free-start.txt

run() {   # label pack extra
  local lab=$1 p=$2 x=$3
  cp -p $SNAP $p/expert-profile.bin
  echo "== $(ts) $lab"; free -g | sed -n 2p | sed 's/^/   before /'
  cd $W && sudo env LD_LIBRARY_PATH=$CU EXTRA="$SX $x" IDS_OUT=$R/ids/$lab.ids $LNCH --user 1000:1000 -- timeout 1500 $PY $R/speed-ids.py $B $p 0,1 > $R/logs/$lab.log 2>&1
  local rc=$?; [ $rc = 124 ] && state_dump "$lab"
  grep -E "^(prompt tokens|wall s|prompt:|decode:|dspark:|store:|ds4: RAM store:)" $R/logs/$lab.log | cut -c1-300 | sed 's/^/   /'
  free -g | sed -n 2p | sed 's/^/   after  /'; echo "   rc $rc"
  c=$(sudo -n btrfs device stats / | awk '/corruption/{print $2}'); n=$(sudo -n dmesg | grep -c "csum failed"); echo "   safety corr=$c csum=$n"
  { [ "$c" -gt "$CORR0" ] || [ "$n" -gt "$CSUM0" ]; } && { echo ABORT-CSUM; exit 9; }
  [ $rc = 124 ] && { echo ABORT-TIMEOUT; exit 8; }
  grep -q "^wall s: .* exit 0" $R/logs/$lab.log || { echo "ENGINE-FAIL $lab"; return 1; }
}
run warmup-A $P14 "" || exit 7
for i in 1 2 3; do
  run r$i-A-none $P14 "" || exit 7
  run r$i-B-official $P14 "--dspark on" || exit 7
  run r$i-C-mre $PM "--dspark on" || { echo "MRE run failed, stopping"; exit 6; }
done
echo "== $(ts) done"; free -g | sed -n 2p
