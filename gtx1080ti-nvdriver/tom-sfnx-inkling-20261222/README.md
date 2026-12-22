# Tom Burnsed: Nemotron sFNX (not published) and Inkling Q4_1 sFNX (2026-12-21 night)

Two tests promised on X. Box: cha0tikbench, 2x EVGA GTX 1080 Ti 11 GB (GP102, sm_61, 11,264 MiB reported by the engine as 11,168), i7-9700K. Driver through the nvdriver namespace launcher. CUDA 12.9, host compiler g++-14.

## Short answer

**There is no public sFNX engine for Nemotron 3.5 Lightning to build.** The Inkling engine did build and run. On the published Q4_1 file, after a 4,096-token fill, decode is 59.07 tok/s with no drafter and 109.73 tok/s with his DSpark drafter. Prefill is 440.6 tok/s. Q8 does not fit in 22 GB. The separate "F64 upcast" Inkling file is not on the Hub.

Last night's llama.cpp numbers for the same Nemotron Q4_1 file still stand: decode median 112.8 tok/s at depth 0, prefill 2,341.8 tok/s at 4,096. See [../tom-nemotron35-lightning-20261221/README.md](../tom-nemotron35-lightning-20261221/README.md).

## A. Nemotron sFNX

Tom wrote: "I did an sFNX engine for it. Not tested like Inkling-2-Mini-Pascal-sFNX."

What is public, checked 2026-12-22 04:26 UTC and again before the GPU window:

| Place | What is there |
|---|---|
| GitHub `Hypo30285` repos | No Nemotron engine. Engines on the account are Qwen4 Race, Inkling, the 27B dense engine, and Pascal-GP102-sFNX-Port. Latest pushes that night are doc and banner updates, plus `pascal-factory-monitor`. |
| `Beer-Gut-Boomer/Nemotron-3.5-Lightning-30B-A3B-Pascal-sm61-GGUF` | GGUF, checksums, card. No source, no binary. README updated 2026-12-22 04:20 UTC. It names `./pf-engine`, says the file crashes ollama and llama.cpp, then gives `llama-cli` lines including `-sm row -ts 1,1`. |
| `worker_manifest.json` on that repo | `ollama_llamacpp_compatible: true`. We already ran this exact Q4_1 on llama.cpp. |
| `pascal-factory-monitor` `status.json` | Slug `nemotron-3.5-lightning-30b-a3b-fp64m`, artifact `nemotron-3.5-lightning-30b-a3b-fp64m-PF-22G-Q4_1-FP64M.gguf`, sha prefix `6d8da12c3e19`, `target_hf_repo` empty, job `w6-02` state `NOT_SUBMITTED`. |

`pf-engine` as a string shows up in our own copy of his card and nowhere else on GitHub. Nothing was built, and the cards were not taken for this half. The Q4_1 already on the bench (`3683fc09…`, 19.48 GiB) was left in place.

## B. Inkling-2-Mini

