#!/bin/bash
# lc variants after the 6000-token cap run hit the cap while thinking (0/11 on both): thinking off, and thinking on with a 16000 cap
R=$HOME/work/c3q/runs; B=http://127.0.0.1:8097
L(){ echo "$(date -Is) $*" >> $R/seq_c3.log; }
until grep -q ALLDONE-B $R/seq_c3.log; do sleep 15; done
cd ~/work/c3q/harness; L C-START
for t in lc1_pride lc2_holmes; do python3 lc_run.py --base $B --kind cascade --think off --task $t.json --tag c3off_$t --out $R/lc_c3_nothink.jsonl > $R/lc_c3off_$t.log 2>&1; L lc-off-$t-done; done
for t in lc1_pride lc2_holmes; do python3 lc_run.py --base $B --kind cascade --max-tokens 16000 --task $t.json --tag c3think16k_$t --out $R/lc_c3_think16k.jsonl > $R/lc_c3think16k_$t.log 2>&1; L lc-think16k-$t-done; done
L ALLDONE-C
