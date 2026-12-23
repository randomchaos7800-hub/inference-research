# Neon sm_61 Kernel Notes (GTX 1080 Ti, Card 0)

Started: 2026-12-22

## 1. Static / SASS Analysis (before GPU runs)

### Model tensor mix (`Muse-Glimmer-1.5-30B-GSQ-RCO-IQ2_XS.gguf`, 26.51B 2D weights excl. `token_embd`)
- `IQ2_S`  (`qt=22`): 6.58B (24.8%, 63 mats — 46 FFN), baseline T=1: **89.0 GB/s** (15.06 ms/r in homogeneous stats + heterogeneous FFN share)
- `IQ2_XS` (`qt=17`): 5.30B (20.0%, 55 mats — 36 FFN), baseline T=1: **120.8 GB/s** (6.96 ms/r in homogeneous stats + heterogeneous FFN share)
- `IQ2_XXS`(`qt=16`): 3.91B (14.7%, 58 mats), baseline T=1: **153.3 GB/s** (SMEM-staged 2 KiB)
- `IQ3_XXS`(`qt=18`): 2.80B (10.6%, 33 mats), baseline T=1: **165.2 GB/s** (SMEM-staged 1 KiB)
- `IQ1_M`  (`qt=29`): 1.69B (6.4%), baseline T=1: 92.7 GB/s
- `Q3_K`   (`qt=11`): 1.61B (6.1%, incl. `lm_head` 6656x202048), baseline T=1: 165.5 GB/s
- `Q2_K`   (`qt=10`): 1.50B (5.6%), baseline T=1: 230.2 GB/s
- `Q2_0`   (`qt=42`): 1.31B (4.9%), baseline T=1: 164.1 GB/s
- `IQ1_S`  (`qt=19`): 1.07B (4.0%), baseline T=1: 102.4 GB/s
- `IQ3_S`  (`qt=21`): 0.56B (2.1%), baseline T=1: 157.1 GB/s
- `Q8_0`   (`qt=8`):  0.18B (0.7%, 104x 6656x256 `wk`/`wv`), baseline T=1: 137.5 GB/s
- Only 36/265 IQ* matrices fit in the 1.23 GiB R4 headroom shadow; the remaining ~229 matrices run direct `glimmer_gemv_q8_1`.

### Root causes identified
1. **Wide verify (`T = 4..16`) on `sm_61` (`W=16` = 656 ms, ~41 ms/slot):**
   - `project_inner` Section 3 falls through `allow_tc16(w)` (requires `sm >= 75`) into `r4::launch_r4_dp4a` (tiled in chunks of `T=4`, so 4 weight passes at `T=16`) and `glimmer_gemv_q8_1` (`launch_glimmer_gemv_q8_1_t`, tiled in chunks of **`NC=3`**, so **6 full model weight loads + decodes at `T=16`**, 3 passes at `T=8`, 2 passes at `T=4`).
   - Within `q81_dot_*<NC, R>`, every warp reads `xq[(size_t)j * nb32 + blk]` from global memory with `if (j < nc)` inside the inner `l=0..3` loop instead of tiling wider `NC` (8 or 16) with clean weight-decode-once reuse.
2. **`T=1` `IQ2_S` / `IQ2_XS` instruction bottleneck (`sm_61` SASS of `k_glimmer_gemv_q8_1<IQ2_S, 1, 2, 8>`):**
   - Per 2-row superblock iteration (**16 `IDP.4A.S8.S8`** instructions): compiler emits **117 `XMAD*` instructions**, 47 `LOP32I.AND`, 33 `LOP3.LUT`, 68 `IADD*`, 10 `LDG.E.U16`, 8 `LDG.E.CI.64`.
   - **`apply_sign_nib4` (`glimmer_tc16.cuh:194`)**: `(((s4 & 15u) * 0x00204081u) & 0x01010101u) * 0xFFu` + `__vsub4(g ^ neg_mask, neg_mask)` emits **~12 instructions per call** (5 `XMAD`s + emulated `VSUB4`!) × 16 calls = ~180 instructions/iter!
   - Verified in `strata-quant-common.h`: **zero never appears** in any byte of `iq2xxs_grid` (`[8,25,43]`), `iq2xs_grid` (`[8,25,43]`), `iq2s_grid` (`[8,25,43]`), `iq3xxs_grid` (`[4..62]`), or `iq3s_grid` (`[1..15]`). Because every byte is in `1..62`, two's-complement byte negation `(g ^ nm) + (nm & 0x01010101u)` has **zero inter-byte carry** — replacing emulated `__vsub4` with a single `IADD`, and a tiny SMEM `uint2` sign table (`s_sign8[256]` = 2 KiB for IQ2_S, `s_sign_iq2xs[128]` = 1 KiB for IQ2_XS eliminating `POPC` too) replaces 10 `XMAD`s per 8 weights with 1 `LDS.64`.
   - **Loop pointer multiplication**: `(size_t)82u * (ok ? sb : 0)` inside the `sb0` loop emits ~10 `XMAD`s per iteration instead of pointer increment `p += 82 * 4 * k_step`.
   - **Codebook staging on `sm_61`**: GP102 has 96 KiB SMEM/SM vs 24 KiB L1/Tex cache; staging `c_iq2xs_grid` (4 KiB) and `c_iq2s_grid` (8 KiB) in SMEM fits at 4 CTAs/SM without occupancy loss (matching SMEM-staged `IQ2_XXS`/`IQ3_XXS`/`IQ3_S` at 153–165 GB/s).

## 2. Experiments (in progress)

### Exp 1 (2026-12-22): Baseline vs Section 4c FP16-dequant + cuBLAS on `sm_61` (card 0, `d0.ids`, ctx 32768)

| Width `W` | Baseline Q8_1 (`NC=3`) median ms | Extra ms/slot vs W=1 | Sec 4c FP16+cuBLAS median ms | Argmax parity vs baseline |
|---:|---:|---:|---:|---|
| 1 | 67.11 | — | 66.55 | exact (`19669`) |
| 2 | 105.55 | +38.44 | 105.06 | exact (2/2) |
| 4 | 181.53 | +38.14 | **1301.24** (7.2× slower!) | **MISMATCH** slot 3 (`328` -> `200023`) |
| 8 | 332.32 | +37.89 | **1310.58** (3.9× slower!) | **MISMATCH** slot 3 (`328` -> `200023`) |
| 16 | 647.29 | +38.68 | **1333.29** (2.1× slower!) | **MISMATCH** slot 3 (`328` -> `200023`) |

