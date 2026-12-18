#!/bin/bash
# one "MiB, W" line per card for lmx-submit --sample-cmd; empty watt field when the driver reports [N/A]
tail -n 2 $HOME/engines/logs/smi_cur.log | awk -F", " "\$1==0||\$1==1{w=\$3; gsub(/\\[N\\/A\\]/,\"\",w); print \$2\", \"w}"
