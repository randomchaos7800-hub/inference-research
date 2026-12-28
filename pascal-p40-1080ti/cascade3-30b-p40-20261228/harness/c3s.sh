#!/bin/bash
# coding questions again with NVIDIA's sampling (temperature 1.0, top_p 0.95), thinking on, seeds 1 and 2
cd ~/work/nemotron120; export LL=$HOME/llama.cpp-p40/build CODE=$HOME/work/nemotron120/code_q.json SEEDS="1 2"; trap 'echo C3S_DONE' EXIT
VER=cascade3-samp M=$HOME/models/cascade3-pascal/cascade-3-30b-a3b-PF-imatrix-only-Q4_1.gguf bash run_ll.sh; sleep 5
VER=n30-samp M=$HOME/models/tom-nemotron35-lightning/nemotron-3.5-lightning-30b-a3b-PF-Q4_1.gguf bash run_ll.sh