- Baseline `T=1` decode (`--suffix 0`, 64 tok): `pp_s=2.1154s`, `tok_s=14.39` (67.13 ms/r accounted; `IQ2_S` 88.4 GB/s, `IQ2_XS` 120.1 GB/s).
- **Conclusion:** Section 4c FP16 dequant + `cublasGemmEx(CUBLAS_COMPUTE_32F)` has ~1.30 s fixed overhead on `sm_61` (no FP16 tensor cores) and changes greedy tokens. Ruled out for `T = 4..16` on `sm_61`. Proceeding to direct weight-decode-once wide-`NC` Q8_1 DP4A (`NC = 4, 8, 16`) + `r4_dp4a` (`MAX_T = 8, 16`).

### Exp 2 (`neon-wide1`): Naive wide-`NC` (4/8/16) without SMEM activation staging (2026-12-22)
- `ptxas -v`: 0 bytes stack/spills across all `NC=4,8,16` kernels (`r4_dp4a` 48–58 regs; `IQ2_S` 115, `IQ2_XS` 113, `IQ2_XXS` 75 regs at `NC=16`).
- Card 0 results (`d0.ids`):
  - `W=4`: 181.53 -> **150.20 ms** (-17%)
  - `W=8`: 332.32 -> **286.05 ms** (-14%)
  - `W=16`: 647.29 -> **597.06 ms** (`max_nc=8`) / **709.14 ms** (`max_nc=16`, +9.6% slower!)
- **Root cause proven:** Even with 1 weight decode pass and 0 spills, every warp reads strided `X_q8_1` (`nb32 * 36 B = 22.5 KiB` stride) via `LDG.E.CI`, exceeding GP102's 24 KiB L1 cache and generating **476 GB** of L2 activation traffic at `W=16` (`476 GB / ~750 GB/s L2 ≈ 635 ms`, matching measured 597–709 ms).

### Exp 3 & 4 (`neon-smem1` & `neon-smem2`): `sm_61` SMEM-staged, register-tiled wide-`NC` DP4A (`glimmer_sm61_wide.cuh` + SMEM `k_r4_dp4a_gemv`) (2026-12-22)
- Architecture (`__CUDA_ARCH__ == 610` + runtime `sm_major == 6 && sm_minor == 1` only):
  - `WPB=8` warps (256 threads) cooperatively load bank-conflict-free `int2 s_qs[NC][4][32]` + `float s_da[NC][32]` (zero-padded for `j >= T` so zero branches in the inner dot loop), sharing 1 activation tile across `WPB * R = 16` rows/CTA (16× L2 activation reduction).
  - Decodes `w[R][8]` once per superblock, then loops `j = 0..NC-1` reading `4 x LDS.64` (`int2`, feeding 2 rows = 4 `dp4a`s per `LDS.64`) with scalar `i0, i1` accumulators (eliminating `isum[NC]` register arrays!) and **exact `T=1` FMA order**.
  - Covers 10 quant types (`IQ2_S`, `IQ2_XS`, `IQ2_XXS`, `IQ3_XXS`, `IQ3_S`, `IQ1_M`, `IQ1_S`, `Q2_0`, `Q2_K`, `Q3_K` = **99.3% of model weights**), plus SMEM activation staging in `k_r4_dp4a_gemv` for the 36 repacked matrices, plus routing `T=2..3` FFN on `sm_61` through the SMEM path.
- **Same-day before/after `W = 1, 2, 4, 8, 16` cost curve (card 0, `d0.ids`, ctx 32768):**

| Width `W` | Baseline (`NC=3`) | `neon-smem2` (`max_nc=8`) | Speedup | Extra ms / extra slot |
|---:|---:|---:|---:|---:|
| 1 | 67.11 ms | 67.21 ms | 1.00× | — |
| 2 | 105.55 ms | **74.96 ms** | **1.41×** | **+7.75 ms** (was +38.4 ms) |
| 4 | 181.53 ms | **87.91 ms** | **2.06×** | **+6.90 ms** (was +38.1 ms) |
| 8 | 332.32 ms | **107.06 ms** | **3.10×** | **+5.69 ms** (was +37.9 ms) |
| 16 | 647.29 ms | **215.18 ms** | **3.01×** | **+9.86 ms** (was +38.7 ms) |

- Note: `max_nc=8` (`2 x (NC=8, R=2)` = 215.2 ms) beats `max_nc=16` (`NC=16, R=1` = 243.2 ms, `NC=16, R=2` = 251.2 ms) because `R=2` halves SMEM reads per `dp4a` while `NC=8` stays at 69–70 regs (3 CTAs/SM) with 0 spills even on `Q2_K`.
- **End-to-end suffix decode (`copy.ids`, 256 tok, default suffix ON):**
  - Baseline (`p5-copy-probe0`): `16.47 tok/s` (`decode_s=15.49s`, `pp_s=2.70s`)
  - `neon-smem2` (`n4-copy-suf`): **`30.25 tok/s`** (`decode_s=8.43s`, `pp_s=2.73s`) — **1.84× faster end-to-end, 256/256 tokens BIT-FOR-BIT IDENTICAL to baseline `p4-copy-suf`!**
- **Prose with default suffix (`d0.ids`, 256 tok):**
  - Baseline (`p5-d0-probe0`): `~12.2 tok/s`
  - `neon-smem1` (`n3-smem16-d0`): **`14.11 tok/s`** (matches `T=1` `--suffix 0` baseline token-for-token!).

---

## Final Clean Patch & End-to-End Verification (`var/neon-final`, 2026-12-22)

