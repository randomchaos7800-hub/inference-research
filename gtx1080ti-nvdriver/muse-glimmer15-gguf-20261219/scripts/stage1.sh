#!/bin/bash
set -euo pipefail
BASE=~/models/muse-glimmer15
LOG=$BASE/logs
mkdir -p $BASE/gguf $BASE/official $LOG

echo "$(date -Is) Waiting for dl-hf.sh to finish..." | tee -a $LOG/stage1.log
while [ ! -f $LOG/hf-dl.end ]; do
  if ! pgrep -f "dl-hf.sh" >/dev/null; then
    echo "$(date -Is) dl-hf.sh not running and no hf-dl.end! Restarting dl-hf.sh..." | tee -a $LOG/stage1.log
    (cd $BASE && ./dl-hf.sh >> $LOG/dl-hf.log 2>&1)
    break
  fi
  sleep 15
done
echo "$(date -Is) HF download finished. Verifying all LFS sha256s..." | tee -a $LOG/stage1.log

python3 - << "PY" | tee $LOG/hf-sha-full-verify.txt
import json, hashlib, os, sys
base = os.path.expanduser("~/models/muse-glimmer15")
d = json.load(open(f"{base}/hf-api.json"))
bad = 0
checked = 0
for s in d["siblings"]:
    fn = s["rfilename"]
    lfs = s.get("lfs")
    path = f"{base}/hf/{fn}"
    if not os.path.exists(path):
        print(f"MISSING {fn}")
        bad += 1
        continue
    if lfs and lfs.get("sha256"):
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(8*1024*1024), b""):
                h.update(chunk)
        got = h.hexdigest()
        want = lfs["sha256"]
        ok = (got == want)
        status = "OK" if ok else "MISMATCH"; print(f"{fn}: {status} {got}")
        if not ok:
            bad += 1
        checked += 1
print(f"VERIFIED={checked} BAD={bad}")
sys.exit(1 if bad else 0)
PY

echo "$(date -Is) Starting official GGUF downloads in background..." | tee -a $LOG/stage1.log
(
  cd $BASE/official
  R_META=916bf4e6737f6e99751310a7d4c569f21da516aa
  F_META=Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf
  H_META=ded20b3bb3e98b9872a53e6e4c59b4b2e4c77d793c9559ac5c534d415addeb91
  until nice -n 10 ionice -c3 curl -sSL -C - --fail -o "$F_META" "https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-GGUF/resolve/$R_META/$F_META"; do sleep 5; done
  echo "$H_META  $F_META" | sha256sum -c - >> $LOG/official-sha-check.txt 2>&1

  R_UNS=ed6648bec6218743a833b54606b4ab8a6fce0d87
  F_UNS=Muse-Glimmer-1.5-30B-UD-Q4_K_XL.gguf
  H_UNS=638bff03d01a73b9a6efb869f8044e629f42664e947d1fc41956cdc192d584fa
  until nice -n 10 ionice -c3 curl -sSL -C - --fail -o "$F_UNS" "https://huggingface.co/unsloth/Muse-Glimmer-1.5-30B-GGUF/resolve/$R_UNS/$F_UNS"; do sleep 5; done
  echo "$H_UNS  $F_UNS" | sha256sum -c - >> $LOG/official-sha-check.txt 2>&1
  date -Is > $LOG/official-dl.done
) > $LOG/official-dl.log 2>&1 &
OFF_PID=$!

echo "$(date -Is) Converting HF BF16 to GGUF..." | tee -a $LOG/stage1.log
t0=$(date +%s)
nice -n 15 ionice -c3 ~/models/cascade3/venv/bin/python ~/llama.cpp-muse/convert_hf_to_gguf.py \
  $BASE/hf --outtype bf16 --outfile $BASE/gguf/Muse-Glimmer-1.5-30B-BF16.gguf \
  > $LOG/convert-bf16.log 2>&1
t1=$(date +%s)
echo $((t1 - t0)) > $LOG/convert-bf16.secs
echo "$(date -Is) BF16 conversion finished in $((t1 - t0))s." | tee -a $LOG/stage1.log

sha256sum $BASE/gguf/Muse-Glimmer-1.5-30B-BF16.gguf | tee $LOG/bf16-sha256.txt

echo "$(date -Is) Running Q4_K_M dry-run and real quantize..." | tee -a $LOG/stage1.log
~/llama.cpp-muse/build/bin/llama-quantize --dry-run \
  $BASE/gguf/Muse-Glimmer-1.5-30B-BF16.gguf $BASE/gguf/Muse-Glimmer-1.5-30B-Q4_K_M.gguf Q4_K_M 6 \
  > $LOG/quant-q4km-dryrun.log 2>&1

t0=$(date +%s)
nice -n 15 ionice -c3 ~/llama.cpp-muse/build/bin/llama-quantize \
  $BASE/gguf/Muse-Glimmer-1.5-30B-BF16.gguf $BASE/gguf/Muse-Glimmer-1.5-30B-Q4_K_M.gguf Q4_K_M 6 \
  > $LOG/quant-q4km.log 2>&1
t1=$(date +%s)
echo $((t1 - t0)) > $LOG/quant-q4km.secs
echo "$(date -Is) Q4_K_M quantize finished in $((t1 - t0))s." | tee -a $LOG/stage1.log
sha256sum $BASE/gguf/Muse-Glimmer-1.5-30B-Q4_K_M.gguf | tee $LOG/q4km-sha256.txt

echo "$(date -Is) Running CPU smoke test on our Q4_K_M..." | tee -a $LOG/stage1.log
nice -n 15 ~/llama.cpp-muse/build/bin/llama-cli \
  -m $BASE/gguf/Muse-Glimmer-1.5-30B-Q4_K_M.gguf -ngl 0 -t 6 -c 2048 -n 64 --temp 0 -st \
  -p "Explain in two sentences why the sky is blue." \
  > $LOG/smoke-q4km.log 2>&1 || true

echo "$(date -Is) Waiting for official GGUF downloads (PID $OFF_PID)..." | tee -a $LOG/stage1.log
wait $OFF_PID
echo "$(date -Is) STAGE1_COMPLETE" | tee -a $LOG/stage1.log
date -Is > $LOG/stage1.done
