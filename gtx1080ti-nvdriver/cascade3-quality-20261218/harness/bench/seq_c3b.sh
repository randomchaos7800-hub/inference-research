#!/bin/bash
# follow-up: hard set (the first attempt in seq_c3.sh had a relative-path bug and never ran) + speed. Waits for seq_c3 ALLDONE.
R=$HOME/work/c3q/runs; B=http://127.0.0.1:8097
L(){ echo "$(date -Is) $*" >> $R/seq_c3.log; }
until grep -q ALLDONE $R/seq_c3.log; do sleep 15; done
cd ~/work/c3q/harness/hard
L B-START
python3 ../ab20.py --base $B --kind cascade --think on --tag c3_hard_think --out $R/ab20h_c3_think.jsonl --think-tokens 16000 > $R/ab20h_c3_think.log 2>&1; L hard-think-done
python3 ../ab20.py --base $B --kind cascade --think off --tag c3_hard_nothink --out $R/ab20h_c3_nothink.jsonl > $R/ab20h_c3_nothink.log 2>&1; L hard-nothink-done
cd ~/work/c3q/harness
head -c 520000 ~/work/nano-ctx/runs/corpus.txt > $R/corpus-slice.txt
python3 speed.py --corpus $R/corpus-slice.txt --depths 1024,32768,100000 --out $R/speed_c3.jsonl > $R/speed_c3.log 2>&1; L speed-done
L ALLDONE-B
