#!/bin/bash
set -u
exec > ~/fw1475/run.log 2>&1
echo "start $(date -Is)"
~/bin/bench-gpu take claude "festeraeb #1475 stock-selected GP102 firmware test" || { echo TAKE FAIL; exit 1; }
DM0=$(sudo dmesg | wc -l)
sudo /usr/local/sbin/nvdriver-bind-dev-nodes --unbind
sudo rmmod nvidia_rs || { echo RMMOD FAIL; sudo /usr/local/sbin/nvdriver-bind-dev-nodes; ~/bin/bench-gpu free --resume; exit 1; }
echo "== no driver bound: fuse reads"
for d in 0000:01:00.0 0000:02:00.0; do echo "$d cmd=$(sudo setpci -s $d COMMAND)"; done
for d in 0000:01:00.0 0000:02:00.0; do C=$(sudo setpci -s $d COMMAND); sudo setpci -s $d COMMAND=$(printf %04x $((0x$C | 2))); sudo python3 -I ~/fw1475/regread.py $d; sudo setpci -s $d COMMAND=$C; done
echo "== load with stock-selected images"
echo -n /home/dino/fw1475/out | sudo tee /sys/module/firmware_class/parameters/path >/dev/null
echo "fw path: $(cat /sys/module/firmware_class/parameters/path)"
sudo modprobe nvidia_rs; sleep 3; sudo /usr/local/sbin/nvdriver-bind-dev-nodes
L="sudo python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --user 1000:1000 --"
echo "== nvidia-smi"; $L nvidia-smi --query-gpu=name,clocks.mem,temperature.gpu --format=csv 2>&1 | tail -2
echo "== ctxtime x4"; for i in 1 2 3 4; do $L ~/nvdriver-logs/ctxtime/ctxtime 2>&1 | tail -1; done
echo "== cudnn"; $L ~/torch-venv/bin/python ~/nvdriver-logs/cudnn_test.py 2>&1 | grep -E "^(PASS|FAIL|RESULT)"
echo "== notes + firmware lines"; sudo dmesg | tail -n +$DM0 | grep -E "bringup note 4c4700(4a|4b|4c|51)|bringup note 4c470224|firmware|fw1475" | tail -20
echo "== errors"; sudo dmesg | tail -n +$DM0 | grep -i -E "err|xid|fail|timed out|oops|bug" | grep -v "L2 flush" | tail -10
echo "== serving with stock-selected images"
~/bin/bench-gpu free --resume
for i in $(seq 1 100); do curl -s localhost:8040/health | grep -q ok && break; sleep 3; done
for i in 1 2 3; do curl -s localhost:8040/v1/chat/completions -H "Content-Type: application/json" -d '{"messages":[{"role":"user","content":"Write a 200-word story about a lighthouse keeper. Tag '$RANDOM'"}],"max_tokens":300,"temperature":0}' | python3 -c "import sys,json;d=json.load(sys.stdin);t=d.get('timings',{});u=d.get('usage',{});print('tokens',u.get('completion_tokens'),'tok/s',t.get('predicted_per_second'),'|',d['choices'][0]['message']['content'][:60].replace(chr(10),' '))"; done
echo "== restore linux-firmware path + production"
~/bin/bench-gpu take claude "restore after #1475 test" || echo TAKE2 FAIL
sudo /usr/local/sbin/nvdriver-bind-dev-nodes --unbind
sudo rmmod nvidia_rs || echo RMMOD2 FAIL
echo -n "" | sudo tee /sys/module/firmware_class/parameters/path >/dev/null
echo "fw path now: '$(cat /sys/module/firmware_class/parameters/path)'"
sudo modprobe nvidia_rs; sleep 3; sudo /usr/local/sbin/nvdriver-bind-dev-nodes
echo "ko sha: $(sha256sum /lib/modules/$(uname -r)/updates/nvdriver/nvidia_rs.ko | cut -c1-16)"
~/bin/bench-gpu free --resume
for i in $(seq 1 100); do curl -s localhost:8040/health | grep -q ok && break; sleep 3; done
curl -s localhost:8040/v1/chat/completions -H "Content-Type: application/json" -d '{"messages":[{"role":"user","content":"Write a 200-word story about a lighthouse keeper. Tag '$RANDOM'"}],"max_tokens":300,"temperature":0}' | python3 -c "import sys,json;d=json.load(sys.stdin);t=d.get('timings',{});u=d.get('usage',{});print('BASELINE tokens',u.get('completion_tokens'),'tok/s',t.get('predicted_per_second'))"
echo "== linux-firmware notes after restore"; sudo dmesg | tail -n +$DM0 | grep -E "bringup note 4c4700(4a|4b|4c|51)" | tail -6
echo "owner: $(/usr/local/bin/gpu-owner-ctl status)"
echo "DONE $(date -Is)"
