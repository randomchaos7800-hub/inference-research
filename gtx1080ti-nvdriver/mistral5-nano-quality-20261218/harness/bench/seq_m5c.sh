#!/bin/bash
cd ~/work/m5q/harness/hard; B=http://127.0.0.1:8097; R=~/work/m5q/runs
L(){ echo "$(date -Is) $*" >> $R/seq_m5.log; }
L C-START
python3 ../ab20.py --base $B --kind mistral --think on --tag m5_hard_think --out $R/ab20h_m5_think.jsonl --think-tokens 16000 > $R/ab20h_m5_think.log 2>&1; L hard-think-done
python3 ../ab20.py --base $B --kind mistral --think off --tag m5_hard_nothink --out $R/ab20h_m5_nothink.jsonl > $R/ab20h_m5_nothink.log 2>&1; L hard-nothink-done
L ALLDONE-C
