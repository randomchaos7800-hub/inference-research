#!/bin/bash
# waits for the Balanced v3 download, then converts it the way setup does (setup.py qwen4_main_prepare), low priority
set -e; cd ~/work/p40-11866; until grep -q DL_OK dl.log; do pgrep -f 'p40-11866/dl.sh|bash dl.sh' >/dev/null || { echo "download ended without OK"; exit 1; }; sleep 5; done
S=~/models/qwen4-balanced-v3/Qwen4-35B-A3B-Balanced-v3.strata; PLE=~/models/qwen4-balanced-v3/Qwen4-35B-A3B-PLE-Q8_0.gguf; D=~/engines/strata-data/balanced-v3; mkdir -p $D
PY="nice -n 19 $HOME/engines/strata-venv/bin/python"; T=~/work/p40-11866/term/tools
Q4S_ROT=0 $PY $T/qwen4_strata_to_gguf.py --strata $S --hf-dir hf --ple-gguf $PLE --out $D/trunk40.gguf; echo GGUF_OK
$PY $T/iq_pack.py --gguf $D/trunk40.gguf --out $D/pack-trunk40 --compat-bf16; $PY $T/qwen4_strata_pack_fix.py $D/pack-trunk40 --q4s --strata $S; echo PACK_OK
cd term; $PY -c "import sys;sys.path.insert(0,'.');from strata_control import qwen4_family as q;from pathlib import Path as P;q.write_main_profile(P('$D/expert-profile-40x256.bin'),strata_path=P('$S'))"; ls -la $D; echo PREP_OK
