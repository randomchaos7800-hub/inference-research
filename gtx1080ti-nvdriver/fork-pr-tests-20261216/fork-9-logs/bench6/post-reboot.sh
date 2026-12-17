#!/bin/bash
# After the PR #6 wedge + reboot: confirm production, one read-only base-diag cycle, restore production.
set -u; source ~/candidate-20261214/lib.sh; T=$HOME/test-fork6r; cd $T
OPTS=(runtime_engines=1 'pci_target=*' driver_version=580.178.04)
PY=$HOME/torch-venv/bin/python; PROD=3cc7b59e2148b303a0916675ad0eb4ac8737725b
cur() { sudo xxd -p /sys/module/nvidia_rs/notes/.note.gnu.build-id 2>/dev/null | tr -d '\n' | tail -c 40; }
smoke() { timeout -k 5 120 "${L[@]}" $PY $HOME/candidate-20261214/smoke.py > $T/$1.out 2>&1; grep -E 'devices|card|peer|SMOKE|expected' $T/$1.out; }
fix_prod() { echo "[$(ts)] ensure production"; if [ "$(cur)" != $PROD ]; then [ -d /sys/module/nvidia_rs ] && unload; load_ko prod; fi; }
trap 'fix_prod; echo "final: $(cur) tainted=$(cat /proc/sys/kernel/tainted)"' EXIT
sha256sum basediag.ko | tee -a SHA256SUMS; /sbin/modinfo -F vermagic basediag.ko
~/bin/bench-gpu take claude "fork PR #6 rerun: post-reboot check + one read-only base diagnostic cycle" || exit 1
echo "== prod after reboot: $(cur)"; smoke prod-postreboot
unload || exit 1
T0=$(date +%s); load_ko $T/basediag.ko || exit 1; sleep 4; smoke basediag; sleep 2; unload; echo "unload rc=$?"
sudo journalctl -k -o short-precise --since "@$T0" > $T/basediag-journal.txt
grep -E 'note 4c470(f1[0-2]|f0[1-2]|031|032|033|034) ' $T/basediag-journal.txt | sed 's/^.*kernel: //'
echo "tainted=$(cat /proc/sys/kernel/tainted) D=[$(ps -eLo stat,comm | awk '$1 ~ /^D/')]"
T0=$(date +%s); load_ko prod; sleep 4; smoke prod-final
sudo journalctl -k -o short-precise --since "@$T0" > $T/prod-final-journal.txt
~/bin/bench-gpu free --resume; sleep 30; curl -s -m 10 http://10.0.0.20:8040/health; echo; ~/bin/bench-gpu status
