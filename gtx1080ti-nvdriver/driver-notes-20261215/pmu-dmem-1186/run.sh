#!/bin/bash
# nvdriver#1186 (Va55): PMU DMEM dispatch table dump around a GP102 MCLK P0 switch. Ends on production.
set -u; source ~/candidate-20261214/lib.sh
D=$HOME/dmemdump-1186; K=$D/nvidia_rs.ko; DONE=0
trap 'if [ $DONE -ne 1 ]; then echo "[$(ts)] aborted -> restore"; restore_prod; fi' EXIT
~/bin/bench-gpu take home1 "nvdriver#1186 PMU DMEM dump" || { DONE=1; exit 1; }
D0=$(sudo dmesg | wc -l)
unload || exit 1; load_ko $K gp10x_pmu_dmem_dump=1 || exit 1
echo "== first CUDA open (bring-up + boost raise)"; hw
"${L[@]}" timeout -k 5 120 $HOME/torch-venv/bin/python $C/smoke.py 2>&1 | grep -E "card|peer copy|SMOKE"
"${L[@]}" timeout -k 5 120 $HOME/torch-venv/bin/python $C/load.py 0 15 > $D/load0.out 2>&1 &
"${L[@]}" timeout -k 5 120 $HOME/torch-venv/bin/python $C/load.py 1 15 > $D/load1.out 2>&1 &
sleep 8; hw; wait; hw
sudo dmesg | tail -n +$D0 > $D/dmesg.txt
echo "-- pmu_dmem lines: $(grep -c pmu_dmem $D/dmesg.txt)"; grep -E "pmu_dmem .* regs" $D/dmesg.txt | head -12
echo "-- problems:"; grep -i -E "oops|bug:|xid|fault|timed out|4c4701df" $D/dmesg.txt | head -8
unload || exit 1; load_ko prod || exit 1; ~/bin/bench-gpu free --resume; DONE=1
echo "== final module: $(loaded_id)"