Card: [Beer-Gut-Boomer/Inkling-2-Mini-Pascal-sm61-GGUF](https://huggingface.co/Beer-Gut-Boomer/Inkling-2-Mini-Pascal-sm61-GGUF). Engine it names: [Hypo30285/Inkling-2-Mini-Pascal-sFNX](https://github.com/Hypo30285/Inkling-2-Mini-Pascal-sFNX). That repo has no `CONTRIBUTING.md`. The Qwen4 Race repo's `CONTRIBUTING.md` is the upstream sFNX note (three V100s). Our earlier report is still issue Inkling #1 (two `loop_control` unit tests fail at T=8). Those tests were not rerun tonight.

The new file he described ("F64 upcast I Matrix LoRA version" of Q4_1) is not a file on the Hub. The monitor lists `inkling-2-mini-fp64m-PF-22G-Q4_1-FP64M.gguf` (sha prefix `2f1072b381f4`) and a 48 GB Q8 sibling, with `target_hf_repo` empty and job `w6-03` `NOT_SUBMITTED`. The bytes we ran are the 2026-12-14 upload.

| File | Bytes | Fits 22 GB? | Ran? |
|---|---:|---|---|
| `Inkling-2-Mini-Pascal-GP104-Q4_1.gguf` | 16,099,116,736 (14.99 GiB) | both cards, not one | yes |
| `dspark-Inkling-2-Mini-Z420-Q8_0.gguf` | 404,175,712 | yes | yes, as the drafter |
| `Inkling-2-Mini-Q8_0.gguf` | 27,820,099,264 (25.91 GiB) | no | not downloaded |

SHA256 of the two files we have, against his `SHA256SUMS`: Q4_1 `a63d075af562e3926b68d5ca2c30bcc30046204a3c8149a8dbbb16051a791b06` OK, drafter `88967b6b7cc558117d786204b95b712137eca6b77c0835cc18752b4b2cc0e236` OK. [sha256.txt](sha256.txt).

Q8 weights alone are larger than both cards. A speed comparison of Q8 against Q4 on Pascal `__dp4a` needs both quants resident. That measurement was not made. His own card, on 2x P6000, already lists Q4_1 decode faster than Q8 (103.7 vs 96.25 tok/s), which is the other direction from the "Q8 as fast or faster" claim.

### Build

Isolated tree on the bench: `/home/dino/work/tom-sfnx-inkling-20261222/src`, commit `3bfe5466a21aeb3be1b7917d6c43a69bbd2c4bd1` (doc/link update on top of engine commit `babf3fb`). `make -j8 INK_NCARD=2` with `CUDA=/home/dino/cuda-12.9`, `-gencode arch=compute_61,code=sm_61`, `-ccbin /usr/bin/g++-14`. Binaries: `bin/ink_run`, `bin/sfnx-inkling`.

`make isa-check`: `banned_host_isa=0` on both binaries.

`make sass-check` **fails** on this CUDA 12.9 `cuobjdump`. The Makefile counts `\bIDP4A\b` and prints `IDP4A=0`. The same dump spells the opcode `IDP.4A.S8.S8`. Count of `IDP.4A` in `bin/ink_run`: 12,140 ([idp4a.count](idp4a.count)). Embedded arch is `sm_61` only, HMMA/IMMA 0, HFMA2/HMUL2/HADD2 0. PTX from `engine.cu` contains `dp4a.s32.s32`. The check regex does not match the tool's spelling. The binary was run anyway. [audit.log](audit.log).

### How it was run

Q4_1 is 14.99 GiB, so it does not fit one 11 GB card. His `serve/2x1080ti-q4_1.json` is the two-card preset. Both cards were taken: `bench-gpu take grok tom-sfnx` at 21:08:14-08:00. A 60 minute watchdog was armed. It did not fire.

`ink_run` prefill is the prompt, then decode continues from that depth. `--bench-pp 4096 --gen 256` is a 4,096-token synthetic fill and then 256 generated tokens, not an empty-prompt decode. Three reps, one load. Greedy. Context cap 8,192, `--kv8`. DSpark run adds his preset `--p-cum 0.45 --min-drafts 1`.

```
bin/ink_run --model ...Q4_1.gguf --bench-pp 4096 --gen 256 --runs 3 --max-ctx 8192 --kv8
bin/ink_run --model ...Q4_1.gguf --bench-pp 4096 --gen 256 --runs 3 --max-ctx 8192 --kv8 \
  --dspark ...dspark....gguf --p-cum 0.45 --min-drafts 1
```

Commands and logs: [inner.sh](inner.sh), [gpu.sh](gpu.sh), [run/run.log](run/run.log), [run/bench-nodspark.log](run/bench-nodspark.log), [run/bench-dspark.log](run/bench-dspark.log).

### Numbers

Median is the middle of the three samples, as `ink_run` prints it.

| Run | Prefill samples (tok/s) | Prefill median | Decode samples | Decode median |
|---|---|---:|---|---:|
| No drafter | 442.82, 439.66, 440.63 | 440.63 | 59.07, 59.07, 59.17 | 59.07 |
| DSpark | 437.38, 438.53, 438.10 | 438.10 | 109.75, 109.57, 109.73 | 109.73 |

DSpark acceptance 43.97% on all three reps (69 rounds, avg window 7.13). Ring: `BAR1 P2P`, hop median about 15.2 us, about 4.32 GB/s, 0 missing words, driver line `nvdriver (nvidia_rs.ko)`.

Engine VRAM line: 7,986 / 11,168 MiB on each card without the drafter, 8,368 / 11,168 with it. Load about 4.1 s.

nvidia-smi every 15 s, 21:08:14 through 21:10:45. Memory clock 5508 MHz on both cards the whole window.

| | Card 0 | Card 1 |
|---|---:|---:|
| Temp C, min-max | 61-69 | 56-64 |
| Peak VRAM in the samples, MiB | 8402 | 8402 |
| Peak power W | 237 | 237 |

`dmesg` over the window, filtered for Xid, MMU, oops, bug, and fault: [run/dmesg-hits.txt](run/dmesg-hits.txt) is empty.

On 12-15 the same engine and the same Q4_1 file did 77.4 tok/s decode with no drafter on a 52-token prompt, and 107.8 tok/s with DSpark after a real 3,053-token prompt. Tonight's 59.07 is decode after a 4,096 fill, which is a heavier depth than that short prompt. Tonight's 109.73 with DSpark after 4,096 is in line with the 107.8 after 3K. Prefill at 4,096 (440.6) sits with the 12-15 prefill band (426 at 8K, 455 at 2K). Receipt: [../sfnx-20261213/README.md](../sfnx-20261213/README.md).

### llama.cpp on the same Q4_1

Tried in the same window, same launcher, llama.cpp `~/llama.cpp-muse/build-cuda` (the build that ran Nemotron).

`-sm row -ts 1/1` fails immediately, same text as Nemotron:

```
llama_model_load: error loading model: device CUDA0 does not support split buffers
```

`-sm layer -ts 1/1` asks for one 14,403.32 MiB buffer on CUDA0 (`15102978048` bytes) and `cudaMalloc` returns out of memory. Both devices were visible (22,336 MiB total). The file did not load. Logs: [run/llama-row.log](run/llama-row.log), [run/llama-layer.log](run/llama-layer.log).

### Accuracy

Eight prompts, his GGUF tokenizer, `reasoning_effort=none` (the template then prefills the answer channel), `ink_run` greedy, 384 tokens, no stop at end-of-sequence. First answer only:

| Prompt | First answer | Score |
|---|---|---|
| Bat and ball, $1.10, bat costs $1.00 more | Algebra to $0.05, check shown | right |
| Python `fib`, loop, under 15 lines | Loop, `n < 0` returns None, `a, b = 0, 1`, returns `a` | right |
| Capital of Australia, one sentence | "The capital city of Australia is Canberra." | right |
| 17 times 23 | 391 | right |
| 7 + 8 * 2 | 23 | right |
| 15 percent of 80 | 12 | right |
| 2 to the power of 10 | 1024 | right |
| 1/2 + 1/3, lowest terms | 5/6 | right |

8/8. Because generation was a fixed 384 and the runner does not stop at the end token, several replies then repeat the answer or, after the end token, emit unrelated text (a Vue readme, a prompt-library page, an MCP note). That continuation is the cap, not a second answer. Token files: `run/q-*.tok`. Prompt ids: `run/prompts/`.

## Production

One window. Take 21:08:14-08:00. 8040 `loaded: true` at 21:11:02 (down 2 min 48 sec). 8041 `{"status":"ok"}` recorded at restore end 21:12:41 (down about 4 min 27 sec). `llama-qwen4.service` active, `qwen4-play` active. Rechecked from home after the script exited: 8040 `loaded: true`, 8041 `{"status":"ok"}`.

## What failed

1. **No Nemotron sFNX (or `pf-engine`) source or binary is public.** Test A was not run. Last night's llama.cpp receipt is the measurement of that GGUF.
2. **The F64 Inkling Q4_1 is not published.** The file named in his monitor has an empty Hugging Face repo. Tonight's Inkling number is the 2026-12-14 `GP104-Q4_1`.
3. **Q8 was not run.** 25.91 GiB does not fit 22 GB, so the Q8-versus-Q4 speed claim was not measured on this box.
4. **`make sass-check` fails** on CUDA 12.9 because `cuobjdump` prints `IDP.4A`, and the Makefile looks for `IDP4A`. The instruction is in the binary (12,140).
5. **llama.cpp did not load this Inkling Q4_1.** Row split is unsupported. Layer split tried to place 14.4 GiB on card 0.
6. Nothing else failed. No OOM on sFNX, no Xid, no hang. The watchdog did not fire.
