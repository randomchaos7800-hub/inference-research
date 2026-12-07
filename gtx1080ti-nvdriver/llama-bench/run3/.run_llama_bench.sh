#!/bin/bash
export LD_LIBRARY_PATH="/var/lib/containers/storage/overlay/8ffaf54cc6e5d8817becb5b3b92cb61409ad7ff21d88b4b1982c817d4ad96183/merged/app:/var/lib/containers/storage/overlay/8ffaf54cc6e5d8817becb5b3b92cb61409ad7ff21d88b4b1982c817d4ad96183/merged/usr/local/cuda-12.8/targets/x86_64-linux/lib:/home/dino/llama/libs"
exec "/var/lib/containers/storage/overlay/8ffaf54cc6e5d8817becb5b3b92cb61409ad7ff21d88b4b1982c817d4ad96183/merged/app/llama" bench -m "/home/dino/llama/models/Qwen2.5-14B-Instruct-Q4_K_M.gguf" -p 512 -n 128 -r 3 -ngl 99 "$@"
