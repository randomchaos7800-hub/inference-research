#!/bin/bash
cd $HOME/engines/strata-w0
for m in die5-1 die10-1 split-2 die10-2 die5-2; do timeout 200 $HOME/engines/strata-venv/bin/python -u pair.py $m 25 2>&1 < /dev/null | grep -v ready | sed "s/^/$m: /"; done; echo "PIN DONE $(date +%T)"
