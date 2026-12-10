# Strata on the ThinkPad P14s (Radeon 860M, gfx1152): hand build, custom build, llama.cpp comparison

Run: 2026-12-09 19:09 to 2026-12-10 00:42 PST on the laptop. Status: final. This directory holds the report only; the per-run logs, the patches and the harness are kept locally and are not published here.

## 0. Short version

- **Setup cannot install on the 860M** (refused at Step 1, exit 1), and **origin/main does not compile for gfx1152** by hand either (`sdot4` needs `dot1-insts`, 3 errors in 2 files). One two-line patch fixes the build.
- With that patch Strata runs correctly on the 860M: coherent greedy output, the same text run after run, and the first 64 greedy tokens of the warm-up prompt are byte-identical to llama.cpp's.
- A custom build is justified and measurably better: gfx1152 has the gfx1150 ISA (verified in the compiler and on the card), so it can take the native dot4 instruction (**decode +26 %**, prefill +19 %, bit-identical text) and the gfx11 matrix-core kernels (**4.4K prefill 2.1x with the prompt set, 2.5x with Strix Halo's Qwen4 switch**, not bit-identical).
- **llama.cpp (Vulkan) is still ahead on this laptop**: decode 19.9 tok/s against 15.9 (custom, exact) or 18.3 (custom, lossy set); with MTP 24.9 against 21.0 / 22.6. Prefill is level (283 against 287) only with the lossy set; the exact custom build reads prompts at 113 tok/s.
- Strata's default memory plan does not fit a 46 GiB UMA laptop: the first start ran the machine to 0.5 GiB free and pushed about 7.6 GB of the desktop session into swap before my watchdog killed it. `--mmap-experts` + `STRATA_ARENA_MMAP=1` + `STRATA_PLE_AUTO_RAM=0` fixes that (13 to 16 GiB stay free, same text, same speed).
- A relayed figure of 32 to 33 tok/s for llama.cpp with MTP did not reproduce tonight: 22 to 28 tok/s by prompt with the production flags (section 8).

## 1. Machine and ROCm

| Item | Value |
|---|---|
| Laptop | the P14s, Ryzen AI 7 PRO 350, Radeon 860M (Krackan), `gfx1152`, wave32 |
| Compute units | rocminfo says 8; HIP's `multiProcessorCount` is 4 (it counts WGPs on this ROCm) |
| Memory | 46.7 GiB system RAM, 16 GiB UMA carve-out, GTT limit 36 GiB (`ttm.pages_limit=9437184`) |
| OS | openSUSE Tumbleweed 20261028, kernel 7.3.0-1-default, glibc 2.44, gcc 16.2.1, cmake 4.4.4, ninja 1.13.2, Python 3.13.16 |
| ROCm | openSUSE packages, ROCm 7.2: `rocm-hip` 7.2.2-3.1 (**HIP 7.2.53211**), `rocm-clang` / `rocm-llvm` / `hipcc` / `rocm-device-libs` 22-13.1 (**clang 22.0.0.rocm**), `hipblas` 7.2.0-9.1, `rocblas` 7.2.0-10.1, `libhsa-runtime64-1` 7.2.1-4.1. **No hipBLASLt.** ROCm root is `/usr` (hipcc in `/usr/bin`, clang in `/usr/lib64/rocm/llvm/bin`). |
| Power | AC, `platform_profile` = performance (as found, not changed). Battery 78 % "Not charging" (charge limit) the whole night. |
| Strata | Strata (github.com/Niko1221/Strata) origin/main `3c18849d1` (engine 0.1.78), sent to the P14 as a git bundle |
| llama.cpp | b12987 (commit ef708d40d, Vulkan), unchanged |
| Model | `UD-IQ4_NL/Qwen4-35B-A3B-UD-IQ4_NL-0000{1,2}-of-00002.gguf` + `MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf` (already on the P14, the P14's production model; nothing downloaded) |

## 2. How `./setup.sh --backend hip` fails on the P14

Same as the report on Strata issue #1625, with the newer wording. Fresh clone of origin/main, `./setup.sh --backend hip`, exit code **1**, about 2 s, at Step 1 (before any download or build; it only made `terminal/.venv`):

```
Strata - Qwen3.8-Flash-Next on a normal PC (a GPU + system RAM + CPU)

=== Step 1: checking your PC ===
  Your AMD GPUs:
    GPU 0: AMD Radeon 860M / 840M (Ryzen AI 300, Krackan Point, gfx1152), 16 GB VRAM - not supported - Strata's AMD backend runs on the RX 7900 XT / XTX (gfx1100), [... the supported list ...] only, this is gfx1152 (an integrated Radeon, not Strix Halo)

  [X]  no AMD GPU Strata can use
       the AMD backend runs on the RX 7900 XT / XTX (gfx1100), [... the supported list ...]

Setup stopped. Fix the item above and run it again - everything already done is kept and skipped.
```

Full text: `logs/setup-hip.log` on the laptop. Setup wrote nothing outside its own folder (checked with `find -newer`).

So setup is not a path on this chip at all: detection names the 860M correctly and refuses it. Everything below is a hand build.

## 3. The stock hand build does not compile for gfx1152

docs/AMD_HIP.md and the Strata author's #1625 comment say `-DCMAKE_HIP_ARCHITECTURES=gfx1152` "builds with a warning". On this toolchain the **configure** passes with the warning, the **build fails**, at q4_lite and at the default Flash-Next geometry alike:

```
engine/src/kernels/cuda/rdna_gr.cu:112:12: error: '__builtin_amdgcn_sdot4' needs target feature dot1-insts
engine/src/kernels/cuda/rdna_gr.cu:112:57: error: '__builtin_amdgcn_sdot4' needs target feature dot1-insts
engine/src/kernels/cuda/rdna_mmvq.cu:75:12: error: '__builtin_amdgcn_sdot4' needs target feature dot1-insts
```

Cause: both files pick `__builtin_amdgcn_sudot4` for a list of gfx11 / gfx12 names and fall back to the RDNA2 instruction (`sdot4`, `v_dot4_i32_i8`) for everything else. gfx1152 is gfx11 ISA (it has `dot9-insts`, not `dot1-insts`) but is not in the list. Logs: `logs/build-stock.log` (q4_lite), `logs/build-stock-flashnext-rdna.log` (default geometry). another tester never got this far: his `cmake` line had no `-S engine` and no `-DSTRATA_ENABLE_HIP=ON`, so he configured a CPU-only tree in the repo root.

Also found on the way (not gfx1152-specific): `strata --help` segfaults on this build. The usage text is one `fprintf` and contains "Decode about 3% slower": `% s` is read as a `%s` conversion. Fixed in patch 5.

## 4. Patches (branch `p14-gfx1152`, worktree (kept locally) format-patch output in (kept locally))

| # | Commit | What it does | Needed for |
|---|---|---|---|
| 1 | `69430b245` build fix | `rdna_gr.cu` / `rdna_mmvq.cu`: gfx1152 takes the gfx11 `sudot4` branch | **any** gfx1152 build ("portable" below = origin/main + this one patch) |
| 2 | `2a5d3135d` native dot4 | `__dp4a` / `hip_dp4a` use `v_dot4_i32_iu8` on gfx1152 instead of the 4-step byte loop. Integer, bit-identical. | decode speed |
| 3 | `a57c45b8d` matrix cores | gfx1152 joins every `#if defined(__gfx1100__) ... __gfx1151__` WMMA list (17 files) and the runtime gates `gfx_arch_is_gfx11_wmma`, `gcn_is_gfx11_wmma`, `igpu_prompt_defaults_arch`, so it gets what gfx1150 gets. Test updates: `arch_defaults_test`, and `native_grouped_parity` pins expert mode 0 for gfx1152 as it does for gfx1151. | the "custom" build |
| 4 | `ffbe65593` HALO_Q4 opt-in | An integrated gfx1152 may take `STRATA_HALO_Q4=1` (Strix Halo's Qwen4 switch) in a `-DSTRATA_HALO_Q4_BUILD=ON` build. Nothing changes without the variable or for gfx1151. Drafted by Neon, reviewed and run by me. | the "custom + HALO_Q4" build |
| 5 | `141ae95d4` `--help` | `3%%` in the usage text | not gfx1152-specific |
| 6 | `12847b4ac` host tests | `q4_opt.hpp`: two host test targets did not compile with `-DSTRATA_HALO_Q4_BUILD=ON -DSTRATA_BUILD_TESTS=ON` (an existing bug, not from patch 4) | tests of build 4 only |

ISA check that justifies 2 and 3 (P14, `logs/isa/`): clang 22 gives `-mcpu=gfx1152` exactly the target-feature set of gfx1150 and gfx1151, defines `__gfx1152__`, and emits byte-identical assembly for `__builtin_amdgcn_wmma_f32_16x16x16_f16_w32`, `..._bf16_w32`, `..._i32_16x16x16_iu8_w32` and `__builtin_amdgcn_sudot4` (`v_wmma_*`, `v_dot4_i32_iu8`). On the real 860M Strata's own parity tests then pass (section 6).

## 5. The working build recipe (exactly what ran)

openSUSE Tumbleweed with the distribution's ROCm 7.2 in `/usr`. No `-DCMAKE_HIP_COMPILER`, `--rocm-path` or `CMAKE_PREFIX_PATH` was needed: CMake finds `hipcc` and the ROCm packages by itself. On an `/opt/rocm` install add the four flags of docs/RADEON_780M.md section 2.

```sh
# source: origin/main 3c18849d1 + patches (git am /path/to/strata-p14-patches/000[1-3]*.patch; 0004-0006 for the HALO_Q4 build)
cd Strata
cmake -G Ninja -S engine -B build-gfx1152 -DCMAKE_BUILD_TYPE=Release \
  -DSTRATA_ENABLE_HIP=ON -DSTRATA_ENABLE_CUDA=OFF \
  -DCMAKE_HIP_ARCHITECTURES=gfx1152 \
  -DSTRATA_GEOMETRY=q4_lite            # Qwen4-35B-A3B; leave this flag out for Qwen3.8-Flash-Next
  # custom + HALO_Q4 build only: -DSTRATA_HALO_Q4_BUILD=ON
cmake --build build-gfx1152 --target strata -j 14      # 2.5 to 6 minutes on the P14
./build-gfx1152/strata --geometry                      # q4_lite ; --version -> strata 0.1.78

# model data from the GGUF files already on the disk (under 2 minutes, 23 GB, nothing re-quantized)
python3 -m venv venv && venv/bin/pip install -r terminal/requirements.txt
M=/path/to/models/qwen4
venv/bin/python terminal/tools/qwen4_split_gguf.py --gguf $M/UD-IQ4_NL/Qwen4-35B-A3B-UD-IQ4_NL-00001-of-00002.gguf --out data/trunk40.gguf
venv/bin/python terminal/tools/iq_pack.py --gguf data/trunk40.gguf --out data/pack-trunk40 --compat-bf16
venv/bin/python terminal/tools/make_profile.py --no-base --n-layer 40 --n-expert 256 --out data/expert-profile-40x256.bin
venv/bin/python terminal/tools/mtp_qwen4_rt.py --gguf $M/MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf --out data/mtp-rt

# serve (OpenAI API on 127.0.0.1:8099)
cd terminal && ../venv/bin/python serve/server.py --engine strata --host 127.0.0.1 --port 8099 --no-api-key --offline --config cfg.json
```

`cfg.json` (absolute paths in the real file; one per arm is saved as `cfg-<arm>-r<rep>.json` in the run folder):

```json
{"exe": "build-gfx1152/strata", "backend": "hip", "gpu": [0],
 "args": ["--pack", "data/pack-trunk40", "--native", "data/trunk40.gguf", "--native-dense-gguf", "data/trunk40.gguf",
          "--ple-gguf", "<...>/Qwen4-35B-A3B-UD-IQ4_NL-00002-of-00002.gguf",
          "--expert-profile", "data/expert-profile-40x256.bin", "--expert-cache", "auto", "--prefill", "4096",
          "--max-context", "32768", "--kv", "int8", "--spec", "2", "--vram-reserve-mib", "3072",
          "--mmap-experts", "--mtp", "data/mtp-rt"],
 "tokenizer": "data/pack-trunk40/tokenizer", "model_name": "qwen4-35b-a3b",
 "env": {"STRATA_NO_ARENA_THP": "1", "STRATA_PLE_AUTO_RAM": "0", "STRATA_ARENA_MMAP": "1"}}
```

Three settings in there are **not optional on this laptop** (section 7): `--mmap-experts`, `STRATA_ARENA_MMAP=1` and `STRATA_PLE_AUTO_RAM=0`. `--mtp` is the only line that differs between the MTP and non-MTP arms.

Build names used below:

| Name | Source | Extra cmake | Extra environment |
|---|---|---|---|
| portable | origin/main + patch 1 | - | - |
| dot4 | + patch 2 | - | - |
| custom | + patch 3 | - | - |
| custom + prompt set | same binary | - | `STRATA_IGPU_PROMPT_SET=1` |
| custom + HALO_Q4 fast | + patches 4-5 | `-DSTRATA_HALO_Q4_BUILD=ON` | `STRATA_HALO_Q4=1` (and `STRATA_HC_Q8=1` where named) |

## 6. Results

Method: the five-prompt set of the #9084 tests (`window-mtp.py`, QUAL=1): short paragraph (256 max), one-sentence summary of a 4.4K-token prompt (200 max), math word problem, Python function, planets list (300 max each), after one warm-up request. Temperature 0, seed 1, thinking off, non-streaming, context 32768, one slot. A fresh server per arm and round, 3 rounds, arms interleaved, every prompt prefixed by an 8-character tag that depends on the round and the prompt (so nothing is served from a cache, and every arm gets the same text in a round). Numbers are the servers' own `timings`; a wall-clock cross-check (tokens / (wall - prompt time)) agrees within 0.1 tok/s everywhere except llama.cpp + MTP on math (26.1 against 26.7). Cells are the median of 3 rounds (min-max). Strata: `--kv int8 --spec 2`, with or without `--mtp`. llama.cpp: the P14's production flags (`-ngl 99 -t 8 --flash-attn on --jinja --no-warmup`, MTP = `--model-draft ... --spec-type draft-mtp --spec-draft-n-max 2`) at `-c 32768 -np 1`, f16 KV.

All of it at the laptop's **sustained 29 W** (a burn-in arm runs first; APU package power read from amdgpu hwmon was 29.0 W median in every arm). Run folder: `runs/main4` (clean rerun, section 9 says why).

### 6.1 Decode, tok/s

| Arm | short decode | after the 4.4K prompt | math | code | planets | mean of 5 | drafts accepted |
|---|---:|---:|---:|---:|---:|---:|---:|
| Strata portable (patch 1) | 12.6 (12.6-12.6) | 12.6 (12.4-12.6) | 13.7 (13.1-14.0) | 13.1 (13.0-13.2) | 12.7 (12.6-12.7) | **12.9** | - |
| Strata portable + MTP | 15.2 (15.1-15.3) | 15.0 (14.4-15.0) | 16.3 (16.3-16.4) | 15.8 (15.6-16.1) | 15.3 (15.2-15.8) | **15.5** | 88 % |
| Strata dot4 (patches 1-2) | 15.7 (15.7-15.8) | 15.4 (15.3-15.5) | 17.8 (16.7-18.6) | 16.4 (16.1-16.5) | 15.7 (15.7-15.7) | **16.2** | - |
| Strata custom (patches 1-3) | 15.3 (15.2-15.4) | 15.1 (15.0-15.2) | 17.6 (17.3-18.3) | 16.1 (15.9-16.2) | 15.4 (15.4-15.4) | **15.9** | - |
| Strata custom + MTP | 20.6 (20.4-20.8) | 19.6 (19.3-19.6) | 22.1 (22.0-22.3) | 21.7 (21.5-21.8) | 21.1 (20.9-21.3) | **21.0** | 87 % |
| Strata custom, `STRATA_PF_FUSED=0` | 15.4 (15.3-15.4) | 15.2 (15.0-15.2) | 17.6 (16.3-18.3) | 16.1 (15.9-16.2) | 15.4 (15.2-15.4) | **15.9** | - |
| Strata custom + prompt set | 15.4 (15.2-15.4) | 15.1 (14.7-15.6) | 17.1 (16.6-17.7) | 16.0 (15.9-16.1) | 15.4 (15.4-15.4) | **15.8** | - |
| Strata custom + HALO_Q4 fast + HC_Q8 | 18.1 (18.0-18.1) | 17.5 (17.5-17.6) | 19.4 (19.1-19.4) | 18.5 (18.4-18.5) | 18.0 (17.8-18.0) | **18.3** | - |
| Strata custom + HALO_Q4 fast + MTP | 21.5 (21.3-23.1) | 21.4 (20.7-21.7) | 23.2 (22.7-23.7) | 23.2 (23.2-23.7) | 22.1 (21.8-22.4) | **22.3** | 86 % |
| Strata custom + HALO_Q4 fast + HC_Q8 + MTP | 21.3 (21.3-22.7) | 21.8 (21.1-21.8) | 23.7 (23.6-24.4) | 23.6 (23.6-23.7) | 22.8 (22.7-22.9) | **22.6** | 87 % |
| llama.cpp b12987 (Vulkan) | 20.2 (20.1-20.2) | 19.3 (19.3-19.3) | 20.0 (20.0-20.0) | 20.0 (20.0-20.0) | 20.0 (19.9-20.0) | **19.9** | - |
| llama.cpp + MTP | 22.3 (21.6-24.3) | 24.1 (23.2-25.3) | 26.7 (26.4-28.6) | 25.3 (25.1-25.7) | 26.0 (25.6-26.2) | **24.9** | 67 % |

### 6.2 Prefill, tok/s

| Arm | 4.4K-token prompt (4,431 tokens Strata, 4,418 llama.cpp) | time to read it | short prompts (40-90 tokens) |
|---|---:|---:|---:|
| Strata portable | 94.7 (94.6-95.2) | 46.8 s | ~22 |
| Strata dot4 | 112.3 (112.1-113.7) | 39.5 s | ~35 |
| Strata custom | 113.3 (113.3-114.5) | 39.1 s | ~36 |
| Strata custom, `STRATA_PF_FUSED=0` | 112.4 (112.3-112.8) | 39.4 s | ~36 |
| Strata custom + prompt set (`STRATA_IGPU_PROMPT_SET=1`) | **237.3** (235.0-244.7) | 18.7 s | ~36 |
| Strata custom + HALO_Q4 fast (+ HC_Q8) | **286.6** (286.0-297.1) | 15.5 s | ~38 |
| Strata, any arm + MTP | within 2 % of the same arm without it | | |
| llama.cpp | **283.0** (283.0-284.5) | 15.6 s | ~80 |
| llama.cpp + MTP | 253.0 (252.2-253.1) | 17.5 s | ~75 |

### 6.3 What each step buys (ratios from the tables)

| Step | Decode | 4.4K prefill | Same greedy text as portable? |
|---|---:|---:|---|
| patch 2, native dot4 | x1.26 | x1.19 | yes, 15 of 15 replies |
| patch 3, matrix-core kernels (defaults) | x0.98 (noise to -2 %) | x1.01 | 12 of 15 (see 6.4) |
| + `STRATA_IGPU_PROMPT_SET=1` | x1.00 | x2.09 | 9 of 15 (prompt-side rounding) |
| + patch 4 and `STRATA_HALO_Q4=1` (+ `STRATA_HC_Q8=1`) | x1.15 | x2.53 | 0 of 15 (the lossy set) |
| MTP (`--mtp`, `--spec 2`) | x1.20 portable, x1.32 custom, x1.23 fast | x0.98 | yes, 15 of 15 against the same arm without MTP |

Things tried once (`runs/explore2`, 1 round, tainted by the stray process of section 9 but the direction is clear) and **not** worth it here: the gfx1151 "exact switch" table (GDN_HEAD, GDN_PP=2, GDN_CONVL2, GDN_NOY, ATTN_LANECELL, TSUM, LFUSE, GDN_SPLIT, QFUSE, PLE_BATCH, SMALL_UNR=3) made the 4.4K prefill **slower** (113 -> 66 tok/s) and the decode after it slower (14.9 -> 12.9), with identical text; `STRATA_HALO_Q4_EXACT=1` alone was +1 % decode; `--spec 3` and `--spec 4` lost to `--spec 2` on short prompts (19.1 and 16.8 against 20.7); `--kv fp16` and `STRATA_EXP_MODE=0` changed nothing in speed. `STRATA_HC_Q8=1` alone is +6 % decode and `STRATA_HIP_FAST_DEC=1` alone +4 %, both lossy.

### 6.4 Correctness

- **Coherent**: every reply of every arm reads correctly; the math answer (9:40 pm) is right in every arm and round where the reply finished (23 of 36 in main4; the other 13 are the same verbose LaTeX-style working cut at 300 tokens on its way to 9:40, never a wrong result). No reasoning text leaked in any arm.
- **Deterministic**: Strata gives byte-identical text for the same arm across separate runs hours apart (main1 against main4: 15 of 15 for portable, custom, HALO_Q4 fast; llama.cpp also 15 of 15).
- **Portable and custom agree where they should**: portable = dot4 = custom with `STRATA_PF_FUSED=0` in 15 of 15 replies. Custom at its defaults differs in 3 of 15 (math in rounds 1 and 2, the 4.4K summary in round 3): the cause is the fused int8 prompt experts, which patch 3 turns on by default for gfx1152 because that is gfx1150's rule (`igpu_fused_prompt_default`). They round the prompt differently and a near-tie token flips; `STRATA_EXP_MODE=0` did not change a single reply, so expert mode 8 is not the cause. On this card and model the fused prompt experts bought **no** prefill speed (113.3 against 112.4), so the Strata author may prefer to leave them off for gfx1152. That is a maintainer decision; the patch mirrors gfx1150.
- **MTP is free of side effects in Strata** (same text with and without, 15 of 15 in three different builds). llama.cpp's MTP draft changes its greedy text (0 of 15 same as llama.cpp without it).
- **Against llama.cpp**: different engines, different rounding, so the texts diverge after some tokens (0 of 15 full replies identical); the 64-token warm-up reply was byte-identical between Strata (all exact arms) and llama.cpp in the smoke runs.
- **Strata's own tests on the real card** (417 registered, `ctest -E 'ple_parity|platform_memory_test'`):

| Build | Geometry | Failed | Which |
|---|---|---:|---|
| portable | Flash-Next (default) | 4 | `hip_prompt_attn_wmma` (no kernels for the card), `bf16_gemv_parity` (abort), `conversation_copy_streams_test` (first stream takes 145 MiB), `quant_parity` (CPU, gcc 16) |
| custom | Flash-Next (default) | 7, then 6 | the last three above; `native_grouped_parity` until it pins expert mode 0 for gfx1152 like it does for gfx1151 (now in patch 3, re-run: passes); `hip_prefill_fused_iq_q6k` / `_tq` / `_tqh` ("not covered by the native kernels": those formats are wired for gfx12 / RX 7900 / Strix Halo only, and the tests used to skip on this card) |
| portable / custom | q4_lite | 18 / 21 | the same plus fixtures that hard-code Flash-Next shapes (`hip_gdn_chunked*`, `hip_prefill_gr_write_norm_parity`, `expert_layout_test`, ...); both pass at the default geometry |

  With patch 3 these go from skipped or failed to **passed** on the 860M: `hip_prompt_attn_wmma`, `hip_prefill_wmma_gemm_parity`, `hip_prefill_fused_moe`, `hip_prefill_fused_iq`, `hip_prefill_fused_iq_f16`, `hip_gr_upmix_parity`, `hip_pf_cover_test`; `hip_intrinsics` (dot4), `native_i8_parity`, `qsa_parity`, `qsa_topk_parity`, `hip_gemm_f16_io_parity`, `hip_router_fast` pass too. The HALO_Q4 build passes the same GPU tests as custom; with `STRATA_HALO_Q4=1` in the test environment `hip_prompt_attn_wmma` and `hip_gdn_rec_head` exceed their exact-path tolerances, which is what the lossy forms do (not compared against a real Strix Halo).
- **Not measured**: KL or any quality benchmark of the lossy arms, contexts past 4.4K tokens, the default Flash-Next model, pictures, more than one request at a time.

## 7. Memory on a 46 GiB UMA laptop (the part a second tester will hit first)

HIP on this APU allocates from GTT, that is from system RAM. The 16 GiB BIOS carve-out is not used at all (`mem_info_vram_used` stays at 1.3 GiB with Strata; llama.cpp's Vulkan fills it to 15.9 GiB and adds 6 to 9 GiB of GTT). So everything Strata loads competes with the desktop for the 46.7 GiB.

| Config | What happened | Free RAM while serving |
|---|---|---:|
| Engine defaults | The residency policy chose `--ple-io ram` (10.7 GiB table), then the 17 GiB expert arena was registered and copied into a 17 GiB expert cache (it had computed 636 slots from "4.31 GiB free" and still filled 10,240). MemAvailable 0.5 GiB, the kernel swapped about 7.6 GB of the desktop out, my watchdog killed the engine at 19:28. | - |
| + `STRATA_PLE_AUTO_RAM=0` | Starts and answers, but the arena and its copy in the cache are both resident. One "the graphics driver paused the GPU for 460 ms" line. | 1.3 GiB |
| + `--mmap-experts` + `STRATA_ARENA_MMAP=1` | All 10,240 experts in the GPU cache, the file-backed arena handed back. Same greedy text, same speed. **Used for every number in this report.** | 13 to 16 GiB (llama.cpp: 19 to 22) |

The reporter on #1625 has a machine with 30.6 GiB. The same model cannot keep all experts on the GPU there; the engine will size the cache down and compute the rest on the CPU, which I could not measure. A smaller quant (the GSQ-RCO IQ2_S / IQ3_XXS files of docs/QWEN4_35B.md) would be the thing to try, and their GTT limit may need raising (`ttm.pages_limit`; the P14 has 36 GiB set).

Load time: Strata 18 to 27 s to ready, llama.cpp 8 to 9 s (warm file cache).

## 8. llama.cpp with MTP: 32 to 33 tok/s did not reproduce

A relayed figure said llama.cpp with MTP gets 32 to 33 tok/s on the P14. Tonight, same binary and model:

| Case | tok/s |
|---|---:|
| five-prompt set, thinking off, ctx 32768 (table 6.1) | 22.3 to 26.7 by prompt, mean 24.9, drafts accepted 67 % |
| cool start (Tctl 48 C, 34 W for the first minute), short prompt, two rounds | 24.5, 22.9 |
| production flags exactly (`-c 262144`, thinking at the template default), short prompt / code prompt | 23.1 / 24.9 |
| same, thinking off, code prompt, 600 tokens | 27.7 (drafts 77 %) |
| same, temperature 0.7, bash-script prompt | 22.3 |

The rate follows draft acceptance, so a more predictable workload (long code, agent tool calls) could reach the 30s; I did not find one tonight. The preset file's own comment says "~22-23 t/s". Log: `logs/diag.log`, `logs/llama-prod-diag.log`.

## 9. Caveats, incidents, and what I left on the P14

- **Thermals and power**: profile `performance`, fan at about 5,580 rpm all night. The APU gives 36 to 42 W for the first minute or two from cold and then holds 29 W; all tables are at 29 W. Tctl during requests peaked at 75 to 77 C; it touched 95 C for single samples during model loads. A cool start (`runs/cool2`: Tctl about 50 C, 32 to 34 W for the first requests) did not clearly help either engine on the short prompt: llama.cpp + MTP 24.5 and 22.9 tok/s in two rounds (sustained: 22.3, range 21.6-24.3), Strata HALO_Q4 fast + MTP 23.5 and 21.5 (sustained: 21.5).
- **Battery**: 78 %, "Not charging" (charge limit) in every sample of every run. No run is invalid for battery.
- **My mistake 1, swap**: the first Strata start (engine defaults) pushed about 7.6 GB of the desktop session into swap at 19:28. Nothing was killed, no OOM, no amdgpu reset in the kernel log. Swap is still about 9 GB used; it cannot be swapped back in without root, so the first click on a swapped-out application lags for a few seconds.
- **My mistake 2, a spinning helper**: a standalone input logger I started at 21:14 looped on one CPU core at 100 % until I killed it at 23:26. `runs/explore2`, `runs/main1` and `runs/main2` ran beside it. I reran the whole matrix clean (`runs/main4`); the clean numbers are 2 to 4 % higher for Strata and unchanged for llama.cpp, and every reply is byte-identical to the tainted run. The tainted runs are kept as logs only.
- **My mistake 3, a shadowed module**: a helper named `bench/math.py` broke the first start of two follow-up runs (they exited at once; renamed, rerun).
- **Crash notifications on the desktop**: `strata --help` (SIGSEGV, the bug of patch 5) and two test programs that abort by design in four test runs (`bf16_gemv_parity`, `q2_bitplane_parity`) left core dumps in systemd-coredump, each raised the P14's "Process crashed / Ask the agent" notification. The core files are root-owned and age out on their own.
- **One build detail**: the HALO_Q4 arms were measured with the binary of commit `141ae95d4`; patch 6 came after and was compile- and test-checked (`nv_defaults_test`, `adapt_fetch_default_test` pass, `--help` exits 0 with 309 lines). It does not change a HIP translation unit's meaning.
- **Not verified, from Neon's review**: `kfd_quiet.hpp` `gfx_in_class` lacks gfx1152 (110502) although `arch_defaults.cpp` already puts gfx1152 in the same KFD class, so `GPU_PINNED_MIN_XFER_SIZE` is not set for it unless `STRATA_ARENA_MMAP=1`; and several grids are sized from `multiProcessorCount`, which is 4 here for an 8-CU part. Both are notes for the Strata author, not patched.
- Neon (Gemini 4 Neon) wrote the gate inventory and the first draft of patch 4 and reviewed patches 1-3 for mismatched gates (none found). I read its diffs, corrected one message, and every claim used above was checked on the card. Codex was not needed.

