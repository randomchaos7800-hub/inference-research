#!/bin/bash
cd ~/models/cascade3/v2
B=~/llama.cpp-cascade3/build/bin; WT=~/models/cascade3/wt/wikitext-2-raw/wiki.test.raw
while [ ! -f logs/pipeline.end ] || [ ! -f ~/models/cascade3/jluethe/dl.done ]; do sleep 30; done
s=$(date +%s)
nice -n 15 ionice -c3 $B/llama-perplexity -m ~/models/cascade3/jluethe/cascade-3-Q4_0-experts-Q8_0.gguf -f $WT -c 512 --chunks 40 -ngl 0 -t 6 --kl-divergence-base base.kld --kl-divergence > logs/kld-jluethe.log 2>&1
echo $(( $(date +%s)-s )) > logs/kld-jluethe.secs; date +%s > logs/p2.end
