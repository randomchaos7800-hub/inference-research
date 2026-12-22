#!/bin/bash
# take.sh TAG BIN "LABEL" MAXTOK [dry]   One engine load on card 0, one warmup, one recorded (or dry) ask. Run under run_window.
set -u
TAG=$1; BIN=$2; LABEL=$3; MAXTOK=$4; DRY=${5:-}
V=/tmp/glimmer-video; B=/home/dino/engines/strata-glimmer-pr
MODEL=/home/dino/models/muse-glimmer15/gsq/Muse-Glimmer-1.5-30B-GSQ-RCO-IQ2_XS.gguf
PY=/home/dino/engines/strata-venv/bin/python
LIB=$(cat $B/harness/PKG_DIR):/home/dino/cuda-12.9/targets/x86_64-linux/lib
rm -f $V/eng.in $V/eng.out; mkfifo $V/eng.in $V/eng.out
sleep 100000 > $V/eng.in & HOLD=$!
sudo -n /usr/bin/python3 /home/dino/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=0000:01:00.0 --user 1000:1000 -- \
  /bin/bash -c "export CUDA_DEVICE_ORDER=PCI_BUS_ID LD_LIBRARY_PATH=$LIB; exec $BIN --model $MODEL --ctx 32768 --gpus 1 --serve" < $V/eng.in 2> $V/$TAG.engine.log | grep --line-buffered -a "^READY\|^T \|^DONE\|^ERR\|^FAIL\|^INFO" > $V/eng.out &
ENG=$!
exec 9< $V/eng.out
ok=0; while read -t 120 -u 9 line; do [[ "$line" == READY* ]] && { ok=1; break; }; [[ "$line" == FAIL* || "$line" == ERR* ]] && break; done
[[ $ok == 1 ]] || { echo "engine not ready"; kill $HOLD; exit 1; }
exec 9<&-
echo 24 > $V/max_tokens; cp $V/prompt-warm.txt $V/prompt.txt
ASK_TAG=$TAG-warm $PY $V/ask.py --silent || { kill $HOLD; exit 1; }
echo $MAXTOK > $V/max_tokens; cp $V/prompt-main.txt $V/prompt.txt
if [[ -n "$DRY" ]]; then
  ASK_TAG=$TAG $PY $V/ask.py --silent
else
  sed "s|@LABEL@|$LABEL|" $V/tmux.conf.in > $V/tmux.conf
  mkdir -p $V/bin; printf '#!/bin/bash\nexec %s %s/ask.py\n' "$PY" "$V" > $V/bin/ask; chmod +x $V/bin/ask
  rm -f $V/$TAG.done
  tmux -L gvideo kill-session -t demo 2>/dev/null || true
  tmux -L gvideo -f $V/tmux.conf new-session -d -s demo -x 160 -y 45 -c /tmp \
    "PS1='\$ ' PATH=$V/bin:/usr/bin:/bin HISTFILE=/dev/null LANG=C.UTF-8 LC_ALL=C.UTF-8 PYTHONUNBUFFERED=1 ASK_TAG=$TAG ASK_WIDTH=108 bash --noprofile --norc -i"
  tmux -L gvideo split-window -h -l 40 -t demo:0.0 -c /tmp "bash --noprofile --norc $V/mon.sh"
  tmux -L gvideo select-pane -t demo:0.0
  export RECORD_OUTER_LOG=$V/asciinema-outer.log TERM=xterm-256color LANG=C.UTF-8
  python3 $V/record.py $B/venv/bin/asciinema rec -q --overwrite --cols 160 --rows 45 -e TERM -c "tmux -L gvideo attach -t demo" $V/$TAG.cast &
  RP=$!
  for _ in $(seq 1 50); do tmux -L gvideo list-clients -t demo 2>/dev/null | grep -q . && break; sleep 0.2; done
  sleep 1.2
  tmux -L gvideo send-keys -t demo:0.0 'ask' Enter
  for _ in $(seq 1 400); do [[ -f $V/$TAG.done ]] && break; sleep 0.5; done
  sleep 3
  tmux -L gvideo kill-session -t demo 2>/dev/null || true
  wait $RP 2>/dev/null
fi
echo "QUIT" > $V/eng.in; sleep 2; kill $HOLD 2>/dev/null; wait $ENG 2>/dev/null
$PY - <<PYEOF
import json
d=json.load(open("$V/$TAG.json")); print("$TAG", "tok_s=%.2f"%d["tok_s"], "gen", d["generated"], "reason_tokens", d["reason_tokens"], "first_visible_s", d["t_first_visible_s"], "wall", round(d["wall_s"],1), "finish", d["finish"], "acc", d["acc"], d["off"])
PYEOF
