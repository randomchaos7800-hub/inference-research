#!/bin/bash
set -u
W=$HOME/work/museq
H=$W/harness
R=$W/runs
LDIR=$W/logs
B=http://127.0.0.1:8097
L(){ echo "$(date -Is) $*" | tee -a $R/seq_muse.log; }

L "STAGE 5 (rerun, fixed loop var): long-context books (6K cap, xhigh default)"
for bk in lc1_pride lc2_holmes; do
  python3 $H/lc_run.py --base $B --kind muse --task $H/$bk.json --tag muse_$bk --out $R/lc_muse.jsonl > $LDIR/lc_muse_$bk.log 2>&1
  L "DONE $bk rc=$?"
done

if python3 -c "import json; rs=[json.loads(l) for l in open(\"$R/lc_muse.jsonl\")]; exit(0 if any(r.get(\"finish\")==\"length\" or r.get(\"score\",0)==0 for r in rs) else 1)" 2>/dev/null; then
  L "STAGE 5b: long-context books effort=low (6K cap)"
  for bk in lc1_pride lc2_holmes; do
    python3 $H/lc_run.py --base $B --kind muse --think low --task $H/$bk.json --tag muse_${bk}_low --out $R/lc_muse_low.jsonl > $LDIR/lc_muse_${bk}_low.log 2>&1
    L "DONE ${bk}_low rc=$?"
  done
fi
L "STAGE5_DONE"
