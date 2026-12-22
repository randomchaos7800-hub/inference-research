#!/bin/bash
# Card 0 only, about 20 s: glimmer_unit_tests (sm_61 build of the PR branch) with GLIMMER_SM61_DP4A=0.
set -u
B=/home/dino/engines/strata-glimmer-pr; H=$B/harness
export XDG_RUNTIME_DIR=/run/user/1000 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus TZ=America/Los_Angeles
LAUNCH="sudo -n /usr/bin/python3 /home/dino/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --user 1000:1000 --"
t0=$(date +%s)
restore() { systemctl --user start qwen4-play; for _ in $(seq 1 40); do curl -s -m 3 http://10.0.0.20:8041/health | grep -q ok && break; sleep 3; systemctl --user start qwen4-play; done; echo "$(date -Is) UT_RESTORE 8041=$(curl -s -m 3 http://10.0.0.20:8041/health) 8040=$(curl -s -m 3 http://10.0.0.20:8040/health) play_down_s=$(( $(date +%s) - t0 ))" | tee -a $H/milestones.log; }
trap restore EXIT
systemctl --user stop qwen4-play; sleep 2
out=$B/runs/unit-tests-dp4a-off; mkdir -p $out
echo "$(date -Is) UNIT_DP4A_OFF" | tee -a $H/milestones.log
$LAUNCH /bin/bash -c "export GLIMMER_SM61_DP4A=0 CUDA_DEVICE_ORDER=PCI_BUS_ID LD_LIBRARY_PATH=/home/dino/cuda-12.9/targets/x86_64-linux/lib:/home/dino/cuda-12.9/lib64; timeout 120 $B/build-ut61/glimmer_unit_tests" > $out/stdout.txt 2> $out/stderr.txt
echo "UNIT_DP4A_OFF_RC $? $(date -Is)" | tee -a $H/milestones.log | tee $out/rc.txt
grep -a -v "planned\]" $out/stdout.txt | tail -12
grep -a "FAIL" $out/stderr.txt | cut -c1-300