### Deliverable
- **Patch file:** `~/engines/strata-glimmer-pr/neon-sm61.patch` (74 KiB; `5 files changed, 1167 insertions(+), 9 deletions(-)`, passes `git apply --check` cleanly against `src/`).
- **Modified/added files (all strictly guarded by `#if defined(__CUDA_ARCH__) && (__CUDA_ARCH__ == 610)` for device code and `w.sm_major == 6 && w.sm_minor == 1` for host dispatch — zero codegen or runtime change on other GPU architectures):**
  1. `engine/src/glimmer/glimmer_sm61_wide.cuh` *(new)* — SMEM-staged, register-tiled (`NC = 2, 4, 8`, `R = 2`, `WPB = 8`, 16 rows/CTA) `Q8_1` DP4A wide-verify kernel (`k_glimmer_gemv_q8_1_smem_sm61`) covering the 10 dominant quant formats (99.3% of model weights: `IQ2_S`, `IQ2_XS`, `IQ2_XXS`, `IQ3_XXS`, `IQ3_S`, `IQ1_M`, `IQ1_S`, `Q2_K`, `Q3_K`, `Q2_0`). Stages bank-conflict-free `int2` Q8_1 activations + `float` scales in SMEM (eliminating 24 KiB GP102 L1/Tex thrashing and 16x L2 amplification), preserves `T=1` FMA accumulation order, and has **0 register spills** across all kernels.
  2. `engine/src/glimmer/nc_kquant_kernels.cu` — On `sm_61` only:
     - Stages `IQ2_S` (8 KiB) and `IQ2_XS` (4 KiB) codebooks + precomputed `sign8` (2 KiB) / `sign_xs` (1 KiB, pre-evaluating `kq_ksigns_iq2xs` to eliminate `POPC`) into `IqSmemLayout` for `IQ2_S`, `IQ2_XS`, `IQ2_XXS`, `IQ3_XXS`, and `IQ3_S`.
     - Adds `sm61_apply_nm_nonzero(g, nm) = (g ^ nm) + (nm & 0x01010101u)` (exact for all IQ2/IQ3 grids since byte 0 never occurs; eliminates `XMAD` and emulated `__vsub4` from `apply_sign_nib4`).
     - Replaces in-loop `(size_t)82u * (ok ? sb : 0)` / `(size_t)74u * (ok ? sb : 0)` 64-bit multiplies in `q81_dot_iq2s` / `q81_dot_iq2xs` with pointer increments.
     - Adds `glimmer_gemv_q8_1_sm61_wide` launcher (`NC = 2, 4, 8` SMEM path + `ksplit`/`wide` fallback for small-N and remaining quant types).
  3. `engine/src/glimmer/nc_kernels.cuh` — Declares `glimmer_gemv_q8_1_sm61_wide`.
  4. `engine/src/glimmer/glimmer_iq_repack.cuh` — Adds `sm_61`-only SMEM activation staging to `k_r4_dp4a_gemv` (`MAX_T >= 4`) and optional `max_tile_t = 8` tiling for `sm_61` wide verify (default `4` keeps non-`sm_61` callers identical).
  5. `engine/src/glimmer/glimmer_engine.cu` — Routes `sm_61` `T=2..16` quantized GEMVs through `glimmer_gemv_q8_1_sm61_wide` (and `r4::launch_r4_dp4a(..., 8)` for `T>=4`), and limits `can_fused_swiglu_gemv` on `sm_61` to `T == 1` so `T=2..3` FFN uses the SMEM wide path. All temporary benchmark/ablation env hooks (`GLIMMER_BENCH_WIDTHS`, `GLIMMER_SM61_CUBLAS_T`, `GLIMMER_SM61_WIDE_NC`) removed.
- **Compiler/ptxas check (`var/neon-final.log`):** **0 register spills** across all modified and new kernels.

---

### Same-Day Before/After Results (Card 0 — GTX 1080 Ti `sm_61`, `Muse-Glimmer-1.5-30B-GSQ-RCO-IQ2_XS.gguf`, ctx 32768, `--temp 0`)

#### 1. Priority 1: Wide-Verify Cost Curve (`W = 1, 2, 4, 8, 16`, `d0.ids`, `GLIMMER_BENCH_WIDTHS` probe on `neon-exp1` baseline vs `neon-iq2` identical kernel set)
| Width `W` | Baseline (`n1-base-w`) | After (`n5-iq2-prof`, `NC<=8`) | Speedup | Marginal ms / extra slot (Before -> After) | Argmax IDs (all `W` slots) |
|---:|---:|---:|---:|---:|:---|
| `W=1` | 67.11 ms | **51.38 ms** | **1.31x** | — | 1/1 exact |
| `W=2` | 105.55 ms | **69.04 ms** | **1.53x** | +38.44 -> **+17.66 ms** | 2/2 exact |
| `W=4` | 181.53 ms | **83.02 ms** | **2.19x** | +38.14 -> **+10.55 ms** | 4/4 exact |
| `W=8` | 332.32 ms | **102.89 ms** | **3.23x** | +37.89 -> **+7.36 ms** | 8/8 exact |
| `W=16` | 647.29 ms | **207.65 ms** | **3.12x** | +38.68 -> **+10.42 ms** | 16/16 exact |

*Note on `NC=16` vs `NC=8`:* `NC=16` (`R=1`, `n7-iq2-nc16`) measured 243.98 ms at `W=16` (+36.3 ms slower than 2x `NC=8` `R=2` at 207.65 ms) because `R=1` doubles SMEM loads per weight and lowers occupancy. `max_nc=8` (`R=2`, 0 spills) is strictly superior and kept in `neon-sm61.patch`.
*Note on Section 4c FP16 dequant + cuBLAS:* Ruled out on `sm_61` (`W=4/8/16`: 1301/1311/1333 ms, 2–7x slower than baseline, plus slot-3 argmax drift).

#### 2. Priority 2: `T=1` Per-Qtype & Category `--profile-ops` (`d0.ids`, 64 tok, `--suffix 0 --profile-ops --profile`)
| Metric | Baseline (`n1-base-w`) | Clean Final (`nf-d0-t1`) | Speedup |
|:---|---:|---:|---:|
| `IQ2_S` (`qt=22`, 45 calls, 1340.5 MB/r) | 15.156 ms/r (88.4 GB/s) | **7.214 ms/r (185.8 GB/s)** | **2.10x** |
| `IQ2_XS` (`qt=17`, 37 calls, 841.3 MB/r) | 7.005 ms/r (120.1 GB/s) | **5.139 ms/r (163.7 GB/s)** | **1.36x** |
| `cat=ffn_gu` (104 calls, 4075.5 MB/r) | 33.554 ms/r (121.5 GB/s) | **22.998 ms/r (177.2 GB/s)** | **1.46x** |
| `cat=ffn_dn` (52 calls, 2206.5 MB/r) | 16.990 ms/r (129.9 GB/s) | **12.775 ms/r (172.7 GB/s)** | **1.33x** |
| `cat=qkvg` / `wo` | 7.884 / 3.521 ms/r | **7.441 / 3.233 ms/r** | 1.06x / 1.09x |
| `total_accounted` | 67.133 ms/r | **51.642 ms/r** | **1.30x** |
| **Overall `tok_s` (`--suffix 0 --profile-ops`)** | **14.39 tok/s** | **18.57 tok/s** | **1.29x** |
| **Prefill `pp_s` (172 prompt tok)** | 2.1154 s | 2.1244 s | 1.00x (unchanged) |

