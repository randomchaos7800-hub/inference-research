#!/bin/bash
# DeepSeek V4.1 Flash 1017 GSQ-RCO Coder (ISTA-DASLab) IQ2_XXS backbone + Engram IQ4_NL. Resumable (curl -C -).
set -u
B=https://huggingface.co/ISTA-DASLab/DeepSeek-V4.1-Flash-1017-GSQ-RCO-Coder-GGUF/resolve/main
cd ~/models/dsv41-coder
for f in IQ2_XXS/DeepSeek-V4.1-Flash-1017-GSQ-RCO-Coder-IQ2_XXS-0000{1,2,3,4,5}-of-00006.gguf DeepSeek-V4.1-Flash-Engram-IQ4_NL.gguf chat_template.jinja README.md; do
  for try in 1 2 3 4 5; do
    echo "$(date +%T) get $f (try $try)"
    curl -fL --retry 5 -C - -o "$(basename "$f")" "$B/$f" -s -S && break
    sleep 30
  done
done
ln -sf DeepSeek-V4.1-Flash-Engram-IQ4_NL.gguf DeepSeek-V4.1-Flash-1017-GSQ-RCO-Coder-IQ2_XXS-00006-of-00006.gguf
echo "$(date +%T) DONE"; ls -la
