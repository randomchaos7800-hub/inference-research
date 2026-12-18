#!/bin/bash
# On-screen script for the video (runs on the bench, inside the recorded terminal).
B="\033[1m"; Y="\033[33m"; D="\033[2m"; R="\033[0m"
type_cmd(){ printf '\033[32m$\033[0m '; for ((i=0;i<${#1};i++)); do printf '%s' "${1:i:1}"; sleep 0.025; done; echo; sleep 0.3; eval "$1"; echo; sleep 1.2; }
clear; sleep 0.6
type_cmd "lspci | grep -i 'vga.*1080' | sed 's/.*: NVIDIA Corporation //'"
printf "${B}${Y}Mistral 5 Nano${R}${B} (95B MoE, MXFP4) on ${Y}Strata${R}${B}, our Pascal sm_61 build${R}\n${D}two 2017 GTX 1080 Tis + system RAM, open-source nvdriver${R}\n\n"; sleep 2.6
python3 -I ~/mistral-video/demo.py
sleep 5
