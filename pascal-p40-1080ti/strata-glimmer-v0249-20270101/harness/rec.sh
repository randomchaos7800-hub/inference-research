#!/bin/bash
# rec.sh [LIMIT_S]: the Q4 P40 run's engine and arguments behind Strata v0.2.49's own HTTP server, 127.0.0.1:8098 only, for the screen recording
L=${1:-5400}; exec 9>~/engines/gpu1.flock; flock -w 300 9 || { echo "0b locked"; exit 1; }
systemctl is-active --quiet strata-big && { echo "big is on"; exit 1; }
cd ~/work/g0102/app/terminal; echo "start $(date +%T)"
exec sudo -n /usr/bin/python3 ~/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 1=0000:0b:00.0 --user 1000:1000 -- bash -c "export CUDA_DEVICE_ORDER=PCI_BUS_ID PYTHONNOUSERSITE=1 HOME=/home/dino; exec timeout -k 30 $L ~/engines/strata-venv/bin/python -m serve.server --engine strata --config ~/work/g0102/cfg-rec.json --host 127.0.0.1 --port 8098 --no-api-key --offline"
