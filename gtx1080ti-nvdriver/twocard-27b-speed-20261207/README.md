# Two GTX 1080 Ti on nvdriver: Qwen4-35B-A3B and Qwen3.8-27B speed results -- 2026-12-07/08

**Question:** what does a second GTX 1080 Ti buy on nvdriver, for a 35B MoE (Qwen4-35B-A3B) and for a dense 27B (Qwen3.8-27B), and which tricks pay on Pascal?

**Answer (short):**
- **Qwen4-35B-A3B:** the second card matters most for llama.cpp, which goes from 37 to 55-57 tok/s short generation and from 376 to 1480 tok/s prefill at 4.4K, because the whole model now fits in 22 GB. Strata gains little on short decode (53-59 vs 54-57 tok/s without MTP) but handles a 128K prompt at 1368 tok/s prefill and about 60 tok/s generation. Two independent Strata replicas give the best multi-user aggregate (about 100-108 tok/s for two streams with MTP).
- **Qwen3.8-27B:** best was Q4_0 on both cards, tensor parallel, NCCL build, MTP sidecar at depth 2: **46.9 tok/s** short, 51.2 at 4.4K, 42.1 at about 30K, 57.6 on code. Layer split with the same file family does 17.2. Tensor parallel was the biggest single gain (+61%); the MTP sidecar and the Q4_0 quant each added more on top.
- Everything ran on the open-source nvdriver. Nothing here compares against NVIDIA's kernel driver on two cards.
- Not published: raw server logs, dmesg and nvidia-smi traces, and the answer texts. They are kept locally.

## Box and setup
- **Box:** cha0tikbench. 2x GTX 1080 Ti (GP102, 11 GB), PCIe 3.0 x8/x8 straight off the CPU (lspci: 8 GT/s x8 on both, downgraded from x16), i7-9700K, 46 GB RAM.
  - Because of the x8 slots, single-card numbers measured on the earlier x16-capable run are not directly comparable. The same llama.cpp flags gave 514 tok/s prefill that morning and 376 the same afternoon in the x8 slot. Single-card comparisons below are the same-day ones.
- **OS:** openSUSE Tumbleweed, kernel 7.3.6-2-default, command line `intel_iommu=on iommu=pt`.
- **Driver:** open-source nvdriver (`nvidia_rs` 0.2.0, tree at 28b916d8, 2026-12-04). Userspace is NVIDIA 580.178.04 (CUDA driver API 13000). CUDA toolkit 12.9. Every CUDA process ran through nvdriver's `rmapi_namespace_launcher.py` with both GPU nodes and `--user 1000:1000`, so nothing CUDA ran as root.
- **llama.cpp builds** (CUDA 12.9, sm_61, `GGML_CUDA_FA_ALL_QUANTS`, gcc 14):
  - `a105b19`: Qwen4 runs, and the "old" 27B reference rows.
  - `aa16847` (master, 2026-12-07): 27B runs, built twice, plain and with `-DGGML_CUDA_NCCL=ON`. NCCL is 2.21.5+cuda12.4 from the PyTorch `nvidia-nccl` wheel (it includes sm_61 code).
- **Strata:** v0.2.28 (e654c31), build for sm_61. Strata has no dense-model support in this version (its families are Qwen35Moe, Qwen4Exp, Hy4Flash, Inkling2Loop, Ling32Air), so it was used for Qwen4 only.
- **Models:**
  - Qwen4-35B-A3B: unsloth `Qwen4-35B-A3B-UD-IQ4_NL` (2 shards) plus the MTP sidecar `mtp-Qwen4-35B-A3B-Q8_0.gguf`.
  - Qwen3.8-27B, unsloth, each checked against the Hugging Face sha256 and size:

    | File | Bytes |
    |---|---|
    | `Qwen3.8-27B-UD-Q4_K_XL.gguf` (MTP head bundled as `blk.64.nextn.*`) | 17,659,407,264 |
    | `Qwen3.8-27B-Q4_0.gguf` | 16,056,478,688 |
    | `Qwen3.8-27B-UD-IQ4_XS.gguf` | 14,352,911,264 |
    | `Qwen3.8-27B-UD-Q5_K_M.gguf` | 19,870,878,624 |
    | `mtp-Qwen3.8-27B-Q4_0.gguf` (unsloth MTP sidecar, used for every "sidecar" row) | 1,369,590,656 |

  - Drafts tried: `Qwen3.8-27B-DFlash2-Q4_K_M.gguf` (z-lab), `Qwen3.5-0.8B-Q4_K_M.gguf`, `Qwen3.5-2B-Q4_K_M.gguf` (unsloth).
