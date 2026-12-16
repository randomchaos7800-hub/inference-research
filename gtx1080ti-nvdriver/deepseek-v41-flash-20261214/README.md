# DeepSeek V4.1 Flash (476B, 2-bit, expert-pruned) on two GTX 1080 Ti -- 2026-12-14/15

**Question:** can a 476B-parameter mixture-of-experts model run at all on two 2017 GTX 1080 Ti cards (22 GB VRAM) in a used PC with 48 GB of RAM, on the open-source nvdriver, and how fast?

**Answer (short):**
- **It runs.** ISTA-DASLab's expert-pruned 2-bit GGUFs (72 GB of transformer weights plus a 110 GB Engram table that stays on the NVMe) load on both cards with most experts in system RAM and on disk. Stock llama.cpp: about **4.0 tok/s** decode. Strata's DeepSeek engine rebuilt for Pascal: **2.66 tok/s** as built, then **5.4-5.7 tok/s** after a Pascal cached-load fix, **7.3 tok/s** warm on the newer 1214 model at 48 GB, and **7.8-8.3 tok/s** warm after the RAM went to 64 GB.
- **The slow start was not the driver.** On Pascal, pointers passed inside by-value kernel structs compile to uncached loads that skip the L1 cache; the dense Q5_K matrix-vector kernels ran at 9.5-22 GB/s instead of about 236 GB/s. `__ldg()` on those loads fixes it. Same GPUs, same driver, same clocks.
- **Two of our public numbers need correcting** (details in [Corrections](#corrections)):
  1. **DSpark.** On 12-15 we posted "1214 + DSpark 6.92 tok/s vs 6.03 without". That compared a run on a warm cache with one on a colder cache. Warm against warm, DSpark is **slower** on this box: 5.57 vs 7.32 at 48 GB, 6.77 vs 7.81/8.27 at 64 GB. Corrected publicly the same evening.
  2. **7.15 tok/s on the 1017 Coder** (posted 12-14). That came from a test build (`__ldg()` plus `-Xptxas -dlcm=ca`) made during the diagnosis and deleted afterwards. Our own rebuild of the same idea gave **5.38-5.73** (`__ldg()` only) and **5.42** (with `-dlcm=ca`) on the same model. We have not reproduced 7.15.
- Everything ran on nvdriver (`nvidia_rs.ko`) with NVIDIA's 580.178.04 userspace. Nothing here was compared against NVIDIA's kernel driver.

## Box and setup
- 2x GTX 1080 Ti (11 GB each), PCIe 3.0 x8/x8, i7-9700K (8 cores), **46 GB usable RAM** (16 + 32 GB DDR4) for everything on 12-14 and 12-15 until about 19:50, then **62 GB usable** (64 GB, DDR4-2933) for the evening rerun. See [../ram-64gb-20261215/](../ram-64gb-20261215/). Kingston NV3 NVMe, openSUSE Tumbleweed, Linux 7.3.6.
- Driver: nvdriver production build `3cc7b59e` (GP102 memory clock P0, boost), NVIDIA 580.178.04 userspace, CUDA 12.9.
- Models (ISTA-DASLab, Hugging Face):
  - **1017 Coder:** DeepSeek-V4.1-Flash-1017 GSQ-RCO Coder IQ2_XXS. 192 of 384 routed experts per layer kept, chosen by their RCO search. 72.12 GB transformer + 110.60 GB Engram IQ4_NL. llama.cpp reports 476.66 B parameters, 170.16 GiB. Download script: [logs-1214/fetch.sh](logs-1214/fetch.sh). Deleted from the bench on 12-15 afternoon (disk space); it can be downloaded again.
  - **1214 pruned:** the AtomicChat DeepSeek-V4.1-Flash-1214 IQ2_XXS, pruned by us to the same 192 kept experts per layer using ISTA's published 1017 kept-expert list (182.8 GB with the Engram). Plus the 1214 DSpark drafter, Q8_0. The pruning tools are not in this repo.
- Engines:
  - llama.cpp a105b19 (12-14), 17cc846 (`llama.cpp-1215`, 12-15).
  - Strata v0.2.13's DeepSeek engine (`strata-dsv41`), built for sm_61 with two WMMA guards ([engine-patch/pre-ldg-wmma-guards.diff](engine-patch/pre-ldg-wmma-guards.diff)), later the `__ldg()` port ([engine-patch/strata-dsv41-uncommitted.diff](engine-patch/strata-dsv41-uncommitted.diff)). Not pushed anywhere.
- Every GPU run paused the box's production Qwen4 service and restored it after; each log ends with the health check.

## Method
- **llama.cpp:** `llama-bench -m <shard 1> -ngl 99 -ncmoe N [-ts 1,1] -fa on -t 7 -p 512 -n 64 -r 1` ([logs-1214/dstest.sh](logs-1214/dstest.sh), [dstest2.sh](logs-1214/dstest2.sh)). On 12-15, `llama-server -ngl 99 -ts 1,1 -c 4096 -ub 256 -fa on -t 7 -ncmoe 38` with one `/completion` request (the same 389-token prompt as Strata, 200 tokens, temperature 0) ([logs-1215-morning/run1214-r2.sh](logs-1215-morning/run1214-r2.sh)).
- **Strata:** [speed.py](logs-1214/speed.py): one 389-token prompt (an explanation request repeated 8 times), 200 tokens greedy, `--max-context 4096 --gpus 0,1 --cpu-threads 7 --ssd-cache 34` (`--ssd-cache 48` at 64 GB), `--dspark none` unless stated. Numbers are the engine's own `prompt:` and `decode:` lines.
- **Cold vs warm.** Strata keeps a RAM store of the most-routed experts, seeded from an expert profile file in the pack. "Cold" = profile removed; "warm" = profile the previous run wrote. From the 12-15 midday queue on, both arms started from the same saved profile snapshot. The 12-15 morning runs did not control this, which is what produced the DSpark mistake.
- **Quality:** [quality.py](logs-1215-morning/quality.py): three prompts (iterative Fibonacci, find two planted bugs, a plain-language explanation), greedy, reasoning off; we read the answers ([logs-1215-morning/quality/](logs-1215-morning/quality/)). Perplexity: `llama-perplexity -c 512 --chunks 8` on a Python source file (CPython's `argparse.py`, not included here).
- Single runs unless stated. The 12-15 queue showed run-to-run spread of about 20% on the same binary, so differences under that are not findings.

## Results

### 12-14: first fit, llama.cpp a105b19, 1017 Coder ([logs-1214/](logs-1214/))
| -ncmoe | -ts | pp512 tok/s | tg64 tok/s | raw |
|---|---|---:|---:|---|
| 40 | default | 16.44 | 3.00 | [dstest-run.out](logs-1214/dstest-run.out) |
| 34 | default | OOM on card 1 (12957 MiB) | | same |
| 28 | default | OOM on card 1 (22542 MiB) | | same |
| 38 | 1,1 | 10.78, then 15.69 | 3.25, then **3.99** | [dstest2-run.out](logs-1214/dstest2-run.out) (the log holds two result pairs for this cell; we quote the second) |
| 36 | 1,1 | OOM on card 0 | | same |

The answer check with `llama-cli` failed twice on our side (a removed `-no-cnv` flag, then a launcher error); the note that `llama-cli` needs `-c 4096 -ub 256` to avoid an OOM is from the session, and its log did not survive.

### 12-14: Strata DeepSeek engine on sm_61, 1017 Coder ([logs-1214/](logs-1214/), [reports/](reports/))
| Build | Prompt tok/s | Decode tok/s | raw |
|---|---:|---:|---|
| as built (WMMA guards only) | 39.73 | **2.66** | [speed-run-stock.out](logs-1214/speed-run-stock.out) |
| CPU and RAM-store sweep, same build | 40.3-43.2 | 2.46-2.70 | [sweep.out](logs-1214/sweep.out) (threads 7/8, store 30-34 GB, LFU policy, 5 experts: none matter) |
| test build: `__ldg()` + `-Xptxas -dlcm=ca` | 35.61 | 7.15 | Neon's report only, binary not kept ([reports/gp102-strata-dsv41-gpuwait.md](reports/gp102-strata-dsv41-gpuwait.md), section 3) |
| test build: `__ldg()` only, partial | 38.60 | 5.48 | same |

**Diagnosis** ([reports/gp102-strata-dsv41-gpuwait.md](reports/gp102-strata-dsv41-gpuwait.md), by Neon, 12-14): per-kernel timing showed GPU compute at 325 ms per token, 283 ms of it in Q5_K matrix-vector kernels (attention projections, shared experts, LM head) running at 9.5-22.6 GB/s. A standalone microbenchmark on the same card under nvdriver read 406.8 GB/s raw and 236 GB/s for the same kernel with plain pointer arguments, against 9.5 GB/s when the pointers sit inside a by-value struct. SASS shows `LDG.E` (bypasses L1 on sm_61) vs `LDG.E.CI`. Volta and newer cache plain `LDG.E` in L1, so the bug does not show there. Patched: 42.7 ms GPU compute per token. Same report: inter-layer and cross-card handoffs cost 0.05-0.08 ms per token; GPU clocks held 1936-1987 MHz / 5508 MHz. Also found: a stack overflow in the engine's `DS4_PROF=1` profiler (`sample_ms[6]` written up to index 10).

The same audit of the production Strata Qwen4 binary ([reports/strata-qwen4-pascal-ldg-audit.md](reports/strata-qwen4-pascal-ldg-audit.md)) found its hot weight kernels already use cached loads; patching the two remaining files gave no end-to-end gain (78.25 baseline vs 74.00 / 71.82 tok/s patched, within that run's clock variation). Production was left alone.

### 12-15 morning: 1214 pruned vs 1017 Coder, `__ldg()` port, 48 GB ([logs-1215-morning/](logs-1215-morning/))
Our port of the fix ([engine-patch/](engine-patch/)): `__ldg()` on weight and activation loads in `ds4_iq.cu` and `ds4_gguf.cu`, no `-dlcm=ca`.

| Run (in order) | Prompt tok/s | Decode tok/s | Experts in RAM | raw |
|---|---:|---:|---:|---|
| Strata, 1017 Coder | 36.46 | **5.38** | 84.9% | [run.log](logs-1215-morning/run.log), [strata-speed-1017.log](logs-1215-morning/strata-speed-1017.log) |
| Strata, 1214, no DSpark (pack's first profile, cold) | 25.86 | 4.93 | 81.8% | [strata-speed-1214.log](logs-1215-morning/strata-speed-1214.log) is overwritten by round 2; numbers from [run.log](logs-1215-morning/run.log) |
| Strata, 1214, DSpark on | 43.33 | 6.92 | 91.3% | [strata-speed-1214-dspark.log](logs-1215-morning/strata-speed-1214-dspark.log); 157 drafts, 105 accepted (67%) |
| Strata, 1214, no DSpark (round 2) | 38.91 | 6.03 | 89.1% | [run2.log](logs-1215-morning/run2.log) |
| llama.cpp 17cc846, 1214, `-ncmoe 38 -ts 1,1`, fusion off | 1.80 | 2.60 | | [llama-1214-nodraft.json](logs-1215-morning/llama-1214-nodraft.json) |
| llama.cpp 17cc846, 1214 + DSpark `--spec-draft-n-max 3`, fusion off | 1.33 | 2.77 | | [llama-1214-dspark.json](logs-1215-morning/llama-1214-dspark.json); 249 offered, 115 accepted (46%) |

- The "experts in RAM" column is the share of CPU-lane experts found in the RAM store. The DSpark row ran with a much warmer store than the no-DSpark row before it, and that, not the drafter, is most of its lead. See Corrections.
- **Quality, Strata, greedy:** 6 of 6 answers correct on both models; both found both planted bugs. 1214's Fibonacci reply has no code fence. ([quality/](logs-1215-morning/quality/))
- **Perplexity (llama.cpp, 8 x 512 tokens of Python):** 1017 Coder 1.3987 ± 0.0333, 1214 pruned 1.4277 ± 0.0357. Within error, so ISTA's 1017 kept-expert list looks usable for 1214 on code. ([ppl-1017.log](logs-1215-morning/ppl-1017.log), [ppl-1214.log](logs-1215-morning/ppl-1214.log))

### 12-15 midday: `__ldg()` vs `__ldg()` + `-dlcm=ca`, controlled cold/warm, 48 GB ([logs-1215-48g/](logs-1215-48g/))
Both binaries from the same profile snapshots. Script [run.sh](logs-1215-48g/run.sh), build [build-dlcm.sh](logs-1215-48g/build-dlcm.sh), binary hashes [binaries.sha256](logs-1215-48g/binaries.sha256).

| Run | `__ldg()` prompt / decode | `+ -dlcm=ca` prompt / decode | In RAM (ldg / dlcm) |
|---|---:|---:|---|
| 1017 Coder | 13.6* / **5.73** | 33.6 / **5.42** | 85.6% / 85.2% |
| 1214, cold | 29.2 / 4.50 | 26.9 / 4.23 | 82.3% / 81.5% |
| 1214, warm | 43.2 / **7.32** | 38.1 / **6.42** | 92.4% / 90.9% |
| 1214, DSpark, warm | 38.7 / **5.57** | 36.8 / 5.57 | 90.3% / 89.6% |

\* first run after the build: page cache cold, the RAM store took 23 s to read in instead of 8-10 s.
- `-dlcm=ca` did not reproduce 7.15: equal on the 1017 Coder, about 12% slower warm on 1214. We kept the `__ldg()`-only binary.
- DSpark warm vs no-DSpark warm: **5.57 vs 7.32**, with acceptance 71% (96 of 135). DSpark rounds touch about 27% more CPU-lane experts (60,810 vs 47,760), which at 48 GB means more misses to disk. That is our reading of the counters, not a profiled cause.
- The same binary gave 6.03 warm in the morning and 7.32 here: about 20% run-to-run spread from cache state.

### 12-15 evening: 64 GB ([logs-1215-64g/](logs-1215-64g/))
RAM store cap raised to 48 GB (`--ssd-cache 48`); the profile filled 36.3 GB of it. DDR4 now at 2933 instead of 3200 (see [../ram-64gb-20261215/](../ram-64gb-20261215/)), so RAM size and RAM speed both changed.

| Run | 48 GB prompt / decode | 64 GB prompt / decode | In RAM, 48 -> 64 | Misses per token, 48 -> 64 |
|---|---:|---:|---|---|
| 1214, cold | 29.2 / 4.50 | 28.1 / 4.21 | 82.3% -> 84.2% | 23.4 -> 20.9 |
| 1214, warm, run 1 | 43.2 / 7.32 | 41.2 / **7.81** | 92.4% -> 98.3% | 7.9 -> 1.9 |
| 1214, warm, run 2 | | 39.6 / **8.27** | 97.2% | 3.0 |
| 1214, DSpark, warm | 38.7 / 5.57 | 38.8 / **6.77** | 90.3% -> 97.5% | 13.3 -> 3.3 |

- The 1017 Coder was not rerun: its files had been deleted that afternoon ([run-attempt1-1017-missing.log](logs-1215-64g/run-attempt1-1017-missing.log)).
- Each run checked btrfs checksum counters before and after (`safety corr=10 csum=7`, unchanged; both counts are the historical record of the bad first boot, see the RAM folder).
- Warm decode moved +7-13%, inside the noise we measured at 48 GB for its lower end. DSpark is still slower than no DSpark (6.77 vs 7.81/8.27).

## Corrections
- **DSpark (posted 12-15).** Original post: <https://x.com/cha0tik/status/2132854652244738501> ("6.92 with DSpark" against 6.03). The 6.92 run had 91.3% of CPU-lane experts in RAM and 11.5 misses per token; the 6.03 run it was compared with had 89.1% and 11.8, and the cold 4.93 run before it 81.8% and 24.2. Warm vs warm from the same profile snapshot, DSpark lost both times (5.57 vs 7.32; 6.77 vs 7.81/8.27). Correction thread: <https://x.com/cha0tik/status/2133061822953799758>; correction on the quote post: <https://x.com/cha0tik/status/2133063036399464477>.
- **7.15 tok/s on the 1017 Coder (posted 12-14,** quote post <https://x.com/cha0tik/status/2132649612003709162>**).** The figure is real output of a test build in Neon's diagnosis (table in [reports/gp102-strata-dsv41-gpuwait.md](reports/gp102-strata-dsv41-gpuwait.md)), but that binary was deleted, and our rebuilds gave 5.38 and 5.73 (`__ldg()` only) and 5.42 (with `-dlcm=ca`) on the same model and settings. Whether the gap is the patch coverage, cache state, or both, we do not know. The 1017 files are gone from the bench, so it cannot be rerun without a new download. **Treat 7.15 as not reproduced.** Corrected on X 12-16: <https://x.com/cha0tik/status/2133172992893157452>.

## What broke
- **llama.cpp 17cc846 (12-15) does not run on Pascal as shipped:** every load aborted with `too many resources requested for launch` in `ggml_cuda_op_rms_norm_fused` ([run.log](logs-1215-morning/run.log)). `GGML_CUDA_DISABLE_FUSION=1` makes it run, at 2.6 tok/s. The 12-07 build aa16847 does not have the problem (see [../bench-queue-20261215/](../bench-queue-20261215/)). Not reported upstream yet.
- **llama.cpp OOMs** below `-ncmoe 38` with an even split, and below 40 without one (table above).
- **Our first quality run failed** (`ModuleNotFoundError: smoke`, the script used `Path.home()` under the root launcher); fixed and rerun in round 2.
- **Strata's packer** takes the Engram only as the last shard; 1214 has it as shard 3. Passing all shards works ([pack-1214.cmd](logs-1215-morning/pack-1214.cmd)).
- **`DS4_PROF=1` segfaults** (exit -11) on prompts of 96 tokens or more ([reports/](reports/gp102-strata-dsv41-gpuwait.md), section "Executive Summary" item 5).
- After the 12-15 morning round 1, the production Qwen4 service failed its first restart (KeyboardInterrupt during start-up, end of [run.log](logs-1215-morning/run.log)); round 2 started right after and production came back healthy at the end of [run2.log](logs-1215-morning/run2.log).

## Not here, and why
- Model files, the pruned 1214 shards and the prune tools (weights; the tools are a separate job on another machine).
- The Strata binaries (47 MB) and `ppl-text.py` (a copy of CPython's `argparse.py` used as perplexity text).
- Neon's microbenchmark sources (`/tmp/bench_ab.cu`, `bench_bisect.cu`): written and run in `/tmp` and deleted; only the report survives.
- The full DSpark per-position acceptance lines are in each Strata log.

## Files
- `logs-1214/` -- 12-14: download script, llama.cpp fit runs, Strata as-built speed run, CPU/RAM sweep, engine config
- `reports/` -- Neon's GP102 diagnosis and the production Qwen4 audit (12-14)
- `engine-patch/` -- the WMMA guards, the `__ldg()` port as a diff against Strata v0.2.13 (`d2f096475`), and the helper script used to write it
- `logs-1215-morning/` -- 1214 vs 1017: [RESULTS.md](logs-1215-morning/RESULTS.md) as written on the bench, run scripts, logs, quality answers, perplexity
- `logs-1215-48g/` -- `__ldg()` vs `-dlcm=ca`, controlled cold/warm
- `logs-1215-64g/` -- the same after the RAM upgrade, plus `free -g` samples during the runs

Paths are the bench's own (`/home/dino/...`); the LAN address in health-check lines is replaced with `<lan-ip>`. Numbers are untouched.
