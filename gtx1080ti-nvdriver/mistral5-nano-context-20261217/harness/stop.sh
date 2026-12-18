#!/bin/bash
P=$(ps -eo pid,comm | awk '$2=="llama-server"{print $1}'); [ -n "$P" ] && sudo -n kill -TERM $P
for k in $(seq 1 30); do ps -eo pid,comm | awk '$2=="llama-server"{f=1} END{exit !f}' || { echo stopped; exit 0; }; sleep 1; done; echo "still running"