- **Method:** temperature 0, 3 runs per cell unless noted. Short = 128-token generation from a short prompt. Long = 4,401-token prompt, short answer. Huge = about 128K-token prompt (128,063-128,094 tokens), 1-2 runs. Concurrency is aggregate over wall clock including prefill. Every run had an 83 C GPU watchdog that stops the server. No Xid and no non-trace nvidia_rs line appeared in any completed run.

## P2P and bandwidth (byte-exact, both ways)
Two separate measurements, both with copies verified byte for byte.

| Measurement | Result |
|---|---|
| `can_device_access_peer` 0->1 and 1->0 | True / True |
| 1 GiB copy GPU0->GPU1, GPU1->GPU0 (torch) | 6.74 / 6.73 GB/s, byte-exact |
| Pinned host to device / device to host, GPU0 | 6.33 / 6.58 GB/s |
| Pinned host to device / device to host, GPU1 | 6.27 / 6.59 GB/s |
| `cudaMemcpyPeer` 256 MiB, peer access **off** (staged through host) | 6.06-6.08 GB/s, byte-exact |
| `cudaMemcpyPeer` 256 MiB, peer access **on** | 6.76 GB/s, byte-exact |
| 4 KiB copy latency, peer off / on | 10.5-10.6 us / 3.4-3.8 us |
| 64 KiB copy latency, peer off / on | 31.3 us / 14.1 us |
| Kernel loads from the other card, GPU1 reads GPU0 / GPU0 reads GPU1 | 6.24-6.25 / 6.26 GB/s, byte-exact |

The x8 Gen3 ceiling is about 7.9 GB/s. Peer attributes: access 1, native atomics 0. The 27B figures were taken before and after the reboot described under Operational notes; the two runs agree. The torch figures are from the Qwen4 session.

Direct peer DMA and peer loads work. NCCL 2.21.5 on its defaults does **not** use P2P on this board: it logs `via SHM/direct/direct` because the cards sit under the CPU root complex (PHB). `NCCL_P2P_DISABLE=1` changed nothing.

## Part 1: Qwen4-35B-A3B on two cards (2026-12-07)

All llama.cpp rows: `-fa on -ctk q8_0 -ctv q8_0 -t 7 -ngl 99 --parallel 1`, build a105b19, plus the flags shown. With `--n-cpu-moe 0` the whole model is on the GPUs (the 11.5 GB PLE table stays in RAM). Strata rows: layer split across both cards (`"gpu":[0,1], "layer_split":"auto"`), int8 KV, `--spec 2`.

### Same-day single card (x8 slot)
| Config | short gen | long gen | long pp | VRAM |
|---|---|---|---|---|
| llama.cpp, 32K, `--n-cpu-moe 24` | 36.6 / 36.7 / 36.6 | 34.7 | 376 | 10746 MiB |
| Strata A (32K, int8 KV, spec 2, no MTP) | 40.6 / 53.9 / 55.2 | 51.4 / 57.0 / 56.1 | 782-808 | 10702 MiB |
| Strata C (A + MTP) | 51.7 / 67.8 / 76.2 | 67.1 / 74.4 / 70.7 | 768-775 | 10702 MiB |

The first Strata runs are slow while the expert cache warms up.

### Two cards, llama.cpp
| Config (extra flags) | short gen | long gen | long pp | VRAM/card | max T |
|---|---|---|---|---|---|
| layer: `-sm layer -ts 1,1 --n-cpu-moe 0 -c 32768` | 54.8 / 56.4 / 56.4 | 50.5 / 52.5 / 52.3 | **1480** | 10524 / 10744 MiB | 69 C |
| tensor (experimental): `-sm tensor -ts 1,1 --n-cpu-moe 0 -c 32768` | 56.3 / 57.5 / 57.3 | 52.8 / 53.9 / 54.2 | 1140 | 10930 x2 | 76 C |
| layer + MTP: `-ts 3,2 --n-cpu-moe 6 -md mtp-Qwen4-35B-A3B-Q8_0.gguf --spec-type draft-mtp --spec-draft-n-max 2`, 32K | 58.3 / 59.7 / 60.1 | 58.8 / 60.5 / 60.5 | 711-720 | 10482 / 10508 MiB | 73 C |
| tensor + MTP: `-ts 1,1 --n-cpu-moe 8`, 32K | 45.9 / 47.0 / 47.2 | 47.7 / 46.7 / 47.2 | 472-478 | 10498 x2 | 76 C |
| layer, 131K: `-ts 3,2 --n-cpu-moe 8 -c 131072` | 46.4 / 44.8 / 46.9 | 43.7 / 44.9 / 44.8 | 672-679 | 10760 / 9020 MiB | 77 C |
| layer, 131K, 128,063-token prompt (2 runs) | | gen 24.2 / 24.2 | **266** (about 8 min) | | 82 C on GPU0 |

