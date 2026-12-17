# llama.cpp `-ub` sweep with `-ncmoe` on two GTX 1080 Tis (2026-12-16)

**Question (from Nauta, [@i_wanna_trip](https://x.com/i_wanna_trip)):** on their AMD 2019 card, llama.cpp `-ub 1024` beat the default `-ub 512` by 13-20% in *generation* with `-ncmoe`, even while spilling about 0.86 GiB out of VRAM. They suspect a crossover by model size. Does that happen on Pascal?

**Answer:** not here. On two MoE models (35B and 80B) with experts partly in system RAM, **generation did not move with `-ub`**: in the two 3-round sweeps every setting from 256 to 2048 sits within ±1.5% of `-ub 512`, inside the run-to-run noise (0.4-3.7%). **Prompt processing scales strongly with `-ub`**: against 512, `-ub 1024` is +31% (35B) / +43% (80B), and `-ub 2048` is +57% / +85%. No crossover between the two model sizes, and no setting failed to load. One difference from Nauta's setup: nothing spilled here (CUDA on these cards errors out instead of spilling), so this does not test the spill case.

Measured with Nauta's script, [`kit/nauta_kit.py`](https://github.com/nauta-project/nauta/blob/03af6905d0aad6645af820d30580f8f48df24dae/kit/nauta_kit.py) from [nauta-project/nauta](https://github.com/nauta-project/nauta) (commit `03af690`, Apache-2.0), run unmodified with a longer arm list (below). Thanks to Nauta for the kit and the question.

## Setup

- Bench box (`cha0tikbench`): 2x EVGA GTX 1080 Ti 11 GB (PCIe 3.0 x8/x8), i7-9700K, 64 GB DDR4-2933, openSUSE Tumbleweed, nvdriver `nvidia_rs` with NVIDIA 580.178.04 userspace. CUDA programs start through nvdriver's namespace launcher (`harness/llama-server-ns`).
- llama.cpp `aa16847` (2026-12-07, local CUDA 12.9 build, the one used for the Coder-Next video).
- Common flags on every load: `-lm none -ngl 99 -b 2048 -fa on -t 7 -np 1 -fit off -lv 4`. Only `-ub` changes. `-fit off` because this build's default `--fit on` may adjust unset arguments; `-lv 4` makes llama.cpp print its per-card memory breakdown on exit, which is where the VRAM column comes from (no extra process polling the GPU during runs).
- Models and placement:
  - **Qwen4-35B-A3B UD-IQ4_NL** (31 GB): `-ncmoe 12 -ts 3,2`, `-c 16384`, prompt depth 8000 (the kit's defaults). About 8 GB used per card, 2.7-3.3 GB free on each at every `-ub`.
  - **Qwen3-Coder-Next 80B-A3B Q4_K_M** (48.7 GB): `-ncmoe 34 -ts 41,7`, `-c 4096`, depth 3000. Fits `-ub 2048` with 1.3 GB free on card 0.
  - Also, one round only: Coder-Next at the video's serving config `-ncmoe 31 -ts 39,9` (the tightest fit; card 0 down to 480 MiB free at `-ub 2048`).

## Method

Nauta's kit starts `llama-server` itself for each arm, waits for `/health`, sends a discarded warm-up, then measures **decode at empty context** (median of 3 x 128 tokens, `ignore_eos`, temperature 0), **prefill** of a fixed filler prompt at the given depth (no cache), and **decode at that depth** (median of 2 x 64 tokens with the prompt cached). The server is stopped after each arm.

The kit's own design is 4 loads: `-ub 512` control, 1024 test, 512 again as an A/A control, 1024 again. We needed four settings, so `harness/sweep.py` imports the kit from its path and replaces only its `ARMS` list with 3 interleaved rounds, each in a different order:

```
round 1: 512 1024 256 2048
round 2: 2048 256 1024 512
round 3: 1024 512 2048 256
```

All measurement code is the kit's. Its closing one-line summary expects the 4-arm layout, so it printed "Some loads failed" after each run; that line is wrong for this arm list (all 28 loads were `ok`) and the numbers come from `harness/analyze.py` reading the result JSON. "Spread" is (max - min) / mean over the 3 rounds; the A/A noise in Nauta's sense is the `-ub 512` spread (1.8% and 2.1%). Model files were read into RAM before the first load (`-lm none`); every arm is warm.

The kit was read in full before running: it talks only to `127.0.0.1`, writes only its result JSON and log folder, and stops only the server it started. Nothing is uploaded. It ran with `python3 -I`.

## Results

Medians over the rounds; each round's value is itself the kit's median of its samples. "vs 512" compares medians.

**Qwen4-35B-A3B UD-IQ4_NL, `-ncmoe 12 -ts 3,2`, 3 rounds**

| -ub | decode, empty ctx (tok/s) | spread | prefill 8000 (tok/s) | spread | decode at 8000 | vs 512: decode / prefill | VRAM used card 0 / card 1 MiB (free) |
|---|---|---|---|---|---|---|---|
| 256 | 42.67 | 3.7% | 440 | 0.3% | 42.94 | -1.4% / -32.3% | 7656 (3278) / 7797 (3188) |
| 512 | 43.29 | 1.8% | 649 | 2.9% | 41.92 | 0 / 0 | 7701 (3234) / 7858 (3108) |
| 1024 | 43.59 | 2.4% | 853 | 0.8% | 42.63 | +0.7% / **+31.3%** | 7790 (3144) / 7980 (2984) |
| 2048 | 42.77 | 3.3% | 1016 | 1.7% | 41.78 | -1.2% / **+56.5%** | 8050 (2882) / 8224 (2708) |

**Qwen3-Coder-Next 80B-A3B Q4_K_M, `-ncmoe 34 -ts 41,7`, 3 rounds**

| -ub | decode, empty ctx (tok/s) | spread | prefill 3000 (tok/s) | spread | decode at 3000 | vs 512: decode / prefill | VRAM used card 0 / card 1 MiB (free) |
|---|---|---|---|---|---|---|---|
| 256 | 28.43 | 0.4% | 125 | 0.2% | 28.13 | +0.1% / -38.0% | 9548 (1436) / 6482 (4502) |
| 512 | 28.42 | 2.1% | 201 | 0.1% | 28.18 | 0 / 0 | 9563 (1408) / 6544 (4428) |
| 1024 | 28.46 | 1.1% | 287 | 0.4% | 28.05 | +0.2% / **+42.9%** | 9593 (1370) / 6669 (4294) |
| 2048 | 28.33 | 1.7% | 373 | 0.2% | 28.05 | -0.3% / **+85.3%** | 9653 (1278) / 6919 (4012) |

**Qwen3-Coder-Next, serving config `-ncmoe 31 -ts 39,9`, 1 round (no noise estimate)**

| -ub | decode, empty ctx | prefill 3000 | decode at 3000 | vs 512: decode / prefill | VRAM used card 0 / card 1 MiB (free) |
|---|---|---|---|---|---|
| 256 | 29.84 | 135 | 29.48 | +3.1% / -37.6% | 10346 (638) / 8408 (2576) |
| 512 | 28.94 | 216 | 29.30 | 0 / 0 | 10361 (610) / 8470 (2502) |
| 1024 | 29.61 | 306 | 29.29 | +2.3% / +42.0% | 10391 (572) / 8595 (2368) |
| 2048 | 29.76 | 397 | 29.32 | +2.8% / +84.3% | 10451 (480) / 8846 (2086) |

The +2-3% decode figures in this single round are inside the noise: the 512 load's three samples alone ran 27.23-29.48, and decode at depth 3000 is flat (29.29-29.48).

**Reading it:**
- Generation: no effect of `-ub` on either model, at either depth. On a single-token decode step `-ub` does not change the work, so this is what we expected for a setup that fits; Nauta's gain may come from how their backend handles the spilled 0.86 GiB, which this run cannot test.
- Prefill: larger `-ub` is better all the way to 2048 on both models, and gains more on the 80B (likely because more of its expert weights sit on the CPU side, so each larger micro-batch amortizes more of that work; not measured separately). Prefill noise is under 3%, so these are well outside it.
- VRAM cost of going 512 -> 2048: +350 / +366 MiB (35B), +90 / +375 MiB (80B), per card.
- Crossover by size: none in generation between 35B and 80B; the prefill gain grows with size.

## Failures

None. All 28 kit loads finished `ok`. Expected but did not happen: the 12-16 video notes had the Coder-Next serving config short of VRAM at `-ub 256` with `-ncmoe 30`; at `-ncmoe 31` every `-ub` up to 2048 loaded with `-fit off` (card 0 down to 480 MiB free). One earlier fit probe (`runs/probes/q4-nc12-ub2048.log`, Qwen4 at `-ts 1,1`, mmap) loaded but left card 1 at 10842 of 11264 MiB, so the split was rebalanced to `-ts 3,2` before the sweep.

## Bench window

`bench-gpu take` at 20:19:43, `bench-gpu free --resume` at 20:44:56 (Pacific); Strata's Qwen4 service was down about 25 minutes and came back healthy (`/health` ok, `loaded: true`).

## Files

- `harness/llama-server-ns`: wrapper the kit was given as `--server` (nvdriver launcher, both cards).
- `harness/sweep.py`: loads the kit by path, swaps in the 3-round arm list, calls the kit's `main()`.
- `harness/run-all.sh`: the three exact invocations. `harness/probe.sh`: the fit probes. `harness/analyze.py`: the tables.
- `runs/<config>/result.json`: the kit's result files (all samples, per-arm status). `runs/<config>/result_logs/`: every `llama-server` log, in run order.
- `runs/run-all.log`: console output. `runs/analysis.md`: analyzer output with per-load samples. `runs/probes/`: fit probe logs.
- `upstream-commit.txt`: the kit's commit and SHA-256 (also in every result JSON under `kit.sha256`). The kit itself is not copied; get it from the link above.
