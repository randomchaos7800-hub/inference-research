#!/bin/bash
# step 3 level 2: everything GP102 took from linux-firmware now from R580 records. L1 recheck, then L2. Ends on production.
set -u; source ~/candidate-20261214/lib.sh
D=$HOME/r580gr-step3; K=$D/nvidia_rs-l2.ko; DONE=0
trap 'if [ $DONE -ne 1 ]; then echo "[$(ts)] aborted -> restore"; restore_prod; fi' EXIT
sudo install -D -m0644 $D/gp102-r580-l2.fw /lib/firmware/nvidia-rs/580.178.04/gp102-r580-l2.fw; sha256sum /lib/firmware/nvidia-rs/580.178.04/gp102-*.fw | cut -c1-16
~/bin/bench-gpu take home1 "nvdriver-windows step3 level 2" || { DONE=1; exit 1; }
NOTES="bringup note 4c47(058|0189|018a|0046|004a|004b|004c|0051|01b7)"
run() { local tag=$1; shift
  D0=$(sudo dmesg | wc -l); unload || return 1; sudo dmesg | tail -n +$D0 > $D/dmesg-unload-before-$tag.txt; D0=$(sudo dmesg | wc -l)
  load_ko $K "$@" || return 1
  echo "== [$tag] smoke"; "${L[@]}" timeout -k 5 150 $HOME/torch-venv/bin/python $C/smoke.py 2>&1 | grep -E "card|peer copy|SMOKE"
  sudo dmesg | tail -n +$D0 > $D/dmesg-$tag.txt
  echo "-- [$tag] notes:"; grep -E "$NOTES" $D/dmesg-$tag.txt | sed -E "s/.*(0000:0[12]:00.0).*bringup note/\1/" | sort | uniq -c | head -40
  echo "-- [$tag] problems:"; grep -i -E "oops|bug:|xid|fault|timed out|error" $D/dmesg-$tag.txt | head -8
}
run L1 gp102_r580_gr=1 || exit 1
run L2 gp102_r580_gr=2 || exit 1
echo "== cudnn on L2"; "${L[@]}" timeout -k 5 300 $HOME/torch-venv/bin/python $HOME/nvdriver-logs/cudnn_test.py 2>&1 | grep -E "^(PASS|FAIL)" | head -5
D0=$(sudo dmesg | wc -l); unload || exit 1; sudo dmesg | tail -n +$D0 > $D/dmesg-L2-unload.txt
echo "-- L2 unload notes:"; grep -E "bringup note 4c47(058b|01b7|058f)" $D/dmesg-L2-unload.txt | sed -E "s/.*(0000:0[12]:00.0).*bringup note/\1/"
load_ko prod || exit 1
echo "== prod smoke after L2"; "${L[@]}" timeout -k 5 150 $HOME/torch-venv/bin/python $C/smoke.py 2>&1 | grep -E "SMOKE"
~/bin/bench-gpu free --resume; DONE=1
echo "== final module: $(loaded_id)"
