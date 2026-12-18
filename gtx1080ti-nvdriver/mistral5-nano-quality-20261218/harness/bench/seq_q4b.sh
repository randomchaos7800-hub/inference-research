#!/bin/bash
cd ~/work/m5q/harness; B=http://127.0.0.1:8099; R=../runs
L(){ echo "$(date -Is) $*" >> $R/seq_q4.log; }
while ! grep -q ALLDONE $R/seq_q4.log; do sleep 10; done
L B-START
python3 harness_text.py --base $B --label q4t --seed 1 --effort "" --out $R/replay_q4t.jsonl > $R/replay_q4t_s1.log 2>&1; L replay-text-seed1-rerun-done
cd hard; python3 ../ab20.py --base $B --kind qwen4 --think on --tag q4_hard_think --out ../$R/ab20h_q4_think.jsonl --think-tokens 16000 > ../$R/ab20h_q4_think.log 2>&1; L hard-think-done
python3 ../ab20.py --base $B --kind qwen4 --think off --tag q4_hard_nothink --out ../$R/ab20h_q4_nothink.jsonl > ../$R/ab20h_q4_nothink.log 2>&1; L hard-nothink-done
L ALLDONE-B