Tensor split here warns "NCCL not compiled in; falling back to internal AllReduce". That build is the Qwen4 session's a105b19, not the NCCL build used in Part 2.

### Two cards, Strata v0.2.28 (expert cache hit 97.6-99.4%, against 75-92% on one card)
| Config | short gen | long gen | long pp | VRAM/card | max T |
|---|---|---|---|---|---|
| A: 32K, no MTP | 53.2 / 56.8 / 59.3 | 56.6 / 56.4 / 54.9 | 929-939 | 10618 / 10460 MiB | 77 C |
| C: 32K + MTP (`mtp-rt` from the same sidecar) | 69.8 / 75.1 / 75.6 | 78.8 / 80.1 / 84.0 | 871-878 | 10626 / 10466 MiB | 78 C |
| B: 131072 ctx, no MTP | 55.5 / 56.6 / 58.3 | 57.9 / 61.4 / 59.5 | 918-934 | 10456 / 10360 MiB | n/a |
| BC: 131072 ctx + MTP | 69.4 / 83.6 / 82.5 | not run | not run | | |
| BC, 128,094-token prompt, case open (1 run, after cooldown) | | gen 59.3 (draft 38, accepted 28) | **1366** (93.8 s) | 10620 / 10468 MiB | 78 C / 73 C |
| BC, 128,094-token prompt, case closed (run 1) | | gen 60.8 (draft 38, accepted 26) | **1368** (93.6 s) | | 84 C / 74 C |

- Both 128K runs returned a correct summary of the prompt (2,799 templated sections).
- A second case-closed run was stopped by the 83 C watchdog (HTTP 503) and did not complete. An earlier 128K attempt on an 850 VA UPS never finished (power trip, see Operational notes).
- The 128K single-card comparison is from the **morning** (x16-capable run, not the same afternoon): Strata one card about 785 pp / 39-51 gen without MTP; llama.cpp one card 226 pp / 20.5 gen. Treat those as indicative only.

Strata config keys for the two-card cells: base config of the single-card run plus `"gpu":[0,1], "layer_split":"auto"`. B/BC set `--max-context 131072` with `--kv int8 --spec 2`; C/BC add `--mtp mtp-rt`.

### Concurrency (aggregate tok/s, wall clock including prefill)
| Config | 2 streams | 4 streams |
|---|---|---|
| llama.cpp layer, `--parallel 2`, `--n-cpu-moe 0`, 32K total, no MTP | 87.7 / 90.6 / 91.7 (46-48 per stream) | not run |
| llama.cpp tensor, `--parallel 2` | 85.4 / 87.2 / 88.5 (about 50 per stream) | not run |
| Strata layer split `--batch 2` | 75.8 / 74.3 / 68.5 (44-55 per stream) | not run |
| Strata layer split `--batch 2 --batch-mtp` | 55.9 / 62.7 / 77.9 (34-53 per stream, still warming up) | not run |
| **Strata replicas** (`"replicas": 2`, `"replica_shared_arena": true`), no MTP | 87.6 / 91.7 / 95.1 (50-56 per stream) | 92.3 / 94.7 / 95.4 (52-56 per stream) |
| **Strata replicas + MTP** | **100.3 / 105.3 / 107.7** (64-71 per stream) | not run |

Replicas are two independent single-card engines sharing one expert arena. Replica single-stream numbers (no MTP: 41.5 / 40.1 / 56.1 short; with MTP: 44.0 / 46.7 / 65.9) climb over the runs as each replica's cache adapts, and the first requests land on different replicas. An earlier replica attempt was invalid (the config file did not exist, the server exited, and the client talked to an old server) and was discarded. Replicas use about 220 W per card and peak at 77 C / 72 C; host MemAvailable fell to about 20.5 GB.

