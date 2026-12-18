# Mistral 5 Nano in Strata on two GTX 1080 Tis: demo video (2026-12-18)

22.6 s, 1280x720, H.264, 1.8 MB: [mistral-strata-demo.mp4](mistral-strata-demo.mp4) (sha256 in [mistral-strata-demo.mp4.sha256](mistral-strata-demo.mp4.sha256), stills in [frames/](frames/)).

Shows: `lspci` identifying the two GTX 1080 Tis, the model and engine, a plain prompt ("Explain how a carburetor works to a 12 year old. Walk through it step by step, about 200 words."), the answer streaming live from the local Strata server, and the server's own `predicted_per_second` for that request: **41.6 tok/s decode** (294 tokens, reasoning off, `prefill 48 tok/s` on a 30-token prompt is per-request overhead, not a throughput figure). It is the server's number for this one request on a warm expert cache (three untimed warm-up runs before it; other warm runs that session measured 41.8 to 43.7 tok/s; the first, cold run was 31.6 tok/s). It matches the 4K Nauta benchmark above (41.4 to 41.9 tok/s).

## Server (as run, nemochonk-sm61-v2 build)

```
strata-nemochonk --model .../NemoChonk-Nano-95B-A7B-Preview-MXFP4_MOE-00001-of-00002.gguf --ctx 4096 --chunk 256 \
  --gpus 2 --split 20 --cpu-threads 7 --vram-reserve-gb 0.5 --promote 3 --host 127.0.0.1 --port 8096
```

Same flags as the 4K benchmark's `-ub 256` arm. The v2 branch (`nemochonk-sm61-v2`, `906f39c1b`, the Pascal-only upstream PR build, binary sha256 `4cc0a470a24ae52ef08b585488d22b9f7f93a1a42382a7a8d2f42474c143b749`) dropped the `-m` / `-c` / `-ub` aliases of the first port, so the long names are used: `-c` is `--ctx`, `-ub` is `--chunk`. Launched through [strata-server-ns-v2](strata-server-ns-v2) (the benchmark's namespace wrapper pointed at `build-sm61-v2`). Chat endpoint `/v1/chat/completions` with `stream: true`, `reasoning_effort: none`, temperature 0.3, `max_tokens` 420.

## Method

- Recorded on the home machine: Xvfb 1280x720, `xterm -maximized +sb` (title "terminal"), ffmpeg x11grab `-draw_mouse 0` to FFV1, then libopenh264 at 3 Mb/s ([record.sh](record.sh)); the terminal ssh'es to the bench and runs [demo.sh](demo.sh), which calls the streaming client [demo.py](demo.py). The client prints no host, port or credentials. Model load was done before recording.
- Qwen4 downtime for the whole session: 6 min 20 s ([downtime.log](downtime.log): take 05:47:42, free 05:53:46, Qwen4 `/health` loaded: true at 05:54:02; a first launch attempt failed in seconds on the renamed flags).
