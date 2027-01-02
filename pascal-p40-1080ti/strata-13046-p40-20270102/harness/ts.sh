#!/bin/bash
# ts.sh ARMFILE [STOP_HHMM]: P40 only. Big must be off. Each line "TAG KIND KEY=VAL..."; no new arm starts after STOP_HHMM.
cd ~/work/ts0102; systemctl is-active --quiet strata-big && { echo "big is still on"; exit 1; }
v=$(cat /sys/module/nvidia_rs/srcversion); [[ $v == 2B56D1A* ]] || { echo "driver is not the production build: $v"; exit 1; }
exec 9>~/engines/gpu1.flock; flock -n 9 || { echo "0b locked"; exit 1; }
m=$(sudo -n /usr/bin/python3 ~/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 1=0000:0b:00.0 --user 1000:1000 -- timeout 20 nvidia-smi --query-gpu=pci.bus_id,memory.used --format=csv,noheader,nounits 2>/dev/null | tail -1)
[[ "$m" == "00000000:0B:00.0, 0" ]] || { echo "P40 not empty: $m"; exit 1; }
n0=$(sudo -n dmesg | wc -l)
while read -r l; do [[ -z $l || $l == \#* ]] && continue; [[ -n ${2:-} && $(date +%H%M) > $2 ]] && { echo "stop time reached before: $l"; break; }
 echo "== $l $(date +%T)"; timeout -k 20 900 python3 ts.py $l < /dev/null; f=$(sudo -n dmesg | tail -n +$((n0+1)) | grep -ciE 'xid|dead0002'); [[ $f == 0 ]] || { echo "DRIVER FAULT x$f, stopping"; break; }; sleep 3; done < $1; echo "TSDONE $(date +%T)"
