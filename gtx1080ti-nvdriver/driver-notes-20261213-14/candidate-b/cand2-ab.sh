#!/bin/bash
# cand2 A/B vs production: same tests, same session. Ends on production.
set -u; source ~/candidate-20261214/lib.sh
C2=$HOME/candidate-20261214b; K2=$C2/nvidia_rs.ko; cd $C2
DONE=0
trap 'if [ $DONE -ne 1 ]; then echo "[$(ts)] aborted -> restore"; restore_prod; fi' EXIT
lnk() { for b in 01:00.0 02:00.0; do echo "  $b $(sudo lspci -s $b -vv | grep -E "LnkSta:" | head -1 | xargs)"; done; }
QK=$(read the server API key from a local env file; path and value not published); export QK
speed() { echo "== Qwen4 speed [$1]"; for i in 1 2; do python3 $C2/toks.py; done; }
sha256sum -c SHA256SUMS || exit 1
echo "== warm baseline on production (serving)"; speed prod-before
~/bin/bench-gpu take claude "candidate-b A/B verification" || { DONE=1; exit 1; }
echo "== prod: $(loaded_id)"; lnk
"${L[@]}" timeout -k 5 120 $HOME/torch-venv/bin/python $C/smoke.py 2>&1 | grep -E "card|peer copy|SMOKE"
D0=$(sudo dmesg | wc -l)
echo "== swap to candidate-b"; unload || exit 1; load_ko $K2 || exit 1
sleep 6; sudo dmesg | tail -n +$D0 > $C2/dmesg-load.txt
echo "-- problems:"; grep -i -E "oops|bug:|xid|warn|error|fail|fault|timeout|timed out|unknown param|ignored" $C2/dmesg-load.txt | head -20
echo "-- new notes (GR FIFO 4c4701b4/4c4702a0, fuse 4c4701ed/4c4702a1/4c4702a2):"; grep -E "4c4701b4|4c4702a0|4c4701ed|4c4702a1|4c4702a2" $C2/dmesg-load.txt | head
echo "tainted=$(cat /proc/sys/kernel/tainted)"; lnk
echo "== smoke + peer copy"; "${L[@]}" timeout -k 5 120 $HOME/torch-venv/bin/python $C/smoke.py 2>&1 | grep -E "card|peer copy|SMOKE"
echo "== link after CUDA"; lnk
echo "== load both cards 45 s"
"${L[@]}" timeout -k 5 120 $HOME/torch-venv/bin/python $C/load.py 0 45 > $C2/load0.out 2>&1 &
"${L[@]}" timeout -k 5 120 $HOME/torch-venv/bin/python $C/load.py 1 45 > $C2/load1.out 2>&1 &
for i in $(seq 1 9); do sleep 5; echo -n "t=$((i*5)) "; hw; done
wait; grep -h card $C2/load0.out $C2/load1.out; sleep 8; echo -n "idle+8s "; hw
(cd ~/work && "${L[@]}" timeout -k 5 60 ./gp102-peerkill store 2>&1 | grep -E "^store|^card" | tail -3; "${L[@]}" timeout -k 5 60 ./gp102-peerkill check 2>&1 | grep -E "^check|^card" | tail -3)
echo "== cudnn"; "${L[@]}" timeout -k 5 300 $HOME/torch-venv/bin/python $HOME/nvdriver-logs/cudnn_test.py 2>&1 | grep -E "^(PASS|FAIL|RESULT)"
echo "== serve on candidate-b"; ~/bin/bench-gpu free --resume
echo "module: $(loaded_id)"; sleep 20; speed cand-b
echo "== dmesg problems since swap:"; sudo dmesg | tail -n +$D0 | grep -i -E "oops|bug:|xid|fault|timed out|retire" | tail -10
~/bin/bench-gpu take claude "candidate-b A/B: restore production" || exit 1
unload || exit 1; load_ko prod || exit 1
~/bin/bench-gpu free --resume; DONE=1
echo "== final module: $(loaded_id)"; sleep 20; speed prod-after
