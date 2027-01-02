#!/bin/bash
# tc2.sh ARMFILE [STOP_HHMM] : no new run starts after STOP_HHMM; take card 41's and card 0a's locks, run each line "TAG KEY=VAL..." of ARMFILE. Production must be off already.
cd ~/work/r0102; systemctl is-active --quiet llama-qwen4 && { echo "production still on"; exit 1; }
exec 8>~/engines/gpu0.flock 9>~/engines/gpu2.flock; flock -n 8 || { echo "0a locked"; exit 1; }; flock -n 9 || { echo "41 locked"; exit 1; }
sudo -n dmesg | tail -1 > tc2/dmesg-mark
while read -r l; do [[ -z $l ]] && continue; [[ -n ${2:-} && 10#$(date +%H%M) -ge 10#$2 ]] && { echo "TIME UP before: $l"; break; }; timeout 420 python3 tc2.py $l || { echo "ARM FAILED: $l"; [[ -n ${STOP:-} ]] && break; }; sleep 3; done < "$1"
sudo -n dmesg | tail -40 > tc2/dmesg-after; echo TC_DONE
