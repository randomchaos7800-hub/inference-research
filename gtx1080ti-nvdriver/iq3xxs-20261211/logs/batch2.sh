source ~/work/iq3xxs/rows.sh
chk(){ if ! $SSHM 'source ~/engines/lib2.sh; $LCH nvidia-smi -L >/dev/null 2>&1'; then echo "WEDGE after $1: STOP"; exit 9; fi; }
run(){ "$@"; chk "$*"; }
echo BATCH START $(date +%T)
run st_row xxs cfg-iq-xxs2-nomtp.json _2c_nomtp "0 1" 0
run ch_row S $SXS _2c_mtp "" 1
echo BATCH END $(date +%T)
