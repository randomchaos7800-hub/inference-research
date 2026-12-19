#!/bin/bash
# Window 3: the engine's own --cpu-experts N (host-RAM experts computed on the CPU), which the app does not pass by default but ncx supports.
set -u
W=$HOME/engines/strata-0235; OUT=$W/runs; PY=$HOME/engines/strata-venv/bin/python; M=$HOME/models/nemochonk-strata-0235
cleanup() {
  for p in $(ps -eo pid,stat,comm | awk '$3 ~ /^llama-perplex|^llama-imatrix/ && $2 ~ /^T/ {print $1}'); do kill -CONT $p; echo "CONT $p"; done
  echo "$(date -Is) FREE" | tee -a $W/downtime.log
  $HOME/bin/bench-gpu free --resume
  for i in $(seq 1 90); do h=$(curl -s -m 3 http://10.0.0.20:8040/health 2>/dev/null); echo "$h" | grep -q '"loaded": true' && break; sleep 3; done
  echo "$(date -Is) QWEN4_HEALTH $h" | tee -a $W/downtime.log
}
trap cleanup EXIT
ps -eo pid,stat,etimes,comm,args | awk '/llama-perplex|llama-imatrix|llama-quantize|hf |python.*upload/ && !/awk/' | cut -c1-300 > $OUT/background-jobs-at-start-w3.txt
echo "$(date -Is) TAKE extra2" | tee -a $W/downtime.log
$HOME/bin/bench-gpu take claude "strata-0235 nemochonk benchmark (cpu-experts)" || exit 1
for cfg in "compact-cpu7-full:Compact:--cpu-experts 7:nauta,depth,parity,fill32k" "ultra-cpu7:Ultra:--cpu-experts 7:nauta,depth,parity" "compact-cpu4:Compact:--cpu-experts 4:nauta" "compact-cpu6:Compact:--cpu-experts 6:nauta" "compact-cpu8:Compact:--cpu-experts 8:nauta"; do
  IFS=: read tag build extra stages <<< "$cfg"
  ram=$($PY $W/harness/ramarg.py $build 2>$OUT/$tag.ramarg.json)
  echo "=== $tag build=$build ram-gib=$ram extra=$extra $(date -Is)"
  $PY $W/harness/strata_bench.py --tag $tag --pack NemoChonk-Nano-95B-A7B-$build.strata --out $OUT --ref $W/harness/ref_llama_20261217.json \
     --nauta-text $W/harness/nauta_3000.txt --extra "--ram-gib $ram $extra" --stages $stages --pause --nsamp 5 2>&1 | grep -a "^READY\|^empty\|^depth\|^parity\|^fill32k\|^STOPPED\|^CONT\|Error\|Traceback\|died\|exited"
done
