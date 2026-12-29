#!/bin/bash
# hard stop at 1400 s; the 95B needs about 51 s to start, so it is back inside 25 minutes
cd ~/work/q8q4; S=${1:-$PWD/q8q4.sh} B=${2:-$PWD/back.sh} L=${3:-1400}
exec systemd-run --user --unit=q8q4-test --collect -p WorkingDirectory=$PWD -p RuntimeMaxSec=$L -p TimeoutStopSec=15 -p StandardOutput=append:$PWD/out.log -p StandardError=append:$PWD/out.log -p ExecStopPost="systemd-run --user --collect -p StandardOutput=append:$PWD/out.log -p StandardError=append:$PWD/out.log bash $B" bash $S
