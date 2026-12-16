#!/bin/bash
# Record the demo: virtual 1280x720 screen on home, xterm running the bench demo over ssh, ffmpeg captures it.
set -u
OUT=${1:-$HOME/work/coder-video/coder-next-demo.mp4}
DSP=:55
Xvfb $DSP -screen 0 1280x720x24 -nolisten tcp & XP=$!
sleep 2
ffmpeg -loglevel error -y -f x11grab -draw_mouse 0 -video_size 1280x720 -framerate 30 -i $DSP -c:v ffv1 "$OUT.raw.mkv" & FP=$!
sleep 1
DISPLAY=$DSP xterm -maximized +sb -fa 'DejaVu Sans Mono' -fs 13 -bg '#101418' -fg '#e6e6e6' -bc -b 24 \
  -xrm 'XTerm*borderWidth:0' -e ssh -t cha0tikbench 'bash ~/coder-video/demo.sh'
sleep 1; kill -INT $FP; wait $FP; kill $XP
# x11grab may need a known-good encoder; final file is faststart for phones/X
ffmpeg -loglevel error -y -i "$OUT.raw.mkv" -c:v libopenh264 -b:v 3M -pix_fmt yuv420p -movflags +faststart "$OUT" && rm -f "$OUT.raw.mkv"
ls -la "$OUT"
