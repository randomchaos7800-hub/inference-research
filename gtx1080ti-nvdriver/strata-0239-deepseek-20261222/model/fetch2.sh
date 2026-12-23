#!/bin/bash
# Second pass 2026-12-22 19:20: shards 2-5 again (first copies were corrupt: two curl writers per file after a botched restart) and the Engram resume.
# One writer per file, enforced with flock. Kill with: kill -- -$(cat fetch2.pgid)
set -u
B=https://huggingface.co/ISTA-DASLab/DeepSeek-V4.1-Flash-1214-GSQ-RCO-GGUF/resolve/02631ea947c2548e52b520d72a8fe63d43804bf5
cd ~/models/dsv41-1214-gsq
get() { exec 9>".lock.$1"; flock -n 9 || { echo "$(date +%T) LOCKED $1"; return 1; }
  for try in 1 2 3 4 5 6 7 8; do echo "$(date +%T) get $1 (try $try)"; curl -fL --retry 5 -C - -o "$1" "$B/$1" -s -S && { echo "$(date +%T) ok $1"; return 0; }; sleep 20; done; echo "$(date +%T) FAILED $1"; return 1; }
export -f get; export B
printf "%s\n" DeepSeek-V4.1-Flash-1214-GSQ-RCO-IQ1_S-0000{2,3,4,5}-of-00005.gguf DeepSeek-V4.1-Flash-1214-Engram-IQ4_NL.gguf | xargs -P 5 -I{} bash -c "get {}"
echo "$(date +%T) DONE2"
