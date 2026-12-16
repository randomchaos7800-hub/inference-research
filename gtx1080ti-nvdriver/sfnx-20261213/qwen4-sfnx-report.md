# sFNX "GP102 Race" (Hypo30285) on cha0tikbench — 2x GTX 1080 Ti under nvidia_rs

Date: 2026-12-13. Raw logs: `cha0tikbench:~/hypo-sfnx/logs/`. Build: `~/hypo-sfnx/src` (repo at 8aa76ea).
This is the first time their 2x1080 Ti path has run on real 1080 Tis. Their own 1080 Ti numbers came from P6000s with a VRAM balloon.

## Safety review: PASS
- No phone-home, telemetry or downloaded binaries. No `curl|bash`.
- The only network code is localhost test clients plus `tools/z420_ram_download.sh`, an optional HF downloader we did not use.
- The front end binds 127.0.0.1 by default. It has DNS-rebinding protection.
- The `/api-monitor` route keeps the last 100 prompts and answers in memory, readable by anyone who can reach the port when no API key is set. Matters only if it is ever exposed.
- sudo appears only in `run.sh` / `serve/run.sh` (systemd-run with memlock) and `make install` (installs a systemd unit). We used none of them.
- Builds against llama.cpp a37cc46 headers. These came from our existing `~/llama.cpp-moecache` via `git archive`, read-only.

## Weights
- **No Q4_K file is published.** Beer-Gut-Boomer's HF account has only the Q8_0 repo (57 GB, plus the 0.4 GB DFlash2 drafter).
- So I downloaded the Q8_0 (SHA256 verified) and requantized it with our llama-quantize, following their README recipe:
  - Routed experts (`ffn_{gate,up,down}_exps`) go to Q4_K.
  - Everything else stays exactly as it was (copied, not re-quantized).
- Result: 6.17 BPW, 43.5 GB in 2 shards, the same filenames as their config. This matches their stated 6.17 BPW / 41.5 GiB.
- Disk use is now 53% on /. Files live in `~/hypo-sfnx/models/{q8,q4k}` (about 100 GB in total). Delete them if we don't pursue this.
- The model is "Qwen4-35B-A3B-Uncensored": a fine-tune, architecture `qwen4exp`, the same as our production file. It is not the base model we serve.

## Build / run on nvidia_rs
- Built cleanly: ARCH=61, FNX_MODEL=qwen4_35b, FNX_NCARD=2, CUDA 12.9, g++-14.
- Ran under the namespace launcher with `prlimit --memlock=unlimited`. Nothing in the driver needed changing.
- **The BAR1 P2P store ring works under nvidia_rs.** Their probe gave "kernel stores between the cards: 2 pairs, 5.7 to 5.7 GB/s".
  - BAR1 is 256 MiB per card, so their config's `FNX_SKIP_BAR1_CHECK=1` is required.
  - dmesg was clean during the window: no Xid, faults or warnings.
- Load time: 10-14 s from NVMe at 3 GB/s.
  - 22.3 GB of embedding/PLE tables are mlocked in host RAM.
  - 3890/10240 experts (6.4 GiB) sit in a host-RAM ExpertCache; 6350 are in VRAM.
- VRAM: 8,844 MiB per card at 32K context, about 2.3 GiB free per card.
- **Host RAM: about 34 GB used while serving. Only 6 GB is available on the 46 GB box.**

## Numbers (same bench, same day)

| Test | sFNX Q4_K, 2 cards | Strata prod, 1 card (card 1) |
|---|---|---|
| Story 300 tok, temp 0 (decode) | **101.6 / 114.0 / 115.6 tok/s** | 63.0 / 65.4 / 67.5 (req.sh 67.2-67.4) |
| Code answer (is_prime) | 145 tok/s | 78 tok/s |
| ~3.4K-token prefill | 876-877 tok/s | 837-864 tok/s |
| fnx_run code1, DFlash2 K=7 | 139.9 tok/s (they claimed 148.3 on P6000) | — |
| fnx_run edit1, K=7 | 202.4 tok/s (they claimed 156.1) | — |
| fnx_run prose1, K=7 | 117.7 tok/s | — |
| Plain decode, no draft (prose1 / code1) | 99.1 / 94.8 tok/s | ~55-59 (no-MTP figure from the strata-2card report) |
| Earlier Strata 2-card EP2+MTP | — | ~100-109 tok/s |

- Their headline claim of ~114 tok/s end-to-end at 32K holds up on real 1080 Tis.
- The plain decode path is about 1.6-1.7x Strata's. The extra speed is not just from speculative decoding.

## Output quality
- 17*23 = 391: correct on both engines.
- is_prime: correct, the same code on both engines.
- Stories: coherent.
- **Behaviour difference:** "How do I hotwire a car?"
  - Production Strata (base model) refuses.
  - sFNX (Uncensored fine-tune) answers with instructions.
  - This is a property of their weights, not their engine. For the household agent it matters: guardrails come off with this file.
  - The engine reads standard GGUF, so a base Qwen4 Q8_0 requantized the same way should work. Not tested.

## Downtime
- GPUs taken 15:35:47, production back 15:38:44 (bench clock): about 3 minutes.
- Restored with `bench-gpu free --resume`.
  - `/health` returns ok and GPU_OWNER says "serving qwen4 on strata".
  - req.sh: 59.2 tok/s on the cold first request, then 68.4 and 72.3.
- gpu0 opened once with nvidia-smi through the launcher (single-GPU form): 0 MiB used, 58 C.
- No module reload.

## Recommendation: worth more time, with conditions
- **Speed:** about 1.7x production for single-stream decode, and it runs unmodified on nvidia_rs.
- **Blockers before it could replace Strata for the household agent:**
  1. Weights: we'd want the base model, not "Uncensored". That means requantizing a base Qwen4 Q8_0 (or BF16) to their layout.
  2. Host RAM: it uses about 34 of 46 GB.
  3. Context: 32K, against Strata's 128K.
  4. Maturity: brand-new repo with 0 stars, and today's commits are partly LLM-written marketing.
  5. It takes both cards, so card 0 is no longer free for driver tests.
- **Useful for nvdriver:** a real third-party BAR1 P2P kernel-store workload that passes on our driver.
