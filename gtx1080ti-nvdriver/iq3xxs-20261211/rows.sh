# source me on cha0tikhome. IQ3_XXS speed rows. DRY-RUN/MEASURE ONLY: never --submit, never lmx-post.py. GPU must be held via bench-gpu take.
source ~/work/lmx/rowlib.sh
O=~/work/iq3xxs; OUT=$O/lmx-runs
MD=/home/dino/llama/models
XXS=$MD/qwen4-gsq-rco/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf
SXS=$MD/qwen4-gsq-rco/Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf
UDM=$MD/qwen4/UD-IQ4_NL/Qwen4-35B-A3B-UD-IQ4_NL-00001-of-00002.gguf
SC4=$MD/qwen4/MTP-1207/mtp-Qwen4-35B-A3B-Q8_0.gguf
CHN=/home/dino/engines/chinook/build-iq3xxs/bin/llama-server
SCC="--host 127.0.0.1 --port 8099 --no-webui -c 32768 -np 1 -t 7"
CHE="LD_LIBRARY_PATH=/home/dino/engines/ucx-prefix/lib:/home/dino/cuda-12.9/targets/x86_64-linux/lib:/home/dino/cuda-12.9/lib64 CHINOOK_HOST_RESERVE_MIB=1024"
HFID="--hf-id unsloth/Qwen4-35B-A3B-GGUF --context-length 32768"
iqrow(){ # TAG WAIT CARDS HWPROFILE "<server cmd>" "<cmd text>" -- lmx-submit args
  local TAG=$1 WAIT=$2 CARDS=$3 HW=$4 SERVER=$5 CMDTXT=$6; shift 7
  echo "$CMDTXT" > $O/cmds/$TAG.txt
  echo "=== ROW $TAG $(date +%T)"
  srvstart $TAG $WAIT -- $SERVER 2>&1 | tail -6
  if ! $SSHM "curl -s -m 3 localhost:8099/health" | grep -q ok; then echo "ROW $TAG: LOAD FAILED"; echo -e "$(date +%T)\t$TAG\tLOAD FAILED" >> $OUT/failed.tsv; $SSHM "tail -n 15 ~/engines/logs/$TAG.summary" | tail -15; srvstop $TAG 2>&1 | grep -E "CUDA OK|WEDGE"; return 1; fi
  tunnel
  python3 ~/work/lmx/lmx-submit.py --base-url http://127.0.0.1:18099 --sample-cmd "$(sampcmd "$CARDS")" --label $TAG --out $OUT \
     --command-file $O/cmds/$TAG.txt --hardware-profile $HW $HFID "$@" 2>&1 | tail -14
  $SSHM "python3 ~/cli2.py short 128 3; python3 ~/cli2.py long 128 4" 2>&1 | tee $O/long/$TAG.txt | tail -12
  $SSHM "grep -a -E 'CHINOOK_PLAN|FNFL.*(conver|resident)|->|expert cache|offload|VRAM|vram' ~/engines/logs/srv_$TAG.log | head -25" > $O/long/$TAG.plan.txt 2>&1
  srvstop $TAG 2>&1 | grep -E "^GPU[01]|log errors|CUDA OK|WEDGE|STILL|Xid|NVRM|END"
}
CHA="--engine-name custom --engine-repo local --engine-commit iq3xxs-native --engine-version main --kv-dtype bf16"
LLA="--engine-name llama.cpp --engine-version 1.1.1-dev --engine-commit a105b19 --flash-attn on --kv-dtype f16 --gpu-layers 99"
STA="--engine-name strata --engine-version 0.2.28 --engine-commit iq3xxs-native --kv-dtype int8 --served-model qwen4-35b-a3b"
SPEC="--spec mtp --spec-num-tokens 2 --mtp-layers 1 --spec-depth-observed"
hwp(){ [ "$1" = 1 ] && echo bench-1x || echo bench-2x; }

ch_row(){ # N(label) MODEL SUF "flags" MTP(1/0)
  local N=$1 M=$2 SUF=$3 FL="$4" MT=$5 SRV A
  if [ "$MT" = 1 ]; then SRV="$CHE $CHN -m $M -md $SC4 $SCC $FL"; A="--split-mode cached-TP $SPEC"; else SRV="$CHE $CHN -m $M $SCC $FL --spec-type none"; A="--split-mode cached-TP"; fi
  iqrow iq_chinook_$N$SUF 900 "0 1" bench-2x "$SRV" "$SRV" -- $CHA --quantization $N $A; }
ll_row(){ # N MODEL SUF "extra flags" MTP
  local N=$1 M=$2 SUF=$3 FL="$4" MT=$5 SRV A=""
  SRV="env LD_LIBRARY_PATH=/home/dino/llama.cpp-src/build/bin:/home/dino/cuda-12.9/targets/x86_64-linux/lib:/home/dino/cuda-12.9/lib64:/home/dino/llama/libs /home/dino/llama.cpp-src/build/bin/llama-server -m $M --host 127.0.0.1 --port 8099 --no-webui -sm layer -ts 1,1 --n-cpu-moe 0 -ngl 99 -fa on -c 32768 -np 1 -t 7 -ot per_layer_token_embd=CPU $FL"
  [ "$MT" = 1 ] && A="$SPEC"
  iqrow iq_llama_$N$SUF 900 "0 1" bench-2x "$SRV" "$SRV" -- $LLA --quantization $N --split-mode layer $A; }
st_row(){ # N CFGNAME SUF CARDS MTP
  local N=$1 C=$2 SUF=$3 CARDS=$4 MT=$5 A="" HW=bench-2x
  [ "$CARDS" = "0" ] && HW=bench-1x
  [ "$MT" = 1 ] && A="$SPEC"
  iqrow iq_strata_$N$SUF 600 "$CARDS" $HW "$STSRV$C" "Strata iq3xxs-native $C" -- $STA --quantization $N --split-mode layer $A; }
STSRV="-C /home/dino/engines/strata/terminal PYTHONNOUSERSITE=1 /home/dino/engines/strata-venv/bin/python -m serve.server --engine strata --host 127.0.0.1 --port 8099 --no-api-key --config /home/dino/engines/"
