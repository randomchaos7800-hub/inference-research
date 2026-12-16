# Qwen3-Coder-Next 80B-A3B on two GTX 1080 Tis: screen-capture demo (2026-12-16)

`coder-next-demo.mp4` (44 s, 1280x720) is one unedited take: the two 1080 Tis on `nvidia_rs` (the open Rust driver), then the planted-bug test from [bench-queue-20261215](../bench-queue-20261215/qwen3-coder-next/) streamed live from llama.cpp, then the model's fix run on the same two calls (prints `4.0` and `0.0`).

- Model: `Qwen_Qwen3-Coder-Next-Q4_K_M.gguf`, llama.cpp-new, 64 GB RAM at DDR4-2933.
- Server: `serve.sh` (`-lm none -ngl 99 -ncmoe 31 -ts 39,9 -c 4096 -ub 256 -fa on`). In the recorded take: decode **30.8 tok/s** (128 tokens), prompt 51 tok/s (prompt cache off), temperature 0. The dry run just before gave 31.0.
- Recording: `record.sh` on cha0tikhome runs Xvfb + xterm + `ssh -t` to the bench and captures with ffmpeg x11grab (ffv1, then OpenH264 at 3 Mb/s). `demo.sh`/`demo.py` are the on-screen script.

**What failed first (same morning):**
1. `--no-mmap`: this llama.cpp build renamed it; it is now `-lm none`.
2. `-ncmoe 30 -ts 39,9 -c 16384` (the fastest llama-bench config, 32.07 tok/s): card 0 ran out of memory allocating the 882 MiB server compute buffer. llama-bench at `-p 512` never needed it.
3. Same with `-c 4096 -ub 256`: still short (855 MiB).
4. `-ncmoe 31` (one more layer's experts in system RAM) loaded, at about 1 tok/s below the bench figure.