### What did not load, and why (llama.cpp)
- `-sm row`: "device CUDA0 does not support split buffers".
- All-GPU needs `--n-cpu-moe 0`. With layer split `-ts 1,1` that gives 10450 / 10708 MiB. `-ts 10,11` fails and `-ts 11,10` loads, because the CPU-expert layers are the first N layers and sit on GPU0, so GPU0 needs a larger share as N rises.
- MTP at 32K: `--n-cpu-moe` 0, 2, 4 with `-ts 1,1` run out of memory on CUDA1 (draft model 1388 MiB). 4 with `-ts 3,2`, 6 with `-ts 2,1` and 10 with `-ts 1,1` also fail. 6 with `-ts 3,2` (used), 8 with `-ts 3,2` or `2,1`, and 10 with `-ts 3,2` load.
- Tensor split + MTP: `--n-cpu-moe` 0 and 2 abort (draft buffer out of memory, then a GGML_ASSERT in the meta backend); 8 loads.
- 131K without MTP: `--n-cpu-moe` 0 and 2 with `-ts 1,1` fail on compute buffers. 4 and 6 (with `1,1` or `3,2`), and 8 with `1,1` or `2,1`, also fail. 8 with `3,2` works, as do 10 and 12.
- 131K with MTP at `--n-cpu-moe 12 -ts 3,2`: KV buffer out of memory on CUDA1. Larger N or other splits were not tried.

### Qwen4 power and temperature (nvidia-smi, util above 20%)
llama.cpp layer about 173-178 W per card (peaks 295-350 W); llama.cpp tensor about 205-216 W; Strata A 189 / 195 W; Strata C 210 / 187 W. Memory clock 5508 MHz, SM 1760-1990 MHz, no throttling seen. Host RAM: Strata pins about 22 GB (MemAvailable about 24.5 GB); llama.cpp left about 45 GB.

## Part 2: Qwen3.8-27B (dense) on two cards (2026-12-07/08)

Common to every row in the table: build aa16847 with NCCL, `-sm tensor -ts 1,1 -fa on -ctk q8_0 -ctv q8_0 -ub 1024 -t 7`, NCCL on defaults. "Sidecar" means `-md mtp-Qwen3.8-27B-Q4_0.gguf --spec-type draft-mtp --spec-draft-n-max N`. 3 runs unless noted. The 83 C watchdog stopped the server on GPU0 during the third 30K prefill three times; those third runs are missing, so the 30K rows are 2 runs.

### Results, best first
| Config | Short gen (128) | 4.4K prompt: pp / gen | ~30K prompt (29,462 tok): pp / gen | Code gen (256) | VRAM/card |
|---|---|---|---|---|---|
| **Q4_0 + sidecar n=2** | **46.9** | **520 / 51.2** | **410 / 42.1** (2 runs) | **57.6** | 9.4 GB |
| Q4_0 + sidecar n=3 | 42.3 | not run | not run | 56.8 | 9.3 GB |
| UD-IQ4_XS + sidecar n=2 | 38.0 | 481 / 44.5 | not run | 49.8 | 8.7 GB |
| UD-Q4_K_XL + sidecar n=2 | 36.7 | 441 / 43.2 | 358 / 32.6 (2 runs) | 50.2 | 10.2 GB |
| UD-Q4_K_XL + sidecar n=3 | 36.2 | 440 / 41.8 | not run | 53.2 | 10.2 GB |
| UD-Q4_K_XL + sidecar n=1 | 39.3 | 442 / 38.2 | not run | 43.0 | 10.2 GB |
| UD-Q4_K_XL + bundled MTP head n=1 / 2 / 3 | 37.9 / 34.6 / 33.2 | 443 / 37.3, 439 / 41.7, 440 / 43.0 | not run | 42.5 / 48.0 / 51.9 | 9.8 GB |
| Q4_0, no speculation | 32.5 | 551 / 31.2 | not run | 32.3 | 8.5 GB |
| UD-Q4_K_XL, no speculation | 27.8 | 466 / 26.9 | 376 / 23.9 (2 runs) | 27.7 | 9.2 GB |
| UD-Q4_K_XL, **layer split**, no speculation | 17.2 | (llama-bench pp4096: 514) | not run | not run | 8.5 / 9.7 GB |

Concurrency (simultaneous 128-token requests, aggregate over wall clock, 3 rounds; per-stream rates in brackets):

