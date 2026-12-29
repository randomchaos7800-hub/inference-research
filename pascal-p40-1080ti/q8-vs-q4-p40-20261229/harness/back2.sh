#!/bin/bash
# runs whenever the test unit ends, for any reason
pkill -KILL -f "^$HOME/engines/strata-w0/q4/engine/strata "; pkill -KILL -f "^$HOME/llama.cpp-p40/build/bin/llama-(server|perplexity) "; sed -i "/^0b:00.0: home3/d" ~/GPU_OWNER; rm -f ~/work/q8q4/base.kld; sleep 2
echo "BACK start $(date +%T)"; ~/bin/bench-big on; echo "BACK rc=$? $(date +%T)"
