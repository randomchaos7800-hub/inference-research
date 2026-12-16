# sFNX: a third-party two-card Pascal engine, on real GTX 1080 Tis -- 2026-12-13 to 12-15

**Context:** Hypo30285 (on X: OrganicHuman2 / Beer_Gut_Boomer) publishes "sFNX", CUDA engines written for two Pascal cards that talk to each other directly over BAR1 peer-to-peer. Their own "1080 Ti" numbers came from Quadro P6000s with VRAM ballooned down. They asked for a run on real 1080 Tis. We ran two of their engines: the Qwen4-35B-A3B "GP102 Race" build (12-13) and the Inkling-2-Mini Pascal build (12-14, rerun 12-15 on a clean clone).

**Answer (short):**
- **Both run unmodified on nvdriver, and their BAR1 P2P transport works on it** (5.7 GB/s card-to-card stores for the Qwen4 build; 4.3-4.4 GB/s ring hops for Inkling). This is the first third-party BAR1 P2P workload we know of that passes on the open driver. Their Inkling build itself prints that multi-GPU BAR1 P2P on GeForce cards needs nvdriver.
- **Qwen4-35B-A3B, two cards:** **101.6 / 114.0 / 115.6 tok/s** on a 300-token story (three runs), against 63.0-67.5 for our production Strata on one card, the same day. Plain decode without drafting 94.8-99.1. Their claimed ~114 tok/s holds on real 1080 Tis. But: the only published weights are an "Uncensored" fine-tune (it answered a car-hotwiring request our base model refuses), it holds about 34 of 46 GB of host RAM, and it runs 32K context.
- **Inkling-2-Mini, two cards:** **149.8 / 150.8 tok/s** (12-14 / 12-15) with their DSpark drafter and settings, 77.1 / 77.4 without drafting, 426-461 tok/s prefill from 512 to 8K tokens, 107.8 decoding after a real 3K-token prompt. One card with experts in RAM: 32 tok/s. The 12-15 clean rebuild reproduced 12-14's output tokens exactly on every config compared.
- Open items reported back: 2 of their 145 unit tests fail (`loop_control` fused vs unfused, T=8) on both days; DSpark output is not token-identical to plain greedy output.

## Qwen4-35B-A3B "GP102 Race", 12-13 ([qwen4-sfnx-report.md](qwen4-sfnx-report.md), logs in [qwen4-sfnx-logs/](qwen4-sfnx-logs/))
- **Weights:** no Q4_K file is published, only Q8_0 (57 GB). We downloaded it (SHA-256 checked) and requantized the routed experts to Q4_K with our llama-quantize following their README, everything else copied as is: 6.17 bits per weight, 43.5 GB, matching their stated 6.17 BPW ([quant-dryrun.log](qwen4-sfnx-logs/quant-dryrun.log), trimmed; [prep.log](qwen4-sfnx-logs/prep.log)). The model is "Qwen4-35B-A3B-Uncensored", a fine-tune, not the base model we serve.
- **Build/run:** `ARCH=61 FNX_MODEL=qwen4_35b FNX_NCARD=2`, CUDA 12.9, g++-14, under nvdriver's namespace launcher with `prlimit --memlock=unlimited`; their `FNX_SKIP_BAR1_CHECK=1` is needed because the 1080 Ti's BAR1 is 256 MiB. Safety review before running: no phone-home, no downloads at run time, front end binds 127.0.0.1. Downtime for production: about 3 minutes.

| Test | sFNX Q4_K, 2 cards | Strata production, 1 card |
|---|---|---|
| Story, 300 tokens, temperature 0 | **101.6 / 114.0 / 115.6** | 63.0 / 65.4 / 67.5 |
| Code answer (`is_prime`) | 145 | 78 |
| ~3.4K-token prefill | 876-877 | 837-864 |
| their `fnx_run`, DFlash2 K=7: code1 / edit1 / prose1 | 139.9 / 202.4 / 117.7 (they claimed 148.3 / 156.1 / - on P6000) | |
| plain decode, no draft: prose1 / code1 | 99.1 / 94.8 | about 55-59 (from an earlier report, not rerun) |

