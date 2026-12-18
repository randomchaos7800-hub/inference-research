#!/bin/bash
cd ~/work/lmx/m5
L(){ echo "$(date -Is) $*" >> evals.log; }
L start
../lmx eval shard gsm8k --base-url http://127.0.0.1:18097 --model mistralai/NemoChonk-Nano-95B-A7B-Preview --hardware hw.json --max-tokens 6000 --out eval-gsm8k.json --submit > eval-gsm8k.out 2>&1; L gsm8k-done
../lmx eval shard arc-challenge --base-url http://127.0.0.1:18097 --model mistralai/NemoChonk-Nano-95B-A7B-Preview --hardware hw.json --questions 200 --max-tokens 6000 --out eval-arc.json --submit > eval-arc.out 2>&1; L arc-done
