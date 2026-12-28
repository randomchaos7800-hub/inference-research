#!/bin/bash
cd ~/work/mac-kit; trap 'echo KIT_DONE' EXIT; export LL=$HOME/llama.cpp-p40/build M=$HOME/models/qwen4-q4km-ggml/Qwen4-35B-A3B-Q4_K_M-00001-of-00003.gguf
for i in 1 2; do VER=q4km-$i bash run_kit.sh; sleep 5; done
