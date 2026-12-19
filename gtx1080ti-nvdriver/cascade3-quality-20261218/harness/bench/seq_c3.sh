#!/bin/bash
# overnight sequence against the running Cascade-3 llama-server on :8097
cd ~/work/c3q/harness; B=http://127.0.0.1:8097; R=../runs
L(){ echo "$(date -Is) $*" >> $R/seq_c3.log; }
L START
python3 ab20.py --base $B --kind cascade --think on --tag c3_think --out $R/ab20_c3_think.jsonl > $R/ab20_c3_think.log 2>&1; L ab20-think-done
python3 ab20.py --base $B --kind cascade --think off --tag c3_nothink --out $R/ab20_c3_nothink.jsonl > $R/ab20_c3_nothink.log 2>&1; L ab20-nothink-done
for s in 1 2; do python3 harness.py --base $B --label c3 --seed $s --out $R/replay_c3.jsonl > $R/replay_c3_s$s.log 2>&1; L replay-native-seed$s-done; done
(cd hard; python3 ../ab20.py --base $B --kind cascade --think on --tag c3_hard_think --out $R/ab20h_c3_think.jsonl --think-tokens 16000 > $R/ab20h_c3_think.log 2>&1; L hard-think-done
 python3 ../ab20.py --base $B --kind cascade --think off --tag c3_hard_nothink --out $R/ab20h_c3_nothink.jsonl > $R/ab20h_c3_nothink.log 2>&1; L hard-nothink-done)
for t in lc1_pride lc2_holmes; do python3 lc_run.py --base $B --kind cascade --task $t.json --tag c3_$t --out $R/lc_c3.jsonl > $R/lc_c3_$t.log 2>&1; L $t-done; done
L ALLDONE