VRAM 8,844 MiB per card at 32K; 22.3 GB of embedding tables locked in host RAM plus a 6.4 GiB host expert cache. Answers checked: 17x23 = 391 and `is_prime` correct on both engines; stories coherent. The 98 GB of model files were deleted afterwards.

## Inkling-2-Mini Pascal sFNX, 12-14 and 12-15 ([inkling2-pascal-1214/](inkling2-pascal-1214/), [inkling2-pascal-1215/](inkling2-pascal-1215/))
- Repo: `github.com/Hypo30285/Inkling-2-Mini-Pascal-sFNX` at `babf3fb` both days (12-15 from a fresh clone). Model `Inkling-2-Mini-Pascal-GP104-Q4_1.gguf` plus their DSpark drafter `dspark-Inkling-2-Mini-Z420-Q8_0.gguf`. Runner scripts: [inkling2-inner.sh](inkling2-pascal-1214/inkling2-inner.sh), [inkling2-1215-inner.sh](inkling2-pascal-1215/inkling2-1215-inner.sh). `ink_run` reports medians of 2-5 runs; prompt for A-G is their 52-token test prompt.

| Config | 12-14 pp / tg tok/s | 12-15 pp / tg tok/s | DSpark acceptance |
|---|---:|---:|---:|
| A: author's command (32K ctx, DSpark) | 403.3 / 130.5 | 413.5 / 128.5 | 46.7% |
| B: their speed settings (64K ctx, `--p-cum 0.45`) | 410.0 / **149.8** | 404.2 / **150.8** | 64.7% |
| C: no DSpark | 408.7 / 77.1 | 422.1 / 77.4 | - |
| D: as B, host-memory ring instead of BAR1 P2P | 364.0 / 139.5 | 379.8 / 140.6 | 64.7% |
| E: 512-token prefill | 460.9 / 68.0 | 448.1 / 68.2 | - |
| F: as B, 512 generated tokens | 387.0 / 150.7 | 420.0 / 152.7 | 66.8% |
| G: one card, experts in RAM | 33.7 / 32.0 | 33.7 / 32.0 | 61.5% |
| H / I: 2K / 8K prefill (12-15 only) | | 455.3 / 426.2 | - |
| J: fact / math / SQL questions, DSpark (12-15) | | tg 89.6 / 149.5 / 133.1 | 45.7 / 61.5 / 62.8% |
| K: same questions, no DSpark (12-15) | | tg 75.8 / 74.9 / 75.8 | - |
| L: real 3,053-token prompt (12-15) | | 429.3 / **107.8** | 60.9% |
| M: one card, fact question (12-15) | | 20.7 / 25.5 | 28.4% |

- Output tokens (`*.tok`) for A, B, C, D, F and G are byte-identical between 12-14 and 12-15. With DSpark (A, B) the tokens differ from no-DSpark (C) from the 16th token on, so DSpark is not exact greedy here.
- Unit tests: 143 passed, 2 failed both days ([unit2.log](inkling2-pascal-1215/unit2.log)): `loop_control fused vs unfused (F32, T=8)` and its in-place variant.
- The answers to the J questions were read by decoding the token files at the time and judged correct; the decoded text was not saved, only the token IDs. Peaks from the 1 Hz `nvidia-smi` trace ([smi.csv](inkling2-pascal-1215/smi.csv)): 71 C; about 8.9 GB per card in the two-card runs, 10.2 GB in the one-card runs.
- A reply to the author with the 12-15 numbers was drafted; drafts are not included here.

## Caveats
- Speeds are each engine's own counters, with their own prompts and settings; the Strata comparison on 12-13 is one card against two and base model against fine-tune, so it is not like for like. It shows what each setup does, not which engine is faster at equal footing.
- Medians of 1-5 runs, one session per config per day.

## Files
- [qwen4-sfnx-report.md](qwen4-sfnx-report.md) -- the 12-13 report, including the safety review
- `qwen4-sfnx-logs/` -- client and prep scripts, `fnx_run` logs, client output, quantization logs (trimmed), window start/end
- `inkling2-pascal-1214/`, `inkling2-pascal-1215/` -- every `ink_run` log, token outputs, unit tests, prompts as token IDs, the run scripts; 12-15 also the `nvidia-smi` trace
