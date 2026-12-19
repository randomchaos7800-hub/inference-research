#!/bin/bash
R=$HOME/work/c3q/runs
L(){ echo "$(date -Is) $*" >> $R/seq_c3.log; }
until grep -q ALLDONE-C $R/seq_c3.log; do sleep 15; done
cd ~/work/c3q/harness; L D-START
python3 speed.py --corpus $R/corpus-slice.txt --depths 1024,32768,100000 --n-predict 128 --ignore-eos --out $R/speed_c3_decode.jsonl > $R/speed_c3_decode.log 2>&1; L speed-decode-done
L ALLDONE-D
