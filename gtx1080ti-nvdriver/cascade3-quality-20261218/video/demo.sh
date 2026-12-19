#!/bin/bash
# On-screen script for the video (runs on the bench, inside the recorded terminal).
B="\033[1m"; Y="\033[33m"; D="\033[2m"; R="\033[0m"
type_cmd(){ printf '\033[32m$\033[0m '; for ((i=0;i<${#1};i++)); do printf '%s' "${1:i:1}"; sleep 0.025; done; echo; sleep 0.3; eval "$1"; echo; sleep 1.2; }
clear; sleep 0.6
type_cmd "lspci | grep -i 'vga.*1080' | sed 's/.*: NVIDIA Corporation //'"
printf "${B}${Y}NVIDIA Nemotron-Labs Cascade-3 30B-A3B${R}${B} (our Q4_K_M GGUF) on ${Y}llama.cpp${R}\n${D}two 2017 GTX 1080 Tis + system RAM, open-source nvdriver${R}\n\n"; sleep 4
python3 -I ~/cascade3-video/demo.py
sleep 9
