#!/bin/bash
G=/home/dino/work/stack-cr-backlog/pr1820-logs/gate
$G/gate.sh head /home/dino/work/pr1820-head; echo "head done $(date +%T)" >> $G/progress
$G/gate.sh base /home/dino/work/pr1820-base; echo "base done $(date +%T)" >> $G/progress
echo ALLDONE >> $G/progress
