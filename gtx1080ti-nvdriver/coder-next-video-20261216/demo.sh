#!/bin/bash
# On-screen script for the video (runs on the bench).
B="\033[1m"; Y="\033[33m"; D="\033[2m"; R="\033[0m"
type_cmd(){ printf '\033[32m$\033[0m '; for ((i=0;i<${#1};i++)); do printf '%s' "${1:i:1}"; sleep 0.03; done; echo; sleep 0.4; eval "$1"; echo; sleep 2.5; }
clear; sleep 1
printf "${B}Two 2017 GTX 1080 Tis in a ~\$700 box. Open source Rust driver, not NVIDIA's.${R}\n\n"; sleep 3
type_cmd "lspci -nn | grep -i 1b06"
type_cmd "lsmod | grep -E '^nvidia'"
type_cmd "free -g | head -2"
printf "${D}llama.cpp server, already loaded (80B MoE, Q4_K_M, experts split across both cards and system RAM):${R}\n"
ps -eo args | awk '$1 ~ /llama-server$/' | sed -E 's|^.*/llama-server|llama-server|; s| -t 7.*||; s|-m [^ ]*/|-m |' ; echo; sleep 4
python3 -I ~/coder-video/demo.py
sleep 6
