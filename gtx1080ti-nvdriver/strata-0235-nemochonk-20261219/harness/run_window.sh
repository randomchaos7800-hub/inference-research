#!/bin/bash
# One GPU window: Compact / Compact+DMTP5 / Ultra / Ultra+DMTP5 on ONE GTX 1080 Ti (the official 0.2.35 single-GPU + host-RAM start).
set -u
W=$HOME/engines/strata-0235; OUT=$W/runs; mkdir -p $OUT
PY=$HOME/engines/strata-venv/bin/python
M=$HOME/models/nemochonk-strata-0235
cleanup() {
  for p in $(ps -eo pid,stat,comm | awk '$3 ~ /^llama-perplex|^llama-imatrix/ && $2 ~ /^T/ {print $1}'); do kill -CONT $p; echo "CONT $p"; done
  echo "$(date -Is) FREE" | tee -a $W/downtime.log
  $HOME/bin/bench-gpu free --resume
  for i in $(seq 1 90); do h=$(curl -s -m 3 http://10.0.0.20:8040/completion -H 'Content-Type: application/json' -d '{"prompt":"2+2=","n_predict":4}' 2>/dev/null); [ -n "$h" ] && break; sleep 3; done
  echo "$(date -Is) QWEN4_CHECK $h" | tee -a $W/downtime.log
}
trap cleanup EXIT
ps -eo pid,stat,etimes,comm,args | awk '/llama-perplex|llama-imatrix|llama-quantize|hf |python.*upload/ && !/awk/' | cut -c1-300 > $OUT/background-jobs-at-start.txt
echo "$(date -Is) TAKE full" | tee -a $W/downtime.log
$HOME/bin/bench-gpu take claude "strata-0235 nemochonk benchmark" || exit 1
for cfg in "compact:Compact:" "compact-dmtp5:Compact:--dmtp5 $M/NemoChonk-Nano-95B-A7B-DMTP5.strata" "ultra:Ultra:" "ultra-dmtp5:Ultra:--dmtp5 $M/NemoChonk-Nano-95B-A7B-DMTP5.strata"; do
  tag=${cfg%%:*}; rest=${cfg#*:}; build=${rest%%:*}; extra=${rest#*:}
  ram=$($PY $W/harness/ramarg.py $build 2>$OUT/$tag.ramarg.json)
  echo "=== $tag build=$build ram-gib=$ram extra=$extra $(date -Is)"
  $PY $W/harness/strata_bench.py --tag $tag --pack NemoChonk-Nano-95B-A7B-$build.strata --out $OUT --ref $W/harness/ref_llama_20261217.json \
     --nauta-text $W/harness/nauta_3000.txt --extra "--ram-gib $ram $extra" --stages nauta,depth,parity,fill32k --pause --nsamp 5 2>&1 | grep -a "^READY\|^empty\|^depth\|^parity\|^fill32k\|^STOPPED\|^CONT\|Error\|Traceback\|died\|exited" 
  df -h / | tail -1
done