| Config | `--parallel 2` | `--parallel 4` |
|---|---|---|
| **Q4_0 + sidecar n=2** | **56.2** (31-32) | **78.7** (24-27) |
| Q4_0, no speculation | not run | 64.7 (19-20) |
| UD-Q4_K_XL + sidecar n=2 | 46.4 (27-29) | 68.8 (21-24) |
| UD-Q4_K_XL, no speculation | 44.2 (24.6) | 51.1 (15-18) |

### What each trick added (decode, against layer split's 17.3 tok/s on UD-Q4_K_XL)
| Trick | Effect |
|---|---|
| Tensor parallel (`-sm tensor`) | +45% decode with plain copies, +56% with `GGML_CUDA_P2P=1`, +61% with the NCCL build (27.9). Prefill at 4K is 9% lower than layer split (470 vs 514). |
| P2P (`GGML_CUDA_P2P=1`, non-NCCL build) | +7.6% decode and +12% prefill on tensor split; 0% on layer split. Helps because tensor split does 128 small, latency-bound all-reduces per token. With MTP it matches NCCL on decode (36.4 / 43.3 / 49.5) but prefills slower (372 vs 441). |
| NCCL build, default settings | +3% decode and +19% prefill over llama.cpp's own P2P all-reduce. The gain is NCCL's kernels, not peer DMA (it uses SHM, see above). |
| MTP sidecar n=2 | On Q4_K_XL: +32% short, +61% 4.4K gen, +81% code, +37% at 30K. On Q4_0: +45% / +64% / +78%. Output stayed identical to the greedy baseline on short and 4.4K prompts. |
| Sidecar vs bundled head | Sidecar is faster at equal depth (n=2: 36.7 vs 34.6 short, 50.2 vs 48.0 code) and costs about 0.4 GB more VRAM per card. |
| MTP depth | n=1 best on prose (39.3), n=3 best on code (53.2), n=2 best overall. Acceptance is about 50-60% on raw prose and 85-88% on code. |
| Quant Q4_0 | Plain decode +17% (32.5 vs 27.8), prefill +18-22% (551 vs 466). With MTP it is the fastest config. |
| Quant UD-IQ4_XS | +8% decode, +12% prefill vs Q4_K_XL (llama-bench 30.2 / 529). |
| KV f16 / q4_0 vs q8_0 | f16 +1.7% decode, q4_0 -0.7%. q8_0 kept for context headroom. |
| `-ub` 1024 vs 512 | +1.7% prefill, noise level. pp4096 by ubatch: 256 = 452, 512 = 470, 1024 = 478, 2048 = 473. |
| ngram-mod | First request equals baseline; repeat requests reach 47-49 short and 59 code because it learns from earlier outputs. Useful for repetitive edit loops, no help on fresh text, no effect on the 4.4K prompt. |
| `--parallel 4` + MTP | Best aggregate: 78.7 tok/s on Q4_0, about 1.7x its single stream. |

llama-bench reference (UD-Q4_K_XL, both cards, FA on, KV q8_0, 3 reps):

| Build / split / env | tg128 | pp512 | pp4096 |
|---|---|---|---|
| NCCL tensor, KV f16 | 28.39 | 496 | 471 |
| NCCL tensor (with or without `GGML_CUDA_P2P`; `NCCL_P2P_DISABLE=1` same) | 27.9-28.0 | 492-497 | 469-471 |
| NCCL tensor, KV q4_0 | 27.72 | 493 | 469 |
| old or new tensor + `GGML_CUDA_P2P=1` | 27.0 | 415 | 396-397 |
| new tensor | 25.91 | 390 | 372 |
| old tensor | 25.12 | 391 | 353 |
| old layer (+ P2P: same) | 17.3 | 305-308 | 512-514 |
| new layer | 17.03 | 306 | 510 |

Quants on NCCL tensor, `-ub 1024`: Q4_0 tg128 32.54 / pp4096 572 / 8.7 GB per card; IQ4_XS 30.19 / 529 / 7.9 GB; Q5_K_M 25.20 / 451 / 10.4 GB.

