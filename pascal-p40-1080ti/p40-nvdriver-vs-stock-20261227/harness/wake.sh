#!/bin/bash
# on the bench: wake the P40 with one 256-token reply (30B, llama.cpp), close it, then 90 s of idle. no nvidia-smi at any point
V=$1; OF=$HOME/GPU_OWNER; TAG="0b:00.0: home3 wake test"; S=/sys/bus/pci/devices/0000:0b:00.0; H=$(echo $S/hwmon/hwmon*)
[[ $(grep -c . $OF) = 1 ]] || { cat $OF; exit 1; }
exec 9>$HOME/engines/gpu1.flock; flock -n 9 || { echo locked; exit 1; }
O=$HOME/work/p40-kit/wake-$V-$(date +%H%M); mkdir -p $O; echo "$TAG $(date -Is)" >> $OF
( exec 9>&-; echo time,temp,core,mem,uW,mV,util,pstate; while :; do r(){ cat $H/$1 2>/dev/null; }; echo "$(date +%T),$(r temp1_input),$(r gpc_clock_mhz),$(r mem_clock_mhz),$(r power1_average),$(r in0_input),$(r gpu_util_pct),$(r pstate)"; sleep 1; done ) > $O/sens.csv & L=$!
srv(){ pgrep -f "^[^ ]*llama.cpp-p40/build/bin/llama-server .*--port 8093"; }
trap 'p=$(srv); [[ -n "$p" ]] && kill -TERM $p; sleep 1; kill $L 2>/dev/null; sed -i "/^$TAG/d" $OF' EXIT
B=$HOME/llama.cpp-p40/build/bin
sudo -n python3 $HOME/nvdriver/tools/rmapi_namespace_launcher.py --gpu-node 1=/dev/nvidia-rs-rmapi-gpu1 --bdf 1=0000:0b:00.0 --user 1000:1000 -- env -u GGML_CUDA_P2P LD_LIBRARY_PATH=$B:$HOME/cuda-12.9/targets/x86_64-linux/lib $B/llama-server -m $HOME/models/tom-nemotron35-lightning/nemotron-3.5-lightning-30b-a3b-PF-Q4_1.gguf -ngl 99 -fa on -c 32768 -np 1 -b 2048 -ub 512 -t 8 --jinja --host 127.0.0.1 --port 8093 > $O/server.log 2>&1 9>&- &
for i in $(seq 90); do curl -sf -m 2 127.0.0.1:8093/health >/dev/null && break; sleep 1; done; echo "ready $(date +%T)"
for q in "Explain how a bicycle stays upright. Write several paragraphs."; do curl -s -m 60 127.0.0.1:8093/v1/chat/completions -H 'Content-Type: application/json' -d "{\"messages\":[{\"role\":\"user\",\"content\":\"$q\"}],\"temperature\":0,\"max_tokens\":256,\"ignore_eos\":true,\"chat_template_kwargs\":{\"enable_thinking\":false}}" > $O/reply.json; python3 -c "
import json,sys; d=json.load(open(sys.argv[1])); print('tok/s',round(d['timings']['predicted_per_second'],1),'n',d['timings']['predicted_n']); print(d['choices'][0]['message']['content'][:160])" $O/reply.json; done
p=$(srv); kill -TERM $p; for i in $(seq 30); do [[ -z "$(srv)" ]] && break; sleep 1; done; C=$(date +%T); echo "closed $C"; sleep 90
awk -F, -v c=$C 'NR>1&&$1>c{n++;b=int((n-1)/15);k[b]++;w[b]+=$5;v[b]=$6;s[b]=$3"/"$4" "$8;t[b]=$2}END{for(i=0;i<=5;i++)if(k[i])print i*15"-"(i*15+15)" s after close: W",w[i]/k[i]/1e6,"mV",v[i],s[i],"temp",t[i]}' $O/sens.csv; echo $O
