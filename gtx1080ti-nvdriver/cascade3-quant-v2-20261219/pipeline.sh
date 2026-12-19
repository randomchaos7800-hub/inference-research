#!/bin/bash
# runs after imatrix finishes. All CPU-only, nice/ionice.
cd ~/models/cascade3/v2
B=~/llama.cpp-cascade3/build/bin
BF=~/models/cascade3/Nemotron-Labs-Cascade-3-30B-A3B-BF16.gguf
WT=~/models/cascade3/wt/wikitext-2-raw/wiki.test.raw
N="nice -n 15 ionice -c3"
T=6
while [ ! -f logs/imatrix.end ]; do sleep 30; done
ts(){ date +%s; }
TT="--tensor-type ffn_(up|down)_exps=iq4_nl --tensor-type ssm_(in|out)=q8_0 --tensor-type attn_(q|k|v|output)=q8_0 --tensor-type ffn_(up|down)_shexp=q8_0 --token-embedding-type q8_0 --output-tensor-type q8_0"
s=$(ts); $N $B/llama-quantize --imatrix imatrix.gguf $TT $BF v2a-IQ4NL-imat.gguf IQ4_NL $T > logs/quant-v2a.log 2>&1; echo $(( $(ts)-s )) > logs/quant-v2a.secs
s=$(ts); $N $B/llama-quantize $TT $BF v2b-IQ4NL-noimat.gguf IQ4_NL $T > logs/quant-v2b.log 2>&1; echo $(( $(ts)-s )) > logs/quant-v2b.secs
s=$(ts); $N $B/llama-perplexity -m $BF -f $WT -c 512 --chunks 40 -ngl 0 -t $T --kl-divergence-base base.kld > logs/kld-base-bf16.log 2>&1; echo $(( $(ts)-s )) > logs/kld-base.secs
for m in v2a-IQ4NL-imat.gguf v2b-IQ4NL-noimat.gguf ~/models/cascade3/Nemotron-Labs-Cascade-3-30B-A3B-Q4_K_M.gguf; do
  n=$(basename $m .gguf); s=$(ts)
  $N $B/llama-perplexity -m $m -f $WT -c 512 --chunks 40 -ngl 0 -t $T --kl-divergence-base base.kld --kl-divergence > logs/kld-$n.log 2>&1
  echo $(( $(ts)-s )) > logs/kld-$n.secs
done
date +%s > logs/pipeline.end
