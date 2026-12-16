#!/bin/bash
set -u
D=~/hypo-sfnx/models/q8; O=~/hypo-sfnx/models/q4k; mkdir -p $O
Q=~/llama.cpp-src/build-quant/bin/llama-quantize
export LD_LIBRARY_PATH=$HOME/llama.cpp-src/build-quant/bin:$HOME/cuda-12.9/targets/x86_64-linux/lib
while kill -0 333574 2>/dev/null; do sleep 20; done; echo "shard2 curl exited $(date -Is)"
until grep -qE "SHA1_OK|FAILED|assembled" ~/hypo-sfnx/logs/download1.log; do sleep 20; done
until grep -qE "SHA1_OK|FAILED" ~/hypo-sfnx/logs/download1.log; do sleep 10; done
grep -q SHA1_OK ~/hypo-sfnx/logs/download1.log || { echo "shard1 sha FAIL"; exit 1; }
cd $D && grep 00002 SHA256SUMS | sha256sum -c - || { echo "shard2 sha FAIL"; exit 1; }
echo "all sha OK $(date -Is)"
ARGS="--allow-requantize --pure --keep-split --tensor-type ffn_gate_exps=q4_k --tensor-type ffn_up_exps=q4_k --tensor-type ffn_down_exps=q4_k --tensor-type ple_conv1d=f32"
$Q $ARGS --dry-run $D/Qwen4-35B-A3B-Uncensored-Q8_0-Z420-00001-of-00002.gguf Q8_0 > ~/hypo-sfnx/logs/quant-dryrun.log 2>&1; echo "dryrun rc=$?"
echo "quant start $(date -Is)"
nice -n 5 $Q $ARGS $D/Qwen4-35B-A3B-Uncensored-Q8_0-Z420-00001-of-00002.gguf $O/Qwen4-35B-A3B-Uncensored-Q4_K-Z420.gguf Q8_0 8 > ~/hypo-sfnx/logs/quant.log 2>&1
echo "quant rc=$? end $(date -Is)"; ls -la $O
echo PREP_DONE
