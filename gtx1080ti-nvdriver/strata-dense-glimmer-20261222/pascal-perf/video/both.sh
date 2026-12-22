#!/bin/bash
B=/home/dino/engines/strata-glimmer-pr; V=/tmp/glimmer-video
$V/take.sh before $B/var/main61/strata-glimmer "BEFORE: stock Strata 0.2.38 (sm_61 build)  ·  Muse Glimmer 1.5 30B IQ2_XS  ·  one GTX 1080 Ti" 500
sleep 3
$V/take.sh after $B/var/comb61/strata-glimmer "AFTER: Pascal fixes  ·  Muse Glimmer 1.5 30B IQ2_XS  ·  same GTX 1080 Ti" 500
