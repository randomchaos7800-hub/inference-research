source ~/work/iq3xxs/rows.sh
chk(){ if ! $SSHM 'source ~/engines/lib2.sh; $LCH nvidia-smi -L >/dev/null 2>&1'; then echo "WEDGE after $1: STOP"; exit 9; fi; }
run(){ "$@"; chk "$*"; }
echo BATCH START $(date +%T)
run st_row xxs cfg-iq-xxs2.json _2c "0 1" 1
run ch_row UD $UDM _2c_mtp "" 1
run ch_row XXS $XXS _2c_mtp "" 1
run ch_row XXS $XXS _2c_nomtp "" 0
run ch_row XXS $XXS _1c_mtp "--fnfl-single-card 0" 1
run ll_row UD $UDM _2c_nospec "" 0
run ll_row XXS $XXS _2c_nospec "" 0
run ll_row XXS $XXS _2c_mtp "--spec-type draft-mtp --spec-draft-n-max 3" 1
run st_row ud cfg-iq-ud2.json _2c_mtp "0 1" 1
run st_row xxs cfg-iq-xxs2-nomtp.json _2c_nomtp "0 1" 0
run st_row xxs cfg-iq-xxs1.json _1c_mtp "0" 1
run st_row ud cfg-iq-ud1.json _1c_mtp "0" 1
echo BATCH END $(date +%T)