#### 3. End-to-End Clean Binary (`var/neon-final/strata-glimmer`) Decode, Prefill & Output Parity
| Run (exact command via `harness/run_exp.sh`) | Before (`pp_s` / `tok_s`) | After (`pp_s` / `tok_s`) | Decode Speedup | Output Parity / Coherence |
|:---|---:|---:|---:|:---|
| `d0.ids` 64 tok `--suffix 0 --profile-ops --profile` (`n1-base-w` vs `nf-d0-t1`) | 2.115 s / 14.39 tok/s | 2.124 s / **18.57 tok/s** | **1.29x** | **64/64 tokens BIT-FOR-BIT IDENTICAL** |
| `d0.ids` 256 tok default suffix ON (`p4-d0-suf` vs `nf-d0-suf`) | 2.113 s / 12.78 tok/s | 2.119 s / **18.01 tok/s** | **1.41x** | Matches `T=1` ground truth (`n1-base-w`) bit-for-bit on all 64 shared tokens; coherent 256-tok output (old `p4-d0-suf` had a tie-break drift at tok #59 vs `T=1`, fixed by matching `T=1` FMA order) |
| `copy.ids` 256 tok default suffix ON (`p4-copy-suf` vs `nf-copy-suf`) | 2.703 s / 16.36 tok/s | 2.714 s / **36.76 tok/s** | **2.25x** | **256/256 tokens BIT-FOR-BIT IDENTICAL** |
| `d0.ids` 128 tok `--draft @DRAFT --suffix 0 --profile` (default `k=15`, `nf-dflash-k15`) | ~3.7 tok/s (brief baseline) | 2.157 s / **12.52 tok/s** | **~3.38x** | Coherent; 64/64 prefix bit-for-bit identical to `GLIMMER_SM61_DP4A=0` FP32 drafter (`n6-dflash-dp4a0`) |
| `d0.ids` 128 tok `--draft @DRAFT --draft-k 4 --suffix 0 --profile` (`nf-dflash-k4`) | — | 2.155 s / **20.32 tok/s** | **~5.49x** (1.09x over `T=1`!) | **128/128 tokens BIT-FOR-BIT IDENTICAL** to `nf-dflash-k15` |

#### 4. Priority 3: DFlash-2 Low-Acceptance Investigation (`GLIMMER_SM61_DP4A=1` vs `0`)
- **Result:** **NOT a Pascal `sm_61` DP4A bug.**
- Direct 64-token apples-to-apples comparison on `d0.ids` (`--draft @DRAFT --suffix 0 --max-tokens 64 --temp 0 --ctx 32768 --profile`):
  - `GLIMMER_SM61_DP4A=1` (`n7-dflash-dp4a1-64`): `rounds=25`, `avg_draft=30.37 ms`, `avg_target=194.55 ms`, `pp_taps=6.74 ms`, `tok_s=11.06`.
  - `GLIMMER_SM61_DP4A=0` (`n6-dflash-dp4a0`): `rounds=25`, `avg_draft=51.41 ms`, `avg_target=194.16 ms`, `pp_taps=26.46 ms`, `tok_s=10.13`.
  - **Exact same 25 rounds (2.56 tok/round -> ~10.4% acceptance) and 64/64 bit-for-bit identical tokens.**
- Note: both `--draft` runs differ from `--suffix 0` (no draft) at token #59 solely because enabling `--draft` switches `kv_global` from `fp16` to `q8_0` (`ready: ... kv_global=q8_0`), identically in both `DP4A=1` and `DP4A=0`.
- **Practical takeaway for Pascal DFlash-2:** Because mean acceptance on the IQ2_XS target is ~1.6–2.0 tokens/round, `--draft-k 15` (`W=16`, 203.4 ms verify) pays for 11+ unused slots. With our wide-verify optimization, `--draft-k 4` (`W=5`, single `NC=8` SMEM tile, 94.8 ms verify, 49 rounds for 128 tok) reaches **20.32 tok/s** — net-positive over `T=1` (`18.57 tok/s`) with 128/128 bit-for-bit identical output to `k=15`.

### Bench Health Check (Post-Run)
- `http://10.0.0.20:8041/health`: `{"status":"ok"}` (`qwen4-play` restored)
- `http://10.0.0.20:8040/health`: `{"status":"ok"}` (production untouched)
- `src/` and `src-dbg/` untouched; no nvdriver repos modified; no upstream posts made.

---

## Split Patches (`neon-A.patch` + `neon-B.patch`), Unit Tests & Bit-Exactness Audit (2026-12-22)

### Split Patch Summary (both under upstream's 600-changed-line / 15-file PR cap)
- **`~/engines/strata-glimmer-pr/neon-A.patch`** (applies cleanly to `src/`):
  - **Scope:** `sm_61`-only `T=1` `IQ2_S`/`IQ2_XS` (and `IQ2_XXS`/`IQ3_XXS`/`IQ3_S`) SMEM codebook + `sign8`/`sign_xs` staging, zero-`XMAD`/zero-`VSUB4` `sm61_apply_nm_nonzero`, pointer-increment row stepping in `q81_dot_iq2s`/`q81_dot_iq2xs`, plus `test_sm61_iq2_t1_parity` regression test.
  - **Diffstat:** `2 files changed, 186 insertions(+), 7 deletions(-)` (**193 changed lines**):
    - `engine/src/glimmer/nc_kquant_kernels.cu` (+147 / -7)
    - `engine/src/glimmer/tests/glimmer_unit_tests.cu` (+39)
  - **Standalone build check:** `build-ut61-neon-A` (`-DSTRATA_BUILD_TESTS=ON -DCMAKE_CUDA_ARCHITECTURES=61`) compiled `glimmer_unit_tests` cleanly (rc=0).

- **`~/engines/strata-glimmer-pr/neon-B.patch`** (applies cleanly on top of `neon-A.patch`):
  - **Scope:** `sm_61`-only SMEM-staged wide verify (`k_glimmer_gemv_q8_1_smem_sm61` for all 10 quant types at `NC=2,4,8`, `R=2, WPB=8`, 0 spills; `k_r4_dp4a_gemv` SMEM activation staging + `max_tile_t=8`; `glimmer_engine.cu` routing), plus `test_sm61_wide_verify_parity` regression test. Unused `wide_sm61`/`ksplit_wide_sm61` fallback kernels and `q81_dot_iq2s/xs NC>=4` duplicates were dropped so `glimmer_gemv_q8_1_sm61_wide` cleanly handles all 10 SMEM-supported quant types (`N > 512, (K & 255) == 0`) and returns `false` otherwise (falling straight through to existing `glimmer_gemv_q8_1`).
  - **Diffstat:** `6 files changed, 590 insertions(+), 8 deletions(-)` (**598 changed lines**, < 600):
    - `engine/src/glimmer/glimmer_sm61_wide.cuh` (+391, new)
    - `engine/src/glimmer/glimmer_iq_repack.cuh` (+70 / -3)
    - `engine/src/glimmer/tests/glimmer_unit_tests.cu` (+76)
    - `engine/src/glimmer/nc_kquant_kernels.cu` (+35)
    - `engine/src/glimmer/glimmer_engine.cu` (+14 / -5)
    - `engine/src/glimmer/nc_kernels.cuh` (+4)
  - **Spills check (`build-ut61-neon.log`, `-Xptxas=-v`):** **0 register spills** across all modified and new kernels.
  - **Perf parity of compact A+B (`build-ut61-neon/strata-glimmer`, card 0):**
    - `nut-copy-suf` (`copy.ids`, 256 tok, default suffix ON): `pp_s=2.6951`, `decode_s=7.0275`, **`36.29 tok/s`** (256/256 tokens bit-for-bit identical to baseline `p4-copy-suf`).
    - `nut-d0-t1` (`d0.ids`, 64 tok, `--suffix 0 --profile-ops`): `pp_s=2.1185`, `decode_s=3.4333`, **`18.35 tok/s`**, `IQ2_S=185.0 GB/s`, `IQ2_XS=162.6 GB/s`, `ffn_gu=177.2 GB/s`, `ffn_dn=171.2 GB/s` (64/64 tokens bit-for-bit identical to baseline `n1-base-w`).

---

### Unit Test Verification (`build-ut61-neon/glimmer_unit_tests`, card 0 via `flock ~/engines/card0.flock`)
Built with `-DSTRATA_BUILD_TESTS=ON -DCMAKE_CUDA_ARCHITECTURES=61` and run in `exp/plan_neon_ut.txt`:
- **Both new tests are registered in `main()` immediately after `test_dp4a_t16_and_pp_parity(prop)` — BEFORE `test_kernel_cpu_reference_parity` (line 2158).**
- **`nut-dp4a0` (`GLIMMER_SM61_DP4A=0`):** **`rc=0` — `[glimmer_unit_tests] ALL TESTS PASSED`**
  - `[PASS] test_sm61_iq2_t1_parity (IQ2_S/IQ2_XS/IQ2_XXS/IQ3_XXS/IQ3_S T=1 vs CPU ref, N>1024 multi-SB)` — tests `K=1024, N=1040` and `K=2048, N=1031` (multi-superblock, `N > 1024` SMEM `R=2` path + non-multiple-of-16 tail) vs `cpu_dequant_mat_all` + `cpu_dequant_q8_1_mat` (`max_abs <= 1e-2, rel_rms <= 1e-4`).
  - `[PASS] test_sm61_wide_verify_parity (10 qtypes + R4 at T=2,4,5,8,16: bitwise @N=1031, <=1e-4 @N=640)` — tests all 10 `sm61_smem_wide_supported` quant types (`IQ2_S`, `IQ2_XS`, `IQ2_XXS`, `IQ3_XXS`, `IQ3_S`, `IQ1_S`, `IQ1_M`, `Q2_0`, `Q2_K`, `Q3_K`) at `T = 2, 4, 5, 8, 16`:
    - `K=1024, N=1031` (`N > 1024`, non-aligned tail): **bitwise equal (`std::memcmp == 0`)** column-by-column against `glimmer_gemv_q8_1(..., T=1)`.
    - `K=1024, N=640` (`512 < N <= 1024`, where `T=1` uses 4-warp `ksplit`): `|g - r| <= 1e-4 + 1e-5 * |r|` column-by-column against `glimmer_gemv_q8_1(..., T=1)`.
    - All 6 R4 DP4A modes (`IQ2_XXS`, `IQ2_XS`, `IQ3_XXS`, `IQ3_S`, `IQ2_S`, `IQ1_M`) at `K=1024, N=528`, `T = 2, 4, 5, 8, 16`: **bitwise equal (`std::memcmp == 0`)** column-by-column against `r4::launch_r4_dp4a(..., T=1)`.
- **`nut-default` (default `GLIMMER_SM61_DP4A=1`):**
  - Both `[PASS] test_sm61_iq2_t1_parity` and `[PASS] test_sm61_wide_verify_parity` **ran and PASSED BEFORE** the pre-existing `main` assertion at `glimmer_unit_tests.cu:2158` (`FAIL ... Expected ActBufFormat::MxFp8, NvFp4Lt, Fp8, Bf16, or Fp16 after Q4_K T=32`).

---

### Bit-Exact by Construction vs Only Observed

#### 1. Bit-Exact by Construction
- **Patch A (`T=1` `IQ2_S`, `IQ2_XS`, `IQ2_XXS`, `IQ3_XXS`, `IQ3_S` vs upstream `T=1` `glimmer_gemv_q8_1` and `ffn_swiglu`):**
  - Every byte `b` in `iq2xxs_grid`, `iq2xs_grid`, `iq2s_grid`, `iq3xxs_grid`, and `iq3s_grid` satisfies `1 <= b <= 62` (zero byte never occurs).
  - For any byte `b in [1..62]`, when the sign-mask byte is `0x00`, `(b ^ 0x00) + 0 = b` (carry 0); when `0xFF`, `(b ^ 0xFF) + 1 = 256 - b <= 255` (exact two's-complement `-b`, carry 0 into the next byte). Thus `sm61_apply_nm_nonzero(g, nm) = (g ^ nm) + (nm & 0x01010101u)` is algebraically bit-identical to `__vsub4(g ^ nm, nm)` on every grid entry and sign nibble.
  - `sm61_stage_grid_u2` and `sm61_init_sign8`/`sm61_init_sign_xs` stage identical values to SMEM; pointer increment `row_p[r] += step_b` computes the identical address `wr[r] + row_bytes * sb`; no FP32 op, FMA order, or warp-reduction order changes.
- **Patch B `k_glimmer_gemv_q8_1_smem_sm61` vs `glimmer_gemv_q8_1(..., T=1)` for `N > 1024` (and `K < 1024`) across all 10 covered quant types at `T = 2, 4, 5, 8, 16`:**
  - Both use single-warp K-reduction with identical lane-to-superblock/block assignment, identical `sb0` loop step order, identical per-block `fmaf(...)` expression trees (verified for all 10 types; note `d * 0.25f` is an exact IEEE-754 exponent shift), and identical `kq_warp_sum` butterfly reduction. Proven in `test_sm61_wide_verify_parity` at `N=1031` (`std::memcmp == 0`).
- **Patch B `k_r4_dp4a_gemv` (`max_tile_t = 8` SMEM path) vs `r4::launch_r4_dp4a(..., T=1)` across all 6 R4 modes at `T = 2, 4, 5, 8, 16`:**
  - Identical chunk loop order `c = 0..chunks-1`, identical lane assignment, identical `tc16_dp4a` and `fmaf` order, identical warp shuffle reduction. Proven in `test_sm61_wide_verify_parity` (`std::memcmp == 0`).

#### 2. Not Bit-Exact by Construction (Tolerance-Bounded / Only Observed)
- **Patch B `k_glimmer_gemv_q8_1_smem_sm61` vs `glimmer_gemv_q8_1(..., T=1)` for `512 < N <= 1024 && K >= 1024`:**
  - Not bit-exact by construction because `glimmer_gemv_q8_1(..., T=1)` dispatches `k_glimmer_gemv_q8_1_ksplit` / `ksplit_ldg` (`NW_K = 4` warps reducing K into `s_part[0..3]`), whereas `k_glimmer_gemv_q8_1_smem_sm61` uses 1-warp K-reduction (`sb0 += 4`). Differing FP32 summation trees cause ~1–3 ULP rounding differences; verified in `test_sm61_wide_verify_parity` at `N=640` within `|g - r| <= 1e-4 + 1e-5 * |r|`.
- **Patch A `T=1` GEMV vs CPU FP32 reference (`cpu_dequant_mat_all` + `cpu_dequant_q8_1_mat`):**
  - Not bit-exact by construction because CPU reference accumulates scalar FP64 `sum_k w[n,k]*x[k]` while GPU uses per-32-block integer `DP4A` + FP32 `fmaf` + warp shuffle. Verified within `max_abs <= 1e-2, rel_rms <= 1e-4`.
- **End-to-end greedy token parity across multi-step generation (`copy.ids`, `d0.ids`, `DFlash-2`):**
  - Only **observed** (not guaranteed bit-exact by construction across arbitrary prompts/layers):
    1. For `T=2..3` on `sm_61`, `can_fused_swiglu_gemv` is restricted to `T == 1`, so `T=2..3` FFN uses separate gate/up wide GEMVs + `k_silu_mul` + `glimmer_quantize_q8_1` instead of fused SwiGLU (separate `q8_1` quantization still matches `T=1` inputs, but fused vs unfused epilogue rounding can differ by 1 ULP on borderline logit ties).
    2. For `512 < N <= 1024` projections during `T >= 2` verify, 1-warp SMEM vs 4-warp `ksplit` `T=1` differs by FP32 reassociation.
    3. Multi-token attention (`T > 1`) and LayerNorm/RMSNorm kernels are shared with upstream and can themselves differ by 1 ULP from `T=1` on near-tied argmax logits (as seen in baseline `p4-d0-suf` vs `n1-base-w` at token #59, and in `n7-dflash-k8` `W=9` vs `k=4`/`k=15`).
  - **Observed parity on our card 0 runs:** 256/256 exact on `copy.ids`, 64/64 exact on `d0.ids` `T=1`, 64/64 exact prefix on `d0.ids` suffix vs `T=1` ground truth, 16/16 exact on `[BENCH_W] W=1..16`, 64/64 exact between `DFlash-2 DP4A=1` and `DP4A=0`, and 128/128 exact between `DFlash-2 k=4` and `k=15`.

---

## Patch C (`neon-C.patch` on top of A+B): Lossless Bit-Exact `T > 1` Speculative Verify Parity on `sm_61` (2026-12-22)

### Root Cause Analysis (Per-Layer/Per-Op Probe `var/neon-probeC`, `GLIMMER_DIFF_PROBE=11`, `W=16` vs `16 x T=1` at `pos=183`)
Comparing all 52 layers (`q`, `k`, `g`, `attn`, `wo`, `res` — >20M floats across 16 verify slots) + 16 argmax IDs between one `W=16` forward pass and 16 sequential `T=1` steps isolated **two exact root causes** (plus a `T=2..3` `qkvg` hygiene fix), both present on `main` as well as on A+B:

1. **R4-repacked shadow matrices (`36/265 IQ* mats`, prioritizing `ffn_gate`, `ffn_up`, `ffn_down`, `wq`, `wgate`):**
   - `repack_model_iq_headroom` already skipped `Gb10` and `Volta` (no INT8 Tensor Cores), but did not skip `Pascal` (`sm_61`).
   - On `sm_61`, `T=1` fused paths (`glimmer_gemv_qkvg_q8_1`, `glimmer_gemv_ffn_swiglu_to_q8_1`, and `direct_q8_dn`) read raw GGUF weights, whereas `T >= 2`/`4` calls `project()` -> `r4::launch_r4_dp4a` on those 36 matrices (different lane mapping & FP32 accumulation order).
   - Skipping R4 headroom repack on `GlimmerArchClass::Pascal` eliminates all R4 weight-path divergence, frees **1.23 GiB VRAM** (`9.58 GiB -> 8.34 GiB`), and is slightly **faster** because 2.1–2.5 bpw native `IQ*` via our SMEM kernel reads ~45% less DRAM than 4.5 bpw R4 tiles.
2. **Attention split-KV `kRowTile = 2` (`k_gqa_attention_*_split_s1<2>`):**
   - In `glimmer_kernels.cuh:1527-1533`, `max_end_p = pos0 + row0 + tile_r`, `min_p0 = max(0, pos0 + row0 + 1 - sw_win)`, and `chunk_sz = (n_pos_tile + num_splits - 1) / num_splits` depend on `tile_r`.
   - At `T=1`, `tile_r = 1`; at `T > 1` with `kRowTile = 2`, paired rows `(row0, row0+1)` share `min_p0`, `max_end_p`, and `chunk_sz`, shifting KV split boundaries whenever `(pos + 1) % splits == 0` (every 8 tokens on SWA, every 32 on global) and shifting `min_p0` for odd rows past `sw_win`.
   - Switching `run_solo_attention` on `sm_61` to `kRowTile = 1` (`dim3(cfg.n_kv, T, splits)` and `k_gqa_attention_*_split_s1<1, ...>` across all 6 `KvMode` formats) + matching `T=1` and `T>1` `splits` (`eff_t1_splits = kv_splits_t16`) makes every verify slot `t = 0..T-1` execute the bit-exact same KV split boundaries, online softmax, and `launch_gqa_split_reduce` as `T=1` at `pos0 + t`.
3. **`glimmer_gemv_qkvg_q8_1` at `T = 2..3`:**
   - Restricted to `T == 1` on `sm_61` (matching `can_fused_swiglu_gemv`), so `T = 2..3` Q/gate also use the bit-exact SMEM wide kernel.

#### Probe Isolation Summary (`W=16` vs `16 x T=1`, `d0.ids` at `pos=183`, all 52 layers)
| Probe Run | Toggles | Layer 0 First Diffs | All 52 Layers `total_float_diffs` | Argmax Diffs |
|:---|:---|:---|---:|---:|
| `pc4-base` | A+B default | `L00 g`: 31,760 (R4 `wgate`), `L00 attn`: 5,595 (`kRowTile=2`), `L00 res`: 65,175 (R4 `ffn`) | >1M | — |
| `pc4-nor4` | `GLIMMER_DISABLE_IQ_REPACK=1` | `L00 g`: **0**; `L00 attn`: 5,595 (`kRowTile=2`) | >1M | — |
| `pc4-rt1` | `GLIMMER_SM61_ATTN_RT1=1` | `L00 attn`: **0**; `L00 g`: 31,760 (R4 `wgate`) | >1M | — |
| **`pc4-all`** | **All 3 fixes ON** | **NONE (0 diffs at L00..L51!)** | **`0`** | **`0/16`** |

---

### Patch C Deliverable (`~/engines/strata-glimmer-pr/neon-C.patch`, on top of `neon-A.patch` + `neon-B.patch`)
- **Diffstat:** `2 files changed, 109 insertions(+), 29 deletions(-)` (**138 changed lines**, verified sequential `git apply --check` for `A -> B -> C` onto `src/`):
  - `engine/src/glimmer/glimmer_engine.cu` (+56 / -29): skip R4 headroom repack on `GlimmerArchClass::Pascal`; `sm_61` `kRowTile=1` + matching `splits` in `run_solo_attention`; `T == 1` guard on `glimmer_gemv_qkvg_q8_1` on `sm_61`.
  - `engine/src/glimmer/tests/glimmer_unit_tests.cu` (+53): `test_sm61_attention_rt1_parity` verifying `k_gqa_attention_fp16_split_s1<1, false>` + `launch_gqa_split_reduce` at `T = 2, 4, 5, 8, 16` across both global (`sw_win=0, splits=32`) and SWA (`sw_win=64, splits=8`) starting at split-boundary `pos0=94` is **bitwise equal (`std::memcmp == 0`)** to `T=1`.

### Clean Binary Verification (`build-ut61-neon-C`, card 0 under `flock ~/engines/card0.flock`, `exp/plan_neon_C.txt`)
- **Unit tests (`build-ut61-neon-C/glimmer_unit_tests`):**
  - `nc-ut-dp4a0` (`GLIMMER_SM61_DP4A=0`): **`rc=0` — `[glimmer_unit_tests] ALL TESTS PASSED`** (including `test_sm61_iq2_t1_parity`, `test_sm61_wide_verify_parity`, and `test_sm61_attention_rt1_parity`).
  - `nc-ut-default` (default): all 3 new `sm_61` tests ran and printed `[PASS]` **before** the pre-existing `main` line 2158 assertion.
- **4-Prompt 256-Token Lossless Suffix Parity (same binary `build-ut61-neon-C/strata-glimmer`, `--temp 0 --ctx 32768`):**

| Prompt | `--suffix 0` (`pp_s` / `tok_s`) | Default Suffix (`pp_s` / `tok_s`) | Token Parity (256 tok) | First Diff |
|:---|---:|---:|:---:|:---|
| `d0.ids` | 2.146 s / **19.21 tok/s** | 2.167 s / **18.30 tok/s** | **256/256 EXACT** | **None** |
| `d1.ids` | 2.159 s / **19.16 tok/s** | 2.166 s / **18.77 tok/s** | **256/256 EXACT** | **None** |
| `copy.ids` | 2.753 s / **19.05 tok/s** | 2.738 s / **36.94 tok/s** | **256/256 EXACT** | **None** |
| `c1.ids` | 2.764 s / **18.98 tok/s** | 2.743 s / **20.21 tok/s** | **256/256 EXACT** | **None** |

- **Bit-exactness update with A + B + C:** On `Muse-Glimmer-1.5-30B-GSQ-RCO-IQ2_XS.gguf` (where all 52 layers have `N > 1024` for the 10 SMEM-supported quant types and `N=512` `Q8_0` for `wkv`, and 0 layers trigger `triple_homo`), **every single op from embedding through all 52 layers to `lm_head` + `k_argmax_s2` is now bit-exact by construction between `W`-wide verify (`T = 2..16`) and `W` sequential `T = 1` steps** (verified 0 float diffs across >20M floats in `pc4-all` and 1024/1024 identical tokens across `d0`, `d1`, `copy`, `c1`). The only remaining caveat for arbitrary other GGUF models is `512 < N <= 1024 && K >= 1024` matrices (where `T=1` uses 4-warp `ksplit` vs 1-warp `smem_sm61`, bounded within `1e-4 + 1e-5*|r|`).

---

## Astra Follow-Up: `neon-A2.patch` + `neon-B2.patch` (Zero Off-`sm_61` Cubin Diffs) (2026-12-22)

### 1. `neon-A2.patch` (replaces `neon-A.patch`, against `src/`)
- **Diffstat:** `2 files changed, 219 insertions(+), 7 deletions(-)` (**226 changed lines**)
- **Astra findings addressed:**
  1. **UB pointer induction fixed (`q81_dot_iq2xs`, `q81_dot_iq2s`):** Replaced `row_p[r] += step_b` with a single unsigned integer byte offset `size_t off` (`const uint8_t* p = wr[r] + (ok ? off : 0u); ... off += step_b;`) so no out-of-range pointer is ever formed. **Bonus win:** dropped `IQ2_S` `T=1` from 68 -> **64 regs** (3 -> 4 CTAs/SM = 50% occupancy!), `ffn_swiglu_homo_q81<IQ2_XS>` from 66 -> **64 regs** (4 CTAs/SM), and `ffn_swiglu_homo_q81<IQ2_S>` from 76 -> **68 regs**, pushing `IQ2_S` GPU bandwidth from 185.8 -> **193.4 GB/s** (`6.930 ms/r`, **2.19x** over baseline 88.4 GB/s) and `total_accounted` down to **50.999 ms/r** (`nab2-d0-t1`).
  2. **Partial superblock group + odd-N test:** `test_sm61_iq2_t1_parity` now tests `{1024, 1040}`, **`{1280, 1031}`** (5 superblocks -> partial final 4-SB group with inactive lanes alongside odd row tail), and `{2048, 1031}`.
  3. **Exhaustive host-side sign-application check:** Verifies every byte of all 5 real grids (`iq2xxs_grid[256]`, `iq2xs_grid[512]`, `iq2s_grid[1024]`, `iq3xxs_grid[256]`, `iq3s_grid[512]`) is nonzero and that `(g ^ nm) + (nm & 0x01010101u)` equals bytewise `apply_sign_nib4` for all 16 sign nibbles (`0..15`). Runs on all architectures so any future codebook zero byte fails loudly.
  4. **Explicit `sm_61` execution guard:** On non-`sm_61` GPUs, `test_sm61_iq2_t1_parity` prints `[SKIP]` after the host grid check rather than claiming the `sm_61` GPU path passed.
- **Standalone build check:** `build-ut61-neon-A2` (`-DSTRATA_BUILD_TESTS=ON -DCMAKE_CUDA_ARCHITECTURES=61`) compiled `glimmer_unit_tests` (`rc=0`).

### 2. Finalized `neon-B2.patch` (all 4 `ASTRA-B.md` code points, `< 600` changed lines, 0 off-`sm_61` cubin diffs)
- **Diffstat (`neon-B2.patch`, on top of `neon-A2.patch`):** `6 files changed, 577 insertions(+), 4 deletions(-)` (**581 changed lines**, cleanly under the 600-line upstream cap):
  - `engine/src/glimmer/glimmer_engine.cu` (+17 / -3)
  - `engine/src/glimmer/glimmer_iq_repack.cuh` (+70 / -1)
  - `engine/src/glimmer/glimmer_sm61_wide.cuh` (+345 / -0)
  - `engine/src/glimmer/nc_kernels.cuh` (+5 / -0)
  - `engine/src/glimmer/nc_kquant_kernels.cu` (+56 / -0)
  - `engine/src/glimmer/tests/glimmer_unit_tests.cu` (+84 / -0)
- **All 4 `ASTRA-B.md` / Fable code points addressed:**
  1. **Runtime image guard (no silent empty-kernel success):** Added `sm61_wide_binary_loaded()` (`nc_kquant_kernels.cu`) and `sm61_r4_t8_loaded()` (`glimmer_iq_repack.cuh`), checking `cudaFuncGetAttributes(&attr, ...)` for `attr.binaryVersion == 61 && attr.sharedSizeBytes > 0` (cached per device). If the `sm_61` image is not loaded (e.g. `sm_60` SASS or `compute_60` PTX JIT on Pascal), both launchers reject and fall back cleanly to `glimmer_gemv_q8_1` / `MAX_T=4` R4 rather than returning success without writing `Y`.
  2. **Scoped SwiGLU `T = 2..3` bypass:** Added `glimmer_sm61_wide_supports(int qtype, int K, int N)` (declared in `nc_kernels.cuh`, checking qtype in the 10 supported types, `K > 0`, `N > 512`, `(K & 255) == 0`, AND `sm61_wide_binary_loaded()`). `glimmer_engine.cu` now narrows `can_fused_swiglu_gemv` to `T == 1` ONLY when BOTH `wffn_gate` and `wffn_up` pass `glimmer_sm61_wide_supports`; unsupported pairs (e.g. `Q4_K`) keep fused SwiGLU at `T = 2..3`.
  3. **Zero off-`sm_61` cubin diff in `glimmer_iq_repack.cuh`:** Placed the `sm_61` SMEM `MAX_T >= 4` fast path inside `#if defined(__CUDA_ARCH__) && (__CUDA_ARCH__ == 610)` at the top of `k_r4_dp4a_gemv` (returning early) and kept the original non-`sm_61` `if (row >= n_out) return;` and `row_ptr` body 100% verbatim untouched (`#else if constexpr (MAX_T > 4) return; #endif`).
  4. **Expanded parity tests (`test_sm61_wide_verify_parity`):**
     - All 10 supported qtypes at non-aligned `K = 1280` (5 SBs) and production `K = 6656` (26 SBs), odd `N = 1031` (bitwise) and `N = 640` (`K = 1280`, ksplit tolerance).
     - Both `max_nc = 4` (`T = 2, 3, 5, 9`) and `max_nc = 8` (`T = 2, 3, 4, 5, 8, 9, 15, 16`), plus negative `glimmer_sm61_wide_supports(12 /*Q4_K*/, ...)` assertion.
     - R4 wide test at `KR4 = 1280`, `NR4 = 523` (not divisible by 8 -> exercises inactive-warp `__syncthreads()`), `max_t = 4, 8`, `T = 2, 3, 5, 9, 15, 16`, asserting `mode_mask == 0x3Fu` across all 6 distinct R4 modes (`0..5`, qtypes `{16, 18, 19, 21, 22, 29}`).
- **Sequential patch stack verified (`git apply` onto fresh `src/`):**
  - `neon-A2.patch` (`2 files, +219/-7` = 226 changed lines) -> `neon-B2.patch` (`6 files, +577/-4` = 581 changed lines) -> `neon-C.patch` (rebased onto `A2 + B2`, `2 files, +109/-29` = 138 changed lines) all apply cleanly with zero conflicts.
- **Full 6-arch fat `cuda12` cubin compare (`python3 cubincmp.py cubins/base cubins/fat-neon-B2`, built via `tools/packaging/glimmer/build.py --backend cuda --variant cuda12` from clean `src/` + `A2` + `B2`):**
  - `glimmer_engine.sm_{70,75,80,86,89,90}.cubin`: base 833, identical 826, same code under new name 7, **`changed 0, gone 0`**, new 6 (`k_r4_dp4a_gemv<0..5, 8>` empty stubs)
  - `glimmer_vision_cuda.sm_{70..90}.cubin`: base 2, same code under new name 2, **`changed 0, gone 0`**, new 0
  - `nc_kquant_kernels.sm_{70..90}.cubin`: base 1336, identical 1322, same code under new name 14, **`changed 0, gone 0`**, new 30 (`smem_sm61` empty stubs)
  - **TOTAL across all 6 non-`sm_61` archs:** **`base kernels 13026, identical 12888, same code under a new name 138, changed 0, gone 0, only in new 216`**.
  - Packaging checks (`out-fat-neon-B2/0.1.90-linux-x86_64-cuda-cuda12/strata-glimmer`, sha256 `fa23694b3be49d26a09f50bb32863e9d79575ab7695a63284c6aa1d663b2d49b`):
    - `check_no_ggml.py`: `bytes CLEAN; nm CLEAN`
    - `check_no_mmq.py`: `bytes CLEAN; nm CLEAN; cuobjdump (15449 device functions) CLEAN`
- **Card 0 verification (`build-ut61-neon-B2`, 0 spills in `smem_sm61`/`r4_dp4a`, `exp/plan_neon_B2_final.txt`):**
  - `nb2f-ut-dp4a0` (`GLIMMER_SM61_DP4A=0`): **`rc=0` — `[glimmer_unit_tests] ALL TESTS PASSED`**
    - `[PASS] test_sm61_iq2_t1_parity (sm_61 GPU K=1024/1280/2048 odd-N + exhaustive 5-grid sign check)`
    - `[PASS] test_sm61_wide_verify_parity (10 qtypes K=1280/6656 nc=4/8 T=2..16 + all 6 R4 modes NR4=523)`
  - `nb2f-ut-default`: both new `sm_61` tests ran and printed `[PASS]` **before** the pre-existing `main` line 2158 assertion.
  - `nb2f-copy-suf`: **`35.53 tok/s`** (`pp_s=2.6994s`, `decode_s=7.1772s`) vs `main` `p4-copy-suf` `16.36 tok/s`, **256/256 identical token IDs**.
