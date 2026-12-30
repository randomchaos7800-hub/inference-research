#!/bin/bash
# nc_unit_test on card 41 only, one build at a time (home 1's conditions, 2026-12-29). usage: ut41.sh main mid cand
cd $HOME/work/pp1229; OF=$HOME/GPU_OWNER; TAG="also 41:00.0: home3 strata unit test"; U=<card UUID>
B=0000:41:00.0; LIB=$HOME/cuda-12.9/targets/x86_64-linux/lib; mkdir -p log/ut
smi() { timeout 20 nvidia-smi -i $B --query-gpu="$1" --format=csv,noheader,nounits; }
apps() { timeout 20 nvidia-smi -i $B --query-compute-apps=pid,used_memory --format=csv,noheader; }
[[ "$(head -1 $OF)" == "serving qwen4"* ]] && ! grep -q '41:00' $OF || { cat $OF; exit 1; }
exec 9>$HOME/engines/gpu2.flock; flock -n 9 || { echo "41 locked"; exit 1; }
[ "$(smi uuid)" = "$U" ] || { echo "UUID mismatch: $(smi uuid)"; exit 1; }
[ "$(smi memory.used)" = 0 ] && [ -z "$(apps)" ] || { echo "card 41 not empty at start: $(smi memory.used) MiB $(apps)"; exit 1; }
trap 'sed -i "/^$TAG/d" $OF; chmod -x b-*/nc_unit_test' EXIT; echo "$TAG $(date -Iseconds)" >> $OF
for n in "$@"; do chmod +x b-$n/nc_unit_test; echo "=== $n $(date +%T)"; t0=$(date +%s)
 sudo -n systemd-run -q --wait --pipe --collect --unit=pp-ut --uid=dino --gid=users --setenv=HOME=$HOME -p MemoryMax=4G -p MemorySwapMax=0 -p OOMScoreAdjust=1000 -p RuntimeMaxSec=240 -p LimitCORE=0 -p WorkingDirectory=$PWD \
  sudo -n env LD_LIBRARY_PATH=$LIB CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=$U python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 2=/dev/nvidia-rs-rmapi-gpu2 --bdf 2=$B --user 1000:1000 -- \
  bash -c "python3 pin41.py || exit 97; timeout -s KILL 180 ./b-$n/nc_unit_test; echo \"UT_RC \$?\"" 9>&- > log/ut/$n.txt 2>&1 &
 P=$!; sleep 6; echo "during: apps on 41: $(apps | tr '\n' ' ') | mem $(smi memory.used) MiB"; wait $P
 grep -E "^PIN|^UT_RC" log/ut/$n.txt; echo "took $(( $(date +%s)-t0 ))s; PASS $(grep -cE '^\[PASS' log/ut/$n.txt) FAIL $(grep -cE '^\[FAIL' log/ut/$n.txt)"
 for i in $(seq 0 10); do M=$(smi memory.used); A=$(apps); [ "$M" = 0 ] && [ -z "$A" ] && break; sleep 1; done
 echo "after ${i}s: mem $M MiB, apps [$A]"; [ "$M" = 0 ] && [ -z "$A" ] || { echo "NOT_FREED: STOP"; break; }
 pgrep -f "b-[a-z]*/nc_unit_test" >/dev/null && { echo "PROCESS LEFT: STOP"; break; }
done
echo "xid $(sudo -n dmesg | grep -ci xid)"; echo UT_DONE $(date +%T)
