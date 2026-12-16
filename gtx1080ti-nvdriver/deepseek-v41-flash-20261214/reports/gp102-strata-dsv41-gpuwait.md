# GP102 `strata-dsv41` Decode GPU-Wait Diagnosis (`~365 ms` `head_ms`)

**Date:** 2026-12-14  
**Host / Hardware:** `cha0tikbench`, 2× NVIDIA GTX 1080 Ti (GP102, `10de:1b06`, `sm_61`, 11 GB GDDR5X each)  
**Driver:** `nvidia_rs.ko` (`nvdriver` PR `#545` signed Pascal runtime, `gp10x_boost3=1`, `gp10x_mclk_p0=3`)  
**Engine / Pack:** Strata v0.2.13 `strata-dsv41` (`~/engines/strata-dsv41/build-dsv41-sm61/strata-dsv41`, built `-O3 -DNDEBUG` for `sm_61`), DeepSeek V4.1 Flash 476B (`ISTA-DASLab GSQ-RCO Coder IQ2_XXS`, `pack-coder`, 389-token prompt, 200-token decode, `--gpus 0,1 --cpu-threads 7 --ssd-cache 34`)

---

## Executive Summary

1. **Not an `nvdriver` bug.** Under `nvidia_rs.ko`, both GTX 1080 Tis boost cleanly to P0 (**1936–1987 MHz GPC**, **5508 MHz MEM**), sustain **418 GB/s** raw `float4` VRAM read bandwidth across multi-GB allocations, sustain **240 GB/s** on the exact same `Q5_K` GEMV math, and incur only **0.05–0.08 ms/tok** for inter-layer and cross-GPU (`cudaStreamWaitEvent`) handoffs.
2. **Root cause is an engine-side Pascal (`sm_61`) L1-cache bypass in `ds4_iq.cu` (and `ds4_gguf.cu`).** `strata-dsv41` passes weight/activation pointers inside by-value parameter structs (`Jobs J`, `Args a`, `BfJobs J`). On CUDA, `nvcc` only emits read-only/TEX-cached `LDG.E.CI` loads for top-level `const T* __restrict__` kernel arguments—never for pointer fields inside structs. On Volta+ (`sm_70+`), plain `LDG.E` still caches in unified L1; on **Pascal (`sm_61`)**, plain `LDG.E` **bypasses L1 completely** and sends every load straight to L2.
3. **Catastrophic 12–22× bandwidth cliff on `Q5_K` dense weights.** In `pack-coder`, all dense attention (`wq_b`, `wo_a`, `wo_b`), shared expert (`s1`, `s2`, `s3`), `engram`, and `head` tensors are `Q5_K`. Inside `decode_b<kQ5_K>` (`src/dsv41/ds4_iq.cu`), 8 lanes per warp repeatedly load the same 176-byte-strided `qh[32]` / `qs[32]` / `scales[12]` / `d` / `dmin` fields via 21 scalar `ld4`/`u16`/`u8` loads per sub-block. Without L1 caching on Pascal, `mv_kernel<kQ5_K, 1>` collapses from **236 GB/s → 9.5–22 GB/s**, burning **283 ms/tok** (out of ~325 ms GPU compute).
4. **Verified fix speeds up decode from `2.66 tok/s` to `5.48–7.15 tok/s` (`2.1–2.7×`, beating `llama.cpp`'s `4.0 tok/s`).** Using explicit `__ldg()` (`LDG.E.CI`) in `ds4_iq.cu` (and optionally `-Xptxas=-dlcm=ca` on decode kernels) cuts total GPU compute per token from **325.2 ms → 42.7 ms (`7.6×`)** and drops `head wait` from **363.5 ms → 128.7 ms** (now bounded by the ~99–134 ms CPU lane).
5. **Bonus bug found (`DS4_PROF=1` segfault, exit `-11`).** In `src/dsv41/ds4_model.cu:1783`, `prof_collect()` declares `double sample_ms[6] = {};` on the stack, while chunked prompt profiling (`prof_chunk`, prompts ≥ 96 tokens) records stages `0..10`, overflowing `sample_ms[m.stage]` on the stack immediately during prefill (and line `1822` copies only `4` stages instead of `11`). `DS4_PROF=1 DS4_PROF_SYNC=1` avoids the crash because line `12989` disables `prof_chunk` when `prof_sync_on` is set.

---

## 1. Measured Per-Stage Breakdown (Before vs. After)

### Coarse Stage Breakdown (`DS4_PROF=1 DS4_PROF_SYNC=1`, 30 tokens, unmodified binary)

- Baseline 30-token decode (`A_base`, no prof): `2.43 tok/s`, `layers 8.86 ms`, `CPU lane 149.10 ms`, `head wait 402.69 ms`.
- `DS4_PROF=1 DS4_PROF_SYNC=1` (`B_profsync`): `455.94 ms/tok` GPU total:
  - Between layers: **0.08 ms**
  - Attention: **220.43 ms**
  - Routing + shared expert: **74.25 ms**
  - VRAM experts `moe_gate_up`: **8.97 ms**
  - Waiting for CPU lane (`wait_seq`): **141.68 ms**
  - VRAM experts `down + post`: **10.54 ms**
- `DS4_SYNC=1` (`C_sync_phases`, host-driven sync bypassing `wait_seq_kernel`): `routing waits 291.74 ms` (confirms `attention + routing/shared = ~292–295 ms` independent of `wait_seq_kernel`).

### Fine Per-Kernel Breakdown (CUDA Events, 40 Layers + Head, ms/tok)

Measured with a temporary CUDA-event instrumented build (`sample_ms[16]` fix + 15 per-op event brackets in `layer()` and `head_rows_dev()`, zero `cudaStreamSynchronize` between ops):

| Stage | Operation | Quant | Bytes / tok | Stock `sm_61` (ms/tok) | Effective BW (stock) | Patched (`__ldg` + `-dlcm=ca`) | Speedup |
|---:|---|---|---:|---:|---:|---:|---:|
| `[0]` | `engram` (`eg_wkv`) | `Q5_K` + H2D | — | 9.118 | — | **3.619** | 2.5× |
| `[1]` | `hc_attn` (`hc_mix_split`+norm) | `F32` | 79 MB | 1.097 | 72 GB/s | 1.105 | 1.0× |
| `[2]` | `wq_a + wkv` (`q8_mv_kernel`) | `Q8_0` | 390 MB | 3.308 | 118 GB/s | **1.648** | **2.0×** |
| `[3]` | **`wq_b + rope`** (`mv_kernel`) | **`Q5_K`** | **1,153 MB** | **100.966** | **11.4 GB/s** | **5.265** | **19.2×** |
| `[4]` | `attn_core` (KV + sparse attn) | `FP8/BF16` | — | 8.376 | — | 8.317 | 1.0× |
| `[5]` | **`wo_a`** (`mv_kernel`, 8 slices) | **`Q5_K`** | **923 MB** | **40.846** | **22.6 GB/s** | **3.502** | **11.7×** |
| `[6]` | **`wo_b`** (`mv_kernel`) | **`Q5_K`** | **1,153 MB** | **56.086** | **20.6 GB/s** | **4.129** | **13.6×** |
| `[7]` | `hc_ffn` (`hc_mix_split`+norm) | `F32` | 79 MB | 1.097 | 72 GB/s | 1.109 | 1.0× |
| `[8]` | `route + ahead` (`gemv_f32`) | `BF16` | 79 MB | 1.473 | 54 GB/s | 1.428 | 1.0× |
| `[9]` | **`shared_gu`** (`s1`, `s3`) | **`Q5_K`** | **649 MB** | **43.423** | **14.9 GB/s** | **2.644** | **16.4×** |
| `[10]` | **`shared_dn`** (`s2`) | **`Q5_K`** | **324 MB** | **27.680** | **11.7 GB/s** | **1.484** | **18.7×** |
| `[11]` | `moe_gu` (`gate_up_kernel`) | `IQ1_M`/`IQ2_XXS` | ~650 MB | 8.048 | ~81 GB/s | **3.350** | **2.4×** |
| `[13]` | `moe_dn` (`down_kernel`) | `IQ1_M`/`IQ2_XXS` | ~325 MB | 9.694 | ~34 GB/s | **3.649** | **2.7×** |
| `[14]` | **`head`** (`head_rows_dev`) | **`Q5_K`** | **455 MB** | **13.961** | **32.6 GB/s** | **1.472** | **9.5×** |
| — | **Total GPU compute (excl. `wait_seq`)** | — | **~5.7 GB** | **325.17 ms** | — | **42.72 ms** | **7.6×** |
| `[12]` | `wait_seq` (CPU-lane wait) | host-mapped flag | — | 136.679* | — | 180.830* | *(CPU-bound)* |

*\*Note: `wait_seq` grows slightly when GPU compute shrinks from 325 ms to 43 ms because the CPU lane (`~100–185 ms` depending on RAM-store hit rate) has less GPU compute ahead of it to hide behind, and on 20–30-token runs cold SSD misses are higher (`~30/tok`) than on 200-token steady-state runs (`~15–18/tok`).*

---

## 2. Root Cause Proof (Standalone Microbenchmark + SASS)

### GPU Clocks & Raw `nvdriver` Bandwidth Check

Sampling `/sys/class/hwmon/hwmon{2,3}` at 1 Hz during `strata-dsv41` confirmed both GTX 1080 Tis run at full P0 clocks throughout decode (`gpc=1936–1987 MHz`, `mem=5508 MHz`, `pwr=125–212 W`).

A standalone CUDA microbenchmark (`/tmp/bench_ab.cu` + `/tmp/bench_bisect.cu`, compiled with `nvcc 12.9 -O3 -arch=sm_61` and run on GPU0 `0000:01:00.0` under `nvidia_rs.ko`) tested 40 distinct `cudaMalloc`'d `32768 × 1280` `Q5_K` matrices (`1.15 GB` total, matching 40× `wq_b`) both below and above a `5.5 GB` VRAM filler allocation:

| Benchmark Variant (40 × `wq_b` = 1.15 GB, `sm_61`) | Time (ms) | Effective BW | SASS Load Opcode | Regs / Spills |
|---|---:|---:|---|---:|
| `raw_bw` (`float4` streaming read, 1.15 GB) | 2.84 | **406.8 GB/s** | `LDG.E.CI.128` | 13 / 0 |
| `V0` verbatim `mv_kernel(const Jobs J)` (640B struct + sync) | **121.77** | **9.5 GB/s** | **`LDG.E`** (L1 bypass) | 32 / 0 |
| `V1` `mv_kernel(const Jobs J)` (no `__syncthreads`) | **119.00** | **9.7 GB/s** | **`LDG.E`** (L1 bypass) | 32 / 0 |
| `V2` `mv_kernel(const MvJob b)` (80B struct) | **109.65** | **10.5 GB/s** | **`LDG.E`** (L1 bypass) | 32 / 0 |
| `V3` `mv_kernel(const Jobs J)` + local `__restrict__` pointers | **108.04** | **10.7 GB/s** | **`LDG.E`** (L1 bypass) | 32 / 0 |
| `V4` scalar `const uint8_t* __restrict__ w0, ...` args | **4.89** | **236.1 GB/s** | **`LDG.E.CI`** (L1/TEX cached) | 32 / 0 |
| `V0` compiled with `-Xptxas -dlcm=ca` | **6.36** | **181.4 GB/s** | `LDG.E` (global L1 enabled) | 32 / 0 |
| `V0` with explicit `__ldg()` (`LDG.E.CI`) without `-dlcm=ca` | **5.05** | **228.2 GB/s** | **`LDG.E.CI`** (L1/TEX cached) | 32 / 0 |
| `V2` with explicit `__ldg()` (`LDG.E.CI`) without `-dlcm=ca` | **4.81** | **240.1 GB/s** | **`LDG.E.CI`** (L1/TEX cached) | 32 / 0 |

Both `LO_VA` (no filler) and `HI_VA` (after 5.5 GB filler) produced identical timings (`121.99 ms` vs `122.06 ms` for `V0`; `5.41 ms` vs `5.43 ms` for `V4`), ruling out any VRAM size, VA-range, or page-table regression in `nvidia_rs.ko`.

### Why This Happens Only on Pascal (`sm_61`) / Maxwell (`sm_52`)

`cuobjdump --dump-sass` confirmed the sole difference between `V2` (`109.65 ms`) and `V4` (`4.89 ms`) — identical 32 registers, 0 spills, identical arithmetic:
- `V2` (`const MvJob b`): emits `LDG.E R19, [R4+-0x18]` (no `.CI`).
- `V4` (`const uint8_t* __restrict__ w0`): emits `LDG.E.CI R24, [R2+-0x14]`.

On Pascal (`sm_61`), global loads without `.CI` bypass the 48 KB/SM L1/TEX cache by default (unless compiled with `-Xptxas -dlcm=ca`). Passing pointers inside a struct (`Jobs J`, `Args a`, `BfJobs J`) prevents `nvcc` from proving read-only non-aliasing across the struct boundary, silently disabling `LDG.E.CI`. Every thread in `decode_b<kQ5_K>` then hits L2 directly for 176-byte-strided redundant reads of `qh[32]`, `qs[32]`, `scales[12]`, `d`, `dmin`, and shared activations `xq`/`xd`, causing a **22.5×** slowdown. On Volta+ (`sm_70+`), unified L1 caches plain `LDG.E` automatically, hiding the bug on newer architectures.

### Ruling Out Other Suspects

- **`nvdriver` mapped/registered host memory & cross-device sync:** `between layers` (including GPU0→GPU1 `cudaStreamWaitEvent` bounce) measures **0.05–0.08 ms/tok**. `wait_seq_kernel` spinning on host-mapped `resps[slot].seq` without `__nanosleep` on `sm_61` did not degrade the CPU lane (`CPU lane` measured `98.95 ms` in our 7.15 tok/s run vs `105.59 ms` baseline).
- **`cublasGemmEx` `16F->32F` with `TENSOR_OP`:** Used in prompt GEMMs (`prompt: 39.7 tok/s`), not on the `T=1` decode path.
- **`exl3` shared-memory warning (`49152` vs `59392` B):** Only applies to multi-token verify windows (`T > 1`, speculative decoding); `--dspark none` decodes `T = 1`.

---

## 3. End-to-End 200-Token `speed.py` Verification

All runs: `--pack pack-coder --n 200 --max-context 4096 --dspark none --gpus 0,1 --cpu-threads 7 --ssd-cache 34` (zero profiling flags, identical `speed.py` harness):

| Build | Prompt (389 tok) | Decode (200 tok) | `head wait` / tok | `CPU lane` / tok | SSD wait / tok |
|---|---:|---:|---:|---:|---:|
| Stock `sm_61` (`speed-run.out` baseline) | 39.73 tok/s (9.79 s) | **2.66 tok/s** (74.68 s) | **363.54 ms** | 105.59 ms | 41.5 ms |
| `__ldg()` in `ds4_iq.cu` + `-Xptxas=-dlcm=ca` (`ds4_iq.cu`, `ds4_gguf.cu`) | 35.61 tok/s (10.92 s) | **7.15 tok/s** (27.81 s) | **128.65 ms** | 98.95 ms | 32.8 ms |
| Pure `__ldg()` (`rd_ro`) in `ds4_iq.cu` (no `-dlcm=ca`) | **38.60 tok/s** (10.08 s) | **5.48 tok/s** (36.35 s)* | **166.69 ms*** | 133.73 ms* | 62.6 ms* |

*\*In the pure-`__ldg()` run, SSD miss wait was 29.8 ms/tok higher (`62.6` vs `32.8 ms`, 16.2 vs 14.7 misses/tok, plus `q8_mv_kernel` in `ds4_gguf.cu` was not yet given `__ldg()`). Subtracting the `34.8 ms` CPU-lane difference leaves `~132 ms` `head wait`—matching the `-dlcm=ca` decode GPU speed without the `-10%` prompt GEMM tile regression caused by global `-dlcm=ca` L1 thrashing (`expert kernels total`: `2610 ms → 3606 ms` under `-dlcm=ca`).*

---

## 4. Recommended Clean Fix for `strata-dsv41`

1. **Add a tiny `rd_ro(const T* p)` helper (`__ldg(p)` under `#if defined(__CUDA_ARCH__) && !defined(STRATA_USE_HIP)`, `*p` elsewhere)** in:
   - `src/dsv41/ds4_iq.cu`: `ld2`, `ld4`, `h2f`, `q4k_scale`, `decode_fast_b` weight loads (`IQ1_M`/`IQ2_XXS`/`IQ2_XS`), and activation loads (`xp`, `xd`, `hp`, `hd`) in `mv_kernel`, `gate_up_kernel`, and `down_kernel`.
   - `src/dsv41/ds4_gguf.cu`: `q8_mv_kernel`, `bf16_mv_kernel`, and `mx_mv_kernel` weight/activation loads.
   - **Avoid** file-wide `-Xptxas=-dlcm=ca` on `ds4_iq.cu`, as it slows the prompt GEMM tiles (`set_kernel`) by ~10%.
2. **Fix `DS4_PROF=1` stack buffer overflow** in `src/dsv41/ds4_model.cu`:
   - Line 1783: `double sample_ms[16] = {};` (was `[6]`, overflowed by `prof_chunk` stages `6..10`).
   - Line 1822: `const int stages = chunk_sample ? 11 : 6;` (was `4 : 6`).

*(The `~/engines/strata-dsv41` worktree on `cha0tikbench` was left untouched with only the pre-existing two `sm_61` WMMA guards; all test builds were compiled into `/tmp` and cleaned up.)*
