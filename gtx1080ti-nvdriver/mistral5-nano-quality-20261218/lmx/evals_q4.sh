#!/bin/bash
cd ~/work/lmx/m5
L(){ echo "$(date -Is) $*" >> evals_q4.log; }
L start
../lmx eval shard gsm8k --base-url http://127.0.0.1:18099 --model Qwen/Qwen4-35B-A3B --shard 10 --hardware hw.json --max-tokens 6000 --out eval-q4-gsm8k.json --dry-run > eval-q4-gsm8k.out 2>&1; L gsm8k-done
../lmx eval shard arc-challenge --base-url http://127.0.0.1:18099 --model Qwen/Qwen4-35B-A3B --shard 13 --questions 200 --hardware hw.json --max-tokens 6000 --out eval-q4-arc.json --dry-run > eval-q4-arc.out 2>&1; L arc-done
