#!/bin/bash
# nvdriver-windows step 3 decision: GP102 FECS/GPCCS from R580 records (gp102_r580_gr=1). A = control, B = experiment. Ends on production.
set -u; source ~/candidate-20261214/lib.sh
D=$HOME/r580gr-step3; K=$D/nvidia_rs.ko; DONE=0
trap 'if [ $DONE -ne 1 ]; then echo "[$(ts)] aborted -> restore"; restore_prod; fi' EXIT
sudo install -D -m0644 $D/gp102-gr.fw /lib/firmware/nvidia-rs/580.178.04/gp102-gr.fw && sha256sum /lib/firmware/nvidia-rs/580.178.04/gp102-gr.fw | cut -c1-16
~/bin/bench-gpu take home1 "nvdriver-windows step3 R580 GR experiment" || { DONE=1; exit 1; }
NOTES="bringup note 4c47(058|0189|018a|0046|0047|0048|0049|004a|004b|004c|0051)"
run() { local tag=$1; shift
  D0=$(sudo dmesg | wc -l); unload || return 1; load_ko $K "$@" || return 1
  echo "== [$tag] smoke"; "${L[@]}" timeout -k 5 150 $HOME/torch-venv/bin/python $C/smoke.py 2>&1 | grep -E "card|peer copy|SMOKE"
  sudo dmesg | tail -n +$D0 > $D/dmesg-$tag.txt
  echo "-- [$tag] notes:"; grep -E "$NOTES" $D/dmesg-$tag.txt | sed -E "s/.*(0000:0[12]:00.0).*bringup note/\1/" | sort | uniq -c | head -30
  echo "-- [$tag] problems:"; grep -i -E "oops|bug:|xid|fault|timed out|error" $D/dmesg-$tag.txt | head -8
}
run A || exit 1
run B gp102_r580_gr=1
echo "== cudnn on B"; "${L[@]}" timeout -k 5 300 $HOME/torch-venv/bin/python $HOME/nvdriver-logs/cudnn_test.py 2>&1 | grep -E "^(PASS|FAIL|RESULT)" | head -5
unload || exit 1; load_ko prod || exit 1; ~/bin/bench-gpu free --resume; DONE=1
echo "== final module: $(loaded_id)"
