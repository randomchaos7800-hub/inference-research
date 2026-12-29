#!/bin/bash
# Q8/Q4 (hard limit 1390 s), then Qwen4 with 32K loaded (hard limit 400 s). Home 1's yes for the second part: 12-29 morning. Start: bash ~/work/q8q4/start.sh ~/work/q8q4/chain.sh ~/work/q8q4/back2.sh 1830
cd ~/work/q8q4
timeout -k 10 1390 bash q8q4.sh; echo "Q8Q4 rc=$? $(date +%T)"
pkill -KILL -f "^$HOME/llama.cpp-p40/build/bin/llama-(server|perplexity) "; sed -i "/^0b:00.0: home3/d" ~/GPU_OWNER; rm -f base.kld; sleep 3
cd ~/engines/strata-w0; VER=q4depth timeout -k 10 400 bash run_depth.sh; echo "DEPTH rc=$? $(date +%T)"