### What did not work
- **`-sm row`:** "device CUDA0 does not support split buffers" (same on Qwen4).
- **Flash attention off with tensor split:** "SPLIT_MODE_TENSOR requires flash_attn to be enabled".
- **DFlash2 with tensor split:** aborts in llama.cpp's tensor-split backend (`ggml-backend-meta.cpp:587: GGML_ASSERT(src_ss[0].axis != GGML_BACKEND_SPLIT_AXIS_0)`). Pinning the drafter to CUDA0 (`-devd CUDA0`) runs out of memory on a 1.08 GB draft compute buffer; with `-ub 512 --spec-draft-n-ubatch 64` it hits the same assert.
- **DFlash2 on layer split** loads but is slow: 14.0 short (18% acceptance, a chat-trained drafter on a raw completion prompt), 22.8 at 4.4K (42%), 31.6 on code (64%, 5.4 tokens per step). That is +83% over layer split on code, but far below tensor + MTP.
- **Small Qwen3.5 drafts** (`--spec-type draft-simple`): a net loss. 0.8B n=8: 9.5 short / 11.6 long / 17.8 code. 2B: 10.6 / 14.3 / 19.5. 0.8B pinned to CUDA0, n=4: 11.6 / 20.5. Acceptance only 13-50% (different model generation), and each draft step adds a serial small-model pass.
- **ngram-simple:** never produced a draft on these prompts.
- **UD-Q5_K_M:** 25.2 tok/s, pp4096 451, 10.4 GB per card, little room for context. Only worth it if quality demands it.
- **Layer split + MTP sidecar** (`-ub 1024`): out of memory on CUDA1 at load. Not pursued.
- **Chinook v0.6.1** (claims Qwen3.8-27B with TP=2): deliberately not run. Its tensor-parallel all-reduce spins on flags in peer memory, the same class of operation as the NCCL P2P transport that locked the GPUs (below).

### Exact flags for the best setups
Fastest single stream (Q4_0, tensor, NCCL build, MTP sidecar n=2), model files in the working directory, NCCL and CUDA libraries on `LD_LIBRARY_PATH`:
```
llama-server -m Qwen3.8-27B-Q4_0.gguf \
  -ngl 99 -sm tensor -ts 1,1 -fa on -ctk q8_0 -ctv q8_0 -ub 1024 -c 32768 -t 7 \
  -md mtp-Qwen3.8-27B-Q4_0.gguf --spec-type draft-mtp --spec-draft-n-max 2
```
- Better quality at lower speed: same flags with `Qwen3.8-27B-UD-Q4_K_XL.gguf` (36.7 / 43.2 / 32.6 / 50.2 across short / 4.4K / 30K / code).
- Code-heavy use: `--spec-draft-n-max 3`.
- Multi-user: add `--parallel 4` and scale `-c` to the per-slot context needed (78.7 aggregate, 24-27 per stream; `--parallel 2` gives 56.2 aggregate).
- Without the NCCL build: stock build with `GGML_CUDA_P2P=1` gives the same decode and about 15% less prefill.
- **Never set `NCCL_P2P_*`** (see below).

Best Qwen4 setups, build a105b19 or Strata v0.2.28:
```
# 4.4K prompts, simplest, ~90 aggregate with 2 slots
llama-server -m Qwen4-35B-A3B-UD-IQ4_NL-00001-of-00002.gguf -ngl 99 -sm layer -ts 1,1 --n-cpu-moe 0 \
  -fa on -ctk q8_0 -ctv q8_0 -t 7 -c 32768 --parallel 1
# 131K context
... -sm layer -ts 3,2 --n-cpu-moe 8 -c 131072 ...
# MTP (32K)
... -sm layer -ts 3,2 --n-cpu-moe 6 -md mtp-Qwen4-35B-A3B-Q8_0.gguf --spec-type draft-mtp --spec-draft-n-max 2
```
Strata (long context, MTP): config with `"gpu":[0,1], "layer_split":"auto"`, `--max-context 131072 --kv int8 --spec 2 --mtp mtp-rt --prefill 4096 --vram-reserve-mib 512 --expert-cache auto`. Multi-user: the same with `"replicas": 2, "replica_shared_arena": true` on the 32K config.

### Correctness
- Every speculative config was byte-identical to the greedy baseline on the short and 4.4K prompts, every run.
- On the 256-token code answer, speculative runs diverge from the baseline after 251-392 characters at near-ties (batched verification changes floating-point order). Both texts are valid code.
- No perplexity run was done. Q4_0 mixes fewer quant types than UD-Q4_K_XL, so a small quality difference is possible. The blind agent test below is the only quality measurement.

