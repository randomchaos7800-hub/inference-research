#!/bin/bash
while pgrep -f "^bash chain.sh" >/dev/null; do sleep 0.5; done
cd $HOME/engines/strata-w0; O=runs/tr-alone; mkdir -p $O; rm -f STOP q4/STOP q4old/STOP; date +%s > t0alone; PY=$HOME/engines/strata-venv/bin/python; n=0
for a in new old new; do n=$((n+1)); mkdir -p $O/$n-$a; Q4_DATA=$HOME/engines/strata-data/iqnl Q4_TAGS=one-mtp W0_BUDGET_S=900 $PY alone_tr_$a.py --run --out $O/$n-$a --deadline-file t0alone > $O/$n-$a.log 2>&1 < /dev/null; echo "$n-$a $(grep -h 'DECODE_DONE\|ERROR' $O/$n-$a.log | cut -c26-150)"; sleep 1; done; echo ALONE DONE
