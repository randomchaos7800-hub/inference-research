#!/bin/bash
# PR #8738 test driver (run on home). MEASURE/DRY-RUN ONLY: never --submit. GPU must be held via bench-gpu take.
source ~/work/lmx/rowlib.sh
W=~/work/strata-8738; O=$W/out; mkdir -p $O $W/cmds
T=/home/dino/engines/strata-pr/t8738
declare -A COMMIT=( [A]=7f7dda380ce302f21439c5ad7f94d854f6048afd [B]=2ea93e7dbdf71fe22aeaf211ac383d27c565b6af )
D=/home/dino/engines/strata-data/gsq-iq3xxs
mkcfg(){ # ARM CARDS TAG
  $SSHM "python3 - $1 $2 $3 <<'PY'
import json,sys
arm,cards,tag=sys.argv[1:4]
c=json.load(open('/home/dino/engines/cfg-iq-xxs2.json'))
c['exe']='$T/%s/build-q4lite/strata'%arm
c['gpu']=[1] if cards=='1' else [0,1]
c['env']['STRATA_I8_COUNT']='1'
c['log']='/home/dino/engines/logs/engine_%s.log'%tag
json.dump(c,open('$T/cfg-%s.json'%tag,'w'),indent=1)
PY"
}
session(){ # ARM CARDS ROUND
  local ARM=$1 CARDS=$2 R=$3 TAG=t8738_${1}_${2}c_r$3
  local HW=bench-2x; [ $CARDS = 1 ] && HW=bench-1x
  local CARDLIST="0 1"; [ $CARDS = 1 ] && CARDLIST="1"
  echo "=== SESSION $TAG $(date +%T)"
  mkcfg $ARM $CARDS $TAG
  local SRV="env -C $T/$ARM/terminal PYTHONNOUSERSITE=1 /home/dino/engines/strata-venv/bin/python -m serve.server --engine strata --host 127.0.0.1 --port 8099 --no-api-key --offline --config $T/cfg-$TAG.json"
  echo "$SRV" > $W/cmds/$TAG.txt
  srvstart $TAG 600 -- $SRV 2>&1 | tail -4
  if ! $SSHM "curl -s -m 3 localhost:8099/health" | grep -q ok; then echo "SESSION $TAG: LOAD FAILED"; echo -e "$(date +%T)\t$TAG\tLOAD FAILED" >> $O/failed.tsv; srvstop $TAG 2>&1 | grep -E "CUDA OK|WEDGE"; return 1; fi
  $SSHM "grep -a -E 'layers on the|i8-count' ~/engines/logs/srv_$TAG.log | head -4 | cut -c1-300" > $O/$TAG.i8.txt; cat $O/$TAG.i8.txt
  $SSHM "python3 $T/tclient.py $TAG $T/$TAG.jsonl" 2>&1 | tee $O/$TAG.client.txt | tail -9
  tunnel
  python3 ~/work/lmx/lmx-submit.py --base-url http://127.0.0.1:18099 --sample-cmd "$(sampcmd "$CARDLIST")" --label $TAG --out $O \
     --command-file $W/cmds/$TAG.txt --hardware-profile $HW --hf-id unsloth/Qwen4-35B-A3B-GGUF --context-length 32768 \
     --engine-name strata --engine-version 0.1.76 --engine-commit ${COMMIT[$ARM]} --kv-dtype int8 --served-model qwen4-35b-a3b \
     --quantization GSQ-RCO-IQ3_XXS --split-mode layer --spec mtp --spec-num-tokens 2 --mtp-layers 1 --spec-depth-observed > $O/$TAG.lmx.txt 2>&1
  tail -4 $O/$TAG.lmx.txt
  scp -q cha0tikbench:engines/strata-pr/t8738/$TAG.jsonl $O/ 2>/dev/null
  $SSHM "grep -a -E 'layers on the|i8-count' ~/engines/logs/srv_$TAG.log | tail -2 | cut -c1-300" >> $O/$TAG.i8.txt
  local s; s=$(srvstop $TAG 2>&1 | tee $O/$TAG.stop.txt | grep -E "^GPU[01]|log errors|CUDA OK|WEDGE|STILL|Xid|NVRM|TEMP GUARD")
  echo "$s"
  echo "$s" | grep -q WEDGE && { echo "WEDGE after $TAG - stopping"; exit 9; }
  return 0
}
echo "DRIVER START $(date +%T)"
for R in 1 2 3; do
  if [ $((R%2)) = 1 ]; then ORD="A B"; else ORD="B A"; fi
  for C in 1 2; do for ARM in $ORD; do session $ARM $C $R; done; done
done
echo "DRIVER DONE $(date +%T)"
