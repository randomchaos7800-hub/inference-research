#!/bin/bash
G=/home/dino/work/stack-cr-backlog/fork-6-retest-logs/gate
for n in pr6:/home/dino/work/fk6r3-pr6 combo:/home/dino/work/fk6r3-combo pr5:/home/dino/work/fk6r3-pr5 pr7:/home/dino/work/fk6r3-pr7 pr9:/home/dino/work/fk6r3-pr9; do
  N=${n%%:*}; W=${n#*:}
  $G/gate.sh $N $W
  (cd $W && export PATH=$HOME/.cargo/bin:$PATH && bash tools/test_kernel_unit.sh > $G/$N-kernel-unit.log 2>&1; echo "rc=$?" >> $G/$N-kernel-unit.log)
  echo "$N done $(date +%T)" >> $G/progress
done
echo ALLDONE >> $G/progress
