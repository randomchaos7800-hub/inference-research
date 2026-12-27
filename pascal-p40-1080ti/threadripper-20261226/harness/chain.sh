#!/bin/bash
while pgrep -f "^bash two.sh" >/dev/null; do sleep 0.5; done
cd $HOME/engines/strata-w0; sed 's#^Q4DATA##; s#strata-data/iqnl Q4_TAGS#strata-data/gsq-iq3xxs Q4_TAGS#; s#runs/tr-two#runs/tr-two-iq3xxs#' two.sh > two_iq3.sh; bash two_iq3.sh new:two-01
for m in split default; do timeout 220 $HOME/engines/strata-venv/bin/python -u pair.py $m 30 2>&1 < /dev/null | tail -9; sleep 1; done
echo "CHAIN DONE $(date +%T)"
