#!/bin/bash
cd ~/work/m5q/harness; B=http://127.0.0.1:8097; R=../runs
L(){ echo "$(date -Is) $*" >> $R/seq_m5.log; }
L START
python3 ab20.py --base $B --kind mistral --think off --tag m5_nothink --out $R/ab20_m5_nothink.jsonl > $R/ab20_m5_nothink.log 2>&1; L ab20-nothink-done
for s in 1 2; do python3 harness_text.py --base $B --label m5 --seed $s --out $R/replay_m5.jsonl > $R/replay_m5_s$s.log 2>&1; L replay-seed$s-done; done
for t in lc1_pride lc2_holmes; do python3 lc_run.py --base $B --kind mistral --task $t.json --tag m5_$t --out $R/lc_m5.jsonl > $R/lc_m5_$t.log 2>&1; L $t-done; done
python3 ~/work/nano-ctx/harness/fill.py --port 8097 --corpus ~/work/nano-ctx/runs/corpus.txt --depths 131072 --out $R/fill128k_m5.jsonl --tag strata-128k > $R/fill128k_m5.log 2>&1; L fill128k-done
L ALLDONE
