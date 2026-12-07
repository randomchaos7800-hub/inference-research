cd ~
./stop.sh >/dev/null
for cfg in "$@"; do c=${cfg%:*}; k=${cfg#*:}
 echo "##### ctx=$c ncmoe=$k"
 ./srv.sh s_${c}_$k $c $k | tail -1
 if pgrep -f "[a]pp/llama server" >/dev/null; then python3 cli.py short 64 1 | grep -E "run|clocks"; python3 cli.py long 16 1 | grep -E "run"; ./stop.sh; else grep -E -i "error|failed|out of memory" q4logs/s_${c}_$k.log | head -3 | cut -c1-200; fi
 sleep 3
done
