#!/bin/bash
# Force the bench GPUs back to production 60 minutes after this script starts.
# Frees only when the owner string starts with grok, so a later owner is left alone.
set -u
sleep 3600
owner=$(/usr/local/bin/gpu-owner-ctl status 2>/dev/null || true)
echo "$(date -Is) watchdog owner=$owner"
case "$owner" in
  grok*)
    "$HOME/bin/bench-gpu" free --resume
    echo "$(date -Is) FREED"
    ;;
  *)
    echo "$(date -Is) NOT_GROK"
    ;;
esac
