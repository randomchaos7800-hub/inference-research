#!/bin/bash
# Qwen4 baseline window: production Strata config on card 1, 128K ctx
cd ~/work/m5q/harness; B=http://127.0.0.1:8099; R=../runs
L(){ echo "$(date -Is) $*" >> $R/seq_q4.log; }
L START
python3 ab20.py --base $B --kind qwen4 --think on --tag q4_think --out $R/ab20_q4_think.jsonl > $R/ab20_q4_think.log 2>&1; L ab20-think-done
python3 ab20.py --base $B --kind qwen4 --think off --tag q4_nothink --out $R/ab20_q4_nothink.jsonl > $R/ab20_q4_nothink.log 2>&1; L ab20-nothink-done
for s in 1 2; do
  python3 harness.py --base $B --label q4 --seed $s --out $R/replay_q4.jsonl > $R/replay_q4_s$s.log 2>&1; L replay-native-seed$s-done
  python3 harness_text.py --base $B --label q4t --seed $s --effort "" --out $R/replay_q4t.jsonl > $R/replay_q4t_s$s.log 2>&1; L replay-text-seed$s-done
done
for t in lc1_pride lc2_holmes; do python3 lc_run.py --base $B --kind qwen4 --task $t.json --tag q4_$t --out $R/lc_q4.jsonl > $R/lc_q4_$t.log 2>&1; L $t-done; done
L ALLDONE
