#!/bin/bash
# Extra arms after the main window: the official two-card start (peer) on both packs, drafter really ON (--spec 1), and a CPU-expert thread check.
set -u
W=$HOME/engines/strata-0235; OUT=$W/runs; PY=$HOME/engines/strata-venv/bin/python; M=$HOME/models/nemochonk-strata-0235
cleanup() {
  for p in $(ps -eo pid,stat,comm | awk '$3 ~ /^llama-perplex|^llama-imatrix/ && $2 ~ /^T/ {print $1}'); do kill -CONT $p; echo "CONT $p"; done
  echo "$(date -Is) FREE" | tee -a $W/downtime.log
  $HOME/bin/bench-gpu free --resume
  for i in $(seq 1 90); do h=$(curl -s -m 3 http://10.0.0.20:8040/completion -H 'Content-Type: application/json' -d '{"prompt":"2+2=","n_predict":4}' 2>/dev/null); [ -n "$h" ] && break; sleep 3; done
  echo "$(date -Is) QWEN4_CHECK $h" | tee -a $W/downtime.log
}
trap cleanup EXIT
echo "$(date -Is) TAKE extra" | tee -a $W/downtime.log
$HOME/bin/bench-gpu take claude "strata-0235 nemochonk benchmark (extras)" || exit 1
L="sudo -n env LD_LIBRARY_PATH=$W/engine python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 1=0000:02:00.0 --user 1000:1000 --"
for b in Compact Ultra; do   # the official two-card plan: --ctx 32768 --peer-device 1 (+ --ram-gib)
  ram=$($PY $W/harness/ramarg.py $b 2>/dev/null)
  echo "=== peer $b ram=$ram"
  timeout 300 $L $W/engine/strata-nemochonk --serve --model $M/NemoChonk-Nano-95B-A7B-$b.strata --ctx 32768 --peer-device 1 --ram-gib $ram </dev/null > $OUT/peer-$b.out 2> $OUT/peer-$b.err; echo "exit=$?" | tee $OUT/peer-$b.exit
  grep -a "^\[ncx\]" $OUT/peer-$b.err | tail -3 | cut -c1-250
done
for cfg in "compact-dmtp5-spec1:Compact:--dmtp5 $M/NemoChonk-Nano-95B-A7B-DMTP5.strata --spec 1:nauta,depth,parity" "ultra-dmtp5-spec1:Ultra:--dmtp5 $M/NemoChonk-Nano-95B-A7B-DMTP5.strata --spec 1:nauta,depth,parity" "compact-cpu7:Compact:--cpu-experts 7:nauta,depth" "compact-spec1:Compact:--spec 1:nauta,depth,parity"; do
  IFS=: read tag build extra stages <<< "$cfg"
  ram=$($PY $W/harness/ramarg.py $build 2>$OUT/$tag.ramarg.json)
  echo "=== $tag build=$build ram-gib=$ram extra=$extra $(date -Is)"
  $PY $W/harness/strata_bench.py --tag $tag --pack NemoChonk-Nano-95B-A7B-$build.strata --out $OUT --ref $W/harness/ref_llama_20261217.json \
     --nauta-text $W/harness/nauta_3000.txt --extra "--ram-gib $ram $extra" --stages $stages --pause --nsamp 5 2>&1 | grep -a "^READY\|^empty\|^depth\|^parity\|^STOPPED\|^CONT\|Error\|Traceback\|died\|exited"
done
