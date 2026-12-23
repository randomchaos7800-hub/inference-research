#!/bin/bash
cd ~/models/dsv41-1214-gsq
while read -r want f; do
  case "$f" in *0000[2345]-of*|*Engram*) ;; *) continue;; esac
  until grep -q "ok $f" fetch2.log; do grep -q "FAILED $f" fetch2.log && break; sleep 20; done
  got=$(nice -n 10 sha256sum "$f" | cut -d" " -f1)
  [[ "$got" == "$want" ]] && echo "$(date +%T) SHA_OK $f" || echo "$(date +%T) SHA_BAD $f got=$got want=$want"
done < <(sort -k2 SHA256SUMS.hf | awk "/0000[2345]-of/" ; grep Engram SHA256SUMS.hf)
echo "$(date +%T) VERIFY_DONE"
