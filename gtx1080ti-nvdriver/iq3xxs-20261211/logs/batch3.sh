source ~/work/iq3xxs/rows.sh
chk(){ if ! $SSHM 'source ~/engines/lib2.sh; $LCH nvidia-smi -L >/dev/null 2>&1'; then echo "WEDGE after $1: STOP"; exit 9; fi; }
quiet(){ for i in $(seq 30); do $SSHM 'pgrep -x "llama-server|strata|strata-host" >/dev/null || pgrep -f "serve.server" >/dev/null' || break; sleep 3; done; sleep 10; }
run(){ quiet; "$@"; chk "$*"; }
echo BATCH START $(date +%T)
run ch_row S $SXS _2c_mtp "" 1
run st_row xxs cfg-iq-xxs2-nomtp.json _2c_nomtp "0 1" 0
echo BATCH END $(date +%T)
