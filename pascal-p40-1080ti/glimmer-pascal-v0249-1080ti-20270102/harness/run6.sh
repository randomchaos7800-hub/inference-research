#!/bin/bash
# run.sh CARD ARMFILE : arms one after another on one card, under its lock. Arm line: TAG MODEL [key=val ...]
C=$1; L=gpu2; [[ $C == 0b ]] && L=gpu1
exec 9>~/engines/$L.flock; flock -w 600 9 || { echo "$C locked"; exit 1; }
cd ~/work/g0102; while read -r t rest; do [[ -z $t || $t == \#* ]] && continue
 [[ $t == WAITQ4 ]] && { echo "waiting for the Q4 file $(date +%T)"; timeout 900 bash -c 'until grep -q QDONE q.log; do sleep 2; done' 9>&-; grep -q 638bff03d01a73b9a6efb869f8044e629f42664e947d1fc41956cdc192d584fa q.log || { echo "Q4 checksum not OK"; break; }; continue; }
 [[ 10#$(date +%H%M) -ge 555 ]] && { echo "TIME UP before $t"; continue; }
 echo "== $t $(date +%T)"; timeout 660 python3 gl5.py $t $C $rest 2>&1; done < $2; echo "FINISHED $C $(date +%T)"
