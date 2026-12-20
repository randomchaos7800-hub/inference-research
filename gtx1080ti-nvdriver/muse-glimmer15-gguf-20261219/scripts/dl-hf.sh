#!/bin/bash
cd ~/models/muse-glimmer15/hf
R=4bc2b4050e6e7ea0d989131dbe55d7eb5b1a72aa
python3 -I -c "
import json;d=json.load(open(\"../hf-api.json\"))
for s in d[\"siblings\"]:print(s[\"rfilename\"],(s.get(\"lfs\") or {}).get(\"sha256\") or \"-\")" > ../files.txt
while read f h; do
  until nice -n 10 ionice -c3 curl -sSL -C - --fail -o $f https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B/resolve/$R/$f; do sleep 5; done
  if [ "$h" != "-" ]; then echo "$h  $f" | sha256sum -c - >> ../logs/hf-sha-check.txt 2>&1; fi
done < ../files.txt
date > ../logs/hf-dl.end
