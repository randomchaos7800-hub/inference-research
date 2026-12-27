#!/bin/bash
cd $HOME/engines/strata-t26
until grep -q "BUILD RC" b85.out; do sleep 2; done; tail -1 b85.out
grep -q "BUILD RC 0" b85.out || { echo "BUILD FAILED, production untouched"; exit 1; }
strings -a nemo/pr11385b/ncx | grep -c NCX_W2_COL; sha256sum nemo/pr11385b/ncx
LIM=200 bash run_85b.sh up plan_85b_cpu.jsonl
bash win_85b.sh
echo GO_DONE
