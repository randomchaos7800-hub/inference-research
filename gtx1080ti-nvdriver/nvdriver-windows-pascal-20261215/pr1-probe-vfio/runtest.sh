#!/bin/bash
# PR-1 probe VFIO run. Always ends with gpu.sh restore + smoke + bench-gpu free --resume.
set -u; T=$HOME/vm/win11-pr1; cd $T; LOG=$T/host.log; G=$T/gssh
ts(){ date +%T; }; log(){ echo "[$(ts)] $*" | tee -a $LOG; }
fin(){ log "FINISH: restore"; $T/gpu.sh restore; source ~/candidate-20261214/lib.sh; "${L[@]}" timeout -k 5 150 $HOME/torch-venv/bin/python $C/smoke.py 2>&1 | grep -E "SMOKE|card" | tee -a $LOG; ~/bin/bench-gpu free --resume 2>&1 | tail -2 | tee -a $LOG; }
trap fin EXIT
waitup(){ for i in $(seq 1 60); do $G "echo up" >/dev/null 2>&1 && return 0; sleep 5; done; return 1; }
st(){ log "status $1"; scp -q -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -i ~/vm/win11/ssh_key -P 2222 $T/status.ps1 tester@127.0.0.1:C:/src/status.ps1; $G "powershell -NoProfile -ExecutionPolicy Bypass -File C:\src\status.ps1" > $T/$1.txt 2>&1; grep -E "VEN_10DE|ProblemCode|ProblemStatus|STATE|PreGsp|StartUnsup|MEMORY|Minidump|RemoveDevice|Unload" $T/$1.txt | head -30 | tee -a $LOG; }
$T/gpu.sh take || exit 1
$T/gpu.sh vm-on gpu; waitup || { log "guest never came up"; exit 1; }; log "guest up"
st 0-baseline
log "install pkgPR1"; $G "cd C:\src\nvdriver-windows; powershell -NoProfile -ExecutionPolicy Bypass -File tools\install_driver.ps1 -PackageDir C:\src\pkgPR1" > $T/install.txt 2>&1; tail -5 $T/install.txt | tee -a $LOG
sleep 10; st 1-after-install
log "guest reboot"; $G "Restart-Computer -Force" >/dev/null 2>&1; sleep 30; waitup || log "guest not back after reboot"
sleep 20; st 2-after-reboot
