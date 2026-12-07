cd ~
MT="-md /home/dino/llama/models/qwen4/MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf --spec-type draft-mtp --spec-draft-n-max 2"
for cfg in "$@"; do c=${cfg%:*}; k=${cfg#*:}
 echo "##### MTP ctx=$c ncmoe=$k"
 ./srv.sh m_${c}_$k $c $k $MT | tail -1
 if pgrep -f "[a]pp/llama server" >/dev/null; then python3 cli.py short 64 1 | grep -E "run|clocks"; python3 cli.py long 16 1 | grep -E "run"; ./stop.sh; else grep -E -i "error|failed|out of memory|unknown|invalid" q4logs/m_${c}_$k.log | head -4 | cut -c1-200; fi
 sleep 3
done
