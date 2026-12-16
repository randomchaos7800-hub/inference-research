# Unsloth fine-tuning on a GTX 1080 Ti (Pascal, sm_61) under nvdriver -- 2026-12-11

**Question:** does Unsloth (LoRA fine-tuning) work on Pascal at all, on the open-source driver?
**Answer:** yes, with a CUDA 12.6 build of PyTorch. Unsloth's default install pulls a CUDA 13.0 PyTorch, which has no Pascal kernels. Qwen3-0.6B LoRA trains at about 710 tokens/s (1.17 steps/s) in 4.6 GiB, fp16 only, no `torch.compile`. 4-bit, GGUF training and GGUF export also work. One card, one small model; nothing larger was tried.

Posted as a data point on [unslothai/unsloth#3868](https://github.com/unslothai/unsloth/issues/3868#issuecomment-7626206807) and on X: <https://x.com/cha0tik/status/2131416860499550560>.

Below is the test report as written that morning. Scripts and logs stayed on the bench (paths in "Artifacts"); they are not copied here.

---


Verdict: WORKS, but only with a Pascal-capable torch build (cu126), not the one Unsloth installs by default.

## Versions (venv ~/engines/unsloth-venv, Python 3.13.18)
unsloth 2026.12.7, unsloth_zoo 2026.12.6, torch 2.14.1+cu126 (bundled CUDA 12.6 libs), triton 3.8.0, transformers 5.18.0, trl 1.19.0, peft 0.22.0, bitsandbytes 0.50.2, xformers 0.0.36 (does not load), driver 580.178.04 via nvidia_rs.

## Gotchas
1. `pip install unsloth` pulls torch 2.14.1+cu130. CUDA 13 dropped Pascal: no sm_61 kernels. Fix: `pip install torch==2.14.1 torchvision --index-url https://download.pytorch.org/whl/cu126` (arch list sm_50..sm_90; sm_60 cubin runs on sm_61).
2. torch 2.13.0+cu129 also has no Pascal: arch list is sm_75, 80, 86, 90, 100, 120. Error: `torch.AcceleratorError: CUDA error: no kernel image is available for execution on the device` (torch warns "GTX 1080 Ti with CUDA capability sm_61 is not compatible"). Use cu126; cu129 is not an option.
3. Triton needs Python.h to build its launcher; bench has no python3-devel. Error: `CalledProcessError ... gcc ... driver.c`. Workaround, no system change: python headers from `uv python install 3.13` into ~/engines/unsloth-pyhdr, then CPATH=...include/python3.13. Or install python313-devel.
4. Launcher needs root: use `sudo env ... python3 rmapi_namespace_launcher.py --gpu-node 0=... --bdf 0=0000:01:00.0 --user 1000:1000 -- cmd`. Wrapper: ~/engines/unsloth-test-run.sh. Env vars must go via `env X=1` after the wrapper (sudo strips them).

## Results (Qwen3-0.6B fp16, LoRA r16 all linear, bs4, seq<=512, alpaca-cleaned 1k, card 0)
- import unsloth OK; Triton kernel compiles and runs on sm_61 (triton add and Unsloth's own kernels).
- Unsloth reports: "GPUs older than Volta (compute capability < 7.0) cannot run torch.compile - training without it"; "Bfloat16 = FALSE"; FA2 none; xformers falls back to PyTorch SDPA. No refusal of Pascal; fp16 only.
- 40 steps, 16-bit LoRA: 1.17 steps/s, ~710 tokens/s (~608 tok/step, padding-free), peak VRAM 4.58 GiB, loss 2.19 to 1.49.
- 4-bit (bnb NF4): 1.07-1.14 steps/s, 4.46 GiB peak. Works on Pascal.
- GGUF export (save_pretrained_gguf q8_0): works. Downloads a prebuilt llama.cpp (b13146) to ~/.unsloth; produced Qwen3-0.6B.Q8_0.gguf.
- Training directly on a GGUF (gguf_file=..., gguf_packed=True, Q8_0): works, 1.12 steps/s, 3.94 GiB.
- offload_layers="auto": accepted and trains (1.10 steps/s, 4.33 GiB), but the 0.6B model fits, so it proves only that the path does not crash. Not stress-tested with a model larger than VRAM. Optimizer-state/disk offload env vars exist (UNSLOTH_OFFLOAD_OPTIMIZER_STATE, UNSLOTH_OFFLOAD_DISK_TO_VRAM); untested. No "engram" feature found beyond parallel/GGUF modules.
- GUI skipped. Qwen4-class / 8 GB claim untested (only 0.6B tried).

## Safety
No dmesg errors, no wedge. Card 1 production untouched; GPU_OWNER unchanged; `verify.sh` HTTP 200 afterwards. Disk 25%.

## Artifacts
venv 9.5G, models/data ~/llama/models/unsloth-test (2.9G), scripts ~/engines/unsloth-{test-run.sh,train.py,t1.py,t2.py}, logs ~/engines/unsloth-*.log, ~/.unsloth (142M), ~/engines/unsloth-pyhdr.
