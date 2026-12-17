#!/bin/bash
set -u
C=33135485d074dfb14ae97e65f0c42b35b320fa89
B=https://huggingface.co/AtomicChat/NemoChonk-Nano-95B-A7B-Preview-GGUF/resolve/$C/NemoChonk-Nano-95B-A7B-Preview-MXFP4_MOE
for f in LICENSE.md NemoChonk-Nano-95B-A7B-Preview-MXFP4_MOE-00001-of-00002.gguf NemoChonk-Nano-95B-A7B-Preview-MXFP4_MOE-00002-of-00002.gguf; do
  echo "$(date -Is) start $f"
  curl -fL --retry 5 --retry-delay 10 -C - -o "$f" "$B/$f" || { echo "$(date -Is) FAIL $f"; exit 1; }
done
echo "$(date -Is) download done"
curl -fsL https://huggingface.co/AtomicChat/NemoChonk-Nano-95B-A7B-Preview-GGUF/raw/$C/NemoChonk-Nano-95B-A7B-Preview-MXFP4_MOE.sha256 > SHA256SUMS.upstream
sha256sum -c SHA256SUMS.upstream && echo "$(date -Is) CHECKSUM OK" || echo "$(date -Is) CHECKSUM FAIL"