## Quality
Blind agent-replay quality results for the same setups are in [../qwen4/quality-twocard-27b-20261208/](../qwen4/quality-twocard-27b-20261208/):
- Two-card Strata (Qwen4-35B-A3B) scored **10.06/11** against 9.72 for the single-card Strata run (same packets, judge offset 0.00). The difference is inside the noise of that test.
- Qwen3.8-27B **Q4_0 9.00** against **UD-Q4_K_XL 9.06**: no measurable quality cost from Q4_0 on that test.
- The 27B quality runs were done with **GPU boost off** and at smaller context (114688 and 86016), so their speeds are **not comparable** to the speed numbers in this README, which are boost on.

## Operational notes
**Power (UPS).** Two cards under load drew more than a small UPS could supply. During the Strata two-card 128K prefill the bench tripped its 850 VA UPS at about 32K of the 128K prompt tokens read, and a second, larger UPS at about 41K tokens in (both cards at about 220-250 W, 67-70 C). Everything after that ran on wall power with no power loss. The bench is now on wall power. The 128K two-card Strata result is from after that change.

**Heat.**
- Typical maximum in the 27B part: 75-79 C on GPU0 and 71-73 C on GPU1, about 230-240 W average per card, with peaks at the 300 W cap (logged maxima 290-292 W). SM 1740-1890 MHz, memory 5508 MHz.
- GPU0 is the top card and runs hotter. It reached 84 C on a closed-case Qwen4 128K run and 82-83 C on three of the 30K 27B prefills (the watchdog stopped those). With the case open, the same 128K Strata run peaked at 78 C.
- `nvidia-smi` accepts a power limit, but this driver does not enforce it yet. A fan curve and a working power limit are in progress. Until then, long-context work on two cards needs airflow between the stacked cards.

**GPU lock-up (two hits).**
- **2026-12-07 18:01:** about 1.5 hours after a fresh boot and about 25 clean CUDA runs, a `llama-bench` run with `NCCL_P2P_LEVEL=SYS` (NCCL's P2P transport forced on, tensor split, UD-Q4_K_XL) stalled after NCCL printed its version. Both cards sat at 99% utilization for 4.5 minutes with no progress. After the process was killed, `nvidia-smi` still showed 99% utilization with 0 MiB used.
- **2026-12-08 08:14:** with default NCCL settings, a tensor-split Qwen3.8-27B server was stopped by the 83 C watchdog at 96% of a 53K-token prefill and exited mid-kernel. The same kill had been clean 16 times before on that setup. Afterwards one card showed 99% / 0 MiB.
- Both times every new CUDA context failed with `cudaErrorDevicesUnavailable`, nvidia_rs logged `rt UVM cmd=0x1b rmStatus=0x65`, no Xid, and only a reboot cleared it.
- Reported at [nvdriver/nvdriver#996](https://github.com/nvdriver/nvdriver/issues/996). Root cause narrowed by dcr000 on GP100: with CTA compute preemption a killed kernel that is still running (for example spinning) keeps running on the engine after its context is gone; one card and no peer traffic are enough. Compute instruction-level preemption (CILP) makes the same kill clean on GP100. GP102 testing is in progress.
- `NCCL_P2P_*` is never set in later runs, and the bench wrappers refuse to start if it appears.

## Caveats
- One box, one pair of cards, one driver build. Not a statement about nvdriver or NVIDIA's driver in general; no run here used NVIDIA's kernel driver.
- 3 runs per cell (1-2 for the 128K and 30K prompts). Run-to-run spread is shown where there are three values. Temperature 0, single draws.
- Single-card numbers in Part 1 are same-day in the x8 slot, except the 128K single-card figures, which are from the morning (x16-capable run). The two-card 128K Strata figure comes from two runs on different cooling; both are given.
- Strata and llama.cpp differ in more than the engine (KV type, sampling defaults, chat template renderer, a 6144-token thinking cap in Strata), so engine comparisons are indicative.
- The Qwen4 llama.cpp tensor-split mode is experimental and ran without NCCL; the 27B tensor-split runs used the NCCL build. They are not comparable to each other.
- No perplexity run. 27B speeds are boost on; the 27B quality runs are boost off.
- Chinook, Strata split-serve, and llama.cpp 131K + MTP beyond `--n-cpu-moe 12` were not tested.
- Raw logs (server, dmesg, nvidia-smi traces, answer texts) are kept locally, not published.
