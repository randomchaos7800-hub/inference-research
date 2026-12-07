P="([a]pp/llama server|[b]in/llama-server)"
sudo pkill -INT -f "$P"; for i in $(seq 1 60); do pgrep -f "$P" >/dev/null || { echo stopped; exit 0; }; sleep 2; done; echo STILL
