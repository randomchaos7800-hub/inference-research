#!/bin/bash
set -u
W=$HOME/work/museq
H=$W/harness
R=$W/runs
LDIR=$W/logs
B=http://127.0.0.1:8097
L(){ echo "$(date -Is) $*" | tee -a $R/seq_muse.log; }

cool_check() {
  for h in /sys/class/hwmon/hwmon*; do
    [ "$(cat $h/name 2>/dev/null)" = "nvdriver" ] || continue
    t=$(cat $h/temp1_input 2>/dev/null || echo 0)
    if [ "$t" -ge 83000 ]; then
      L "THERMAL PAUSE: $(basename $h) at ${t}mC >= 83C; cooling until <72C"
      while true; do
        sleep 10
        hot=0
        for h2 in /sys/class/hwmon/hwmon*; do
          [ "$(cat $h2/name 2>/dev/null)" = "nvdriver" ] || continue
          t2=$(cat $h2/temp1_input 2>/dev/null || echo 0)
          [ "$t2" -ge 72000 ] && hot=1
        done
        [ "$hot" -eq 0 ] && break
      done
      L "THERMAL RESUME"
    fi
  done
}

L "START seq_muse (v2-Q8attn-IQ4NL, 131072 f16 KV, -sm tensor)"
cd $H

cool_check
L "STAGE 1: speed sweep (1K, 32K, 100K, ignore-eos)"
python3 $H/speed.py --port 8097 --corpus $R/corpus-slice.txt --depths 1024,32768,100000 --n-predict 128 --ignore-eos --out $R/speed_muse_decode.jsonl > $LDIR/speed_muse_decode.log 2>&1
L "DONE speed sweep rc=$?"

cool_check
L "STAGE 2a: ab20 think=on (xhigh)"
python3 $H/ab20.py --base $B --kind muse --think on --tag muse_think --out $R/ab20_muse_think.jsonl > $LDIR/ab20_muse_think.log 2>&1
L "DONE ab20-think rc=$?"

cool_check
L "STAGE 2b: ab20 think=off (effort=low)"
python3 $H/ab20.py --base $B --kind muse --think off --tag muse_low --out $R/ab20_muse_low.jsonl > $LDIR/ab20_muse_low.log 2>&1
L "DONE ab20-low rc=$?"

cool_check
L "STAGE 3a: hard12 think=on (xhigh, 16000 cap)"
(cd $H/hard && python3 $H/ab20.py --base $B --kind muse --think on --tag muse_hard_think --out $R/ab20h_muse_think.jsonl --think-tokens 16000) > $LDIR/ab20h_muse_think.log 2>&1
L "DONE hard-think rc=$?"

cool_check
L "STAGE 3b: hard12 think=off (effort=low)"
(cd $H/hard && python3 $H/ab20.py --base $B --kind muse --think off --tag muse_hard_low --out $R/ab20h_muse_low.jsonl) > $LDIR/ab20h_muse_low.log 2>&1
L "DONE hard-low rc=$?"

cool_check
L "STAGE 4: offline-agent replay seed 1 & 2 (native tools, xhigh default)"
for s in 1 2; do
  cool_check
  python3 $H/harness.py --base $B --label muse --seed $s --out $R/replay_muse.jsonl > $LDIR/replay_muse_s$s.log 2>&1
  L "DONE replay-seed$s rc=$?"
done

cool_check
L "STAGE 5: long-context books (6K cap, xhigh default)"
for t in lc1_pride lc2_holmes; do
  cool_check
  python3 $H/lc_run.py --base $B --kind muse --task $H/$t.json --tag muse_$t --out $R/lc_muse.jsonl > $LDIR/lc_muse_$t.log 2>&1
  L "DONE $t rc=$?"
done

# If either 6K-cap book hit length cap with 0/11, also test effort=low
if python3 -c "import json; rs=[json.loads(l) for l in open(\"$R/lc_muse.jsonl\")]; exit(0 if any(r.get(\"finish\")==\"length\" or r.get(\"score\",0)==0 for r in rs) else 1)" 2>/dev/null; then
  L "STAGE 5b: long-context books effort=low (fallback after length cap)"
  for t in lc1_pride lc2_holmes; do
    cool_check
    python3 $H/lc_run.py --base $B --kind muse --think low --task $H/$t.json --tag muse_${t}_low --out $R/lc_muse_low.jsonl > $LDIR/lc_muse_${t}_low.log 2>&1
    L "DONE ${t}_low rc=$?"
  done
fi

L "ALLDONE"
