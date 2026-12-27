#!/bin/bash
# Qwen4 on both cards. $@ = engine:tag ... ; decode only
cd $HOME/engines/strata-w0; O=runs/tr-two; mkdir -p $O; rm -f STOP q4/STOP q4old/STOP; date +%s > t0alone; PY=$HOME/engines/strata-venv/bin/python
systemctl is-active -q llama-qwen4 && { echo "production is up"; exit 1; }
for a in "$@"; do e=${a%%:*}; t=${a#*:}; N=$(date +%H%M%S)-$e-$t; mkdir -p $O/$N; Q4_DATA=$HOME/engines/strata-data/iqnl Q4_TAGS=$t W0_BUDGET_S=1500 $PY two_tr_$e.py --run --out $O/$N --deadline-file t0alone > $O/$N.log 2>&1 < /dev/null; echo "$N $(grep -h 'DECODE_DONE\|ERROR' $O/$N.log | cut -c26-150)"; sleep 1; done
echo TWO DONE
