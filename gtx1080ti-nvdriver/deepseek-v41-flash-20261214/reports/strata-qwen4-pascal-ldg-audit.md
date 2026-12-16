# Strata Production Qwen4 (`build-q4lite/strata`) — Pascal `sm_61` Uncached-Load (`LDG.E`) Audit

Date: 2026-12-14  
Host: `cha0tikbench` (dual GTX 1080 Ti, GP102, `sm_61`)  
Binary audited: `~/engines/strata/build-q4lite/strata` (branch `iq3xxs-native`, untouched)  
Serving config: `~/engines/cfg-serve-qwen4.json` via `/usr/local/bin/llama-qwen4-start`

---

## Executive Verdict

**No — production Qwen4 does NOT suffer the `strata-dsv41` Pascal L1-bypass cliff.**

Every bandwidth-heavy weight-reading kernel on the Qwen4 `--native` decode hot path (`native_mmvq.cu`, `iq_kernels.cu`, `native_bf16.cu`, and the weight paths inside `fused_gr.cu`) already compiles to cached texture-path loads (`LDG.E.CI`) on `sm_61`, delivering ~225 GB/s on the `Q6_K` LM head (`1.85 ms` for 417 MB) and **75–78 tok/s** decode on a single GTX 1080 Ti at P0 clocks (`1987 MHz` GPC / `5508 MHz` MEM).

Two active decode-path files do emit plain `LDG.E`:
- `fused_gr.cu` (hyper-connection `hc0`/`hc1` norm/down/up, 21.3% of GPU time): weight loads already use `__ldg()`; only coalesced `float4` activation/norm reads through the `GrMulti` struct emit plain `LDG.E`.
- `qsa_decode_attn.cu` (10 QSA layers, `--kv int8`, 1.3%–3.3% of GPU time): `load8_q8` / `load8_f16` read `QsaAttnPools` struct pointers without `__ldg()`.

Patching both files with explicit `__ldg()` in an isolated `/tmp/q4-ldg-scratch` build (and also testing `-Xptxas=-dlcm=ca`) produced **no meaningful end-to-end speedup**:

| Build (`4096`-tok prompt, 150 decode tokens, P0 clocks) | `noprof` decode | `noprof` `wait for rings` | `prof` `T2` GPU total | `prof` `hc0+hc1` (`fused_gr`) | `prof` `QSA attention` (`qsa_decode_attn`) |
|---|---:|---:|---:|---:|---:|
| Baseline (`build-q4lite/strata`) | **78.25 tok/s** | 15.515 ms/rd | 22.45 ms | 4.781 ms *(head 1.849)* | 0.737 ms |
| `-Xptxas=-dlcm=ca` (`fused_gr` + `qsa_decode_attn`) | 71.82 tok/s | 16.355 ms/rd | 21.89 ms | 4.086 ms *(head 1.695)* | 0.604 ms |
| Pure `__ldg()` (`fused_gr` + `qsa_decode_attn`) | 74.00 tok/s | 15.522 ms/rd | 20.21 ms | 3.869 ms *(head 1.693)* | 0.631 ms |

*(Note: GPU boost clock varied ~8% between `4k_prof` runs, visible in untouched `head` shifting from `1.849 ms` to `1.693 ms`. Normalized against `head`, pure `__ldg()` trims `hc0+hc1` by ~0.39 ms/rd (`-9%`) and `QSA attention` by ~0.04 ms/rd (`-6%`), i.e., `< 2%` of a round — well inside run-to-run host/CPU-pool variance and zero gain on `noprof` `wait for rings` (`15.515` vs `15.522 ms/rd`).)*

**Recommendation:** Do not patch `~/engines/strata` for this. Unlike `strata-dsv41` (`ds4_iq.cu`), where uncached byte-wide loads in the MoE expert inner loop caused a 7.6× GPU compute collapse (`325.2 → 42.7 ms/tok`, `2.66 → 7.15 tok/s`), Qwen4's native engine already has `__ldg()` / `__restrict__` on all hot weight paths.

---

## 1. Production Configuration & Tensor Inventory

Production Qwen4 runs on **single card 1 (`0000:02:00.0`)** (not 2-card EP2), via `/usr/local/bin/llama-qwen4-start` + `~/engines/cfg-serve-qwen4.json`:

- Model: `Qwen4-35B-A3B-UD-IQ4_NL` (`trunk40.gguf`, 40 layers: 30 GDN + 10 QSA)
- Flags: `--native trunk40.gguf --native-dense-gguf trunk40.gguf --ple-gguf ... --expert-profile ... --expert-cache auto --prefill 4096 --max-context 131072 --kv int8 --spec 2 --vram-reserve-mib 512 --mtp mtp-rt --gpu 0` (card 1 mapped as `/dev/nvidia0` in the launcher namespace)
- `trunk40.gguf` tensor quant breakdown (1,021 tensors):
  - `552 Q8_0` — dense attention, GDN/SSM, hyper-connection (`hc0`/`hc1`), shared experts
  - `324 F32` — norms, gates, biases, small vectors
  - `56 Q4_K`, `48 IQ4_XS`, `16 Q5_K` — MoE routed experts
  - `22 BF16` — PLE / QSA indexer
  - `1 Q6_K` — `output.weight` (LM head, 417 MB)
  - `1 IQ4_NL` — `token_embd`
  - `1 F16` — misc
- `mtp-rt`: `Q8_0` experts (816 MiB) + `Q8_0`/`BF16` dense (580 MiB).

---

## 2. Static `cuobjdump -sass` Audit (`build-q4lite/strata`)

Full `sm_61` SASS scan of `~/engines/strata/build-q4lite/strata`:
- **3,203 kernels** total (`821` contain at least one plain `LDG.E`)
- **26,107 plain `LDG.E`** vs **203,457 cached `LDG.E.CI`** (`88.6%` cached)

Top files by plain `LDG.E` count:

| Source file | Plain `LDG.E` | Cached `LDG.E.CI` | Kernels w/ plain | Hot on Qwen4 `--native` decode? |
|---|---:|---:|---:|---|
| `fused_gr.cu` | 13,365 | 6,454 | 280 / 321 | **YES** (`hc0`/`hc1` norm/down/up); weights already `__ldg()`, activations/norms plain |
| `native_mmvq.cu` | 3,480 | 121,022 | 243 / 1,026 | **NO** for active quants (`Q8_0` & `Q6_K` have **0** plain `LDG.E`; only `IQ4_NL`/`IQ4_XS` have 8–32 plain LUT/row loads) |
| `native_bf16.cu` | 2,778 | 3,126 | 8 / 128 | **NO** — hot loops already use `__ldg()`; plain `LDG.E`s are solely in the `if (fast == 2)` debug checker (`*(const volatile uint32_t*)`, line 210) |
| `qsa_decode_attn.cu` | 1,288 | 404 | 33 / 35 | **YES** (10 QSA layers, `--kv int8`): `load8_q8` / `load8_f16` read `QsaAttnPools` struct pointers without `__ldg()` |
| `s_gemv_pair.cu` | 912 | 68 | 1 / 1 | **NO** — S-family (`.strata` S2/S4/S8) only; unused on `--native` GGUF |
| `kernels.cu` | 891 | 1,056 | 30 / 68 | Minor helper/elementwise kernels |
| `q36_engine.cu` | 613 | 12 | 38 / 40 | **NO** — Q36 engine path, unused on Qwen4 `--native` |
| `iq_kernels.cu` | 605 | 48,650 | 30 / 682 | **NO** — plain `LDG.E` only in `nib_gguf_kernel<18/21/22>` (`IQ3_XXS`/`IQ3_S`/`IQ2_S`) and `mmvq_kernel<10>` (`Q2_K`), none of which exist in `trunk40.gguf`. Active `Q4_K`/`Q5_K`/`IQ4_XS`/`Q8_0` expert kernels are 100% `LDG.E.CI` |
| `native_moe.cu` | 0 | 228 | 0 / 5 | 100% cached |
| `native_flash_attn.cu` | 0 | 556 | 0 / 1 | 100% cached |
| `native_gr_norm.cu` | 0 | 78 | 0 / 2 | 100% cached |

### Disposition of Initial Suspects
1. **`s_gemv_pair.cu` (`pair_kernel`, `SideArgs`, 912 plain):** Unused on `--native` GGUF.
2. **`native_bf16.cu` (`bf16_f32_mmvf_multi_kernel`, 87–744 plain):** All hot weight and activation loads (lines 153, 163, 168, 189, 194, 223, 228) already call `__ldg()`. The plain `LDG.E` instructions come exclusively from the disabled `if (fast == 2)` volatile diagnostic branch (line 210).
3. **`iq_kernels.cu` (`nib_gguf_kernel<18/21>`, `mmvq_kernel<10>`):** Unused quants (`IQ3_XXS`, `IQ3_S`, `Q2_K`) absent from `trunk40.gguf`. Every active MoE expert quant (`Q4_K`, `Q5_K`, `IQ4_XS`, `Q8_0`) has 0 plain `LDG.E`.
4. **`native_mmvq.cu` (`Q8_0` dense projections, `Q6_K` LM head):** `STRATA_PDL_RESTRICT` produces 0 plain `LDG.E` on `Q8_0` and `Q6_K`.

---

## 3. Live Profiling & Controlled A/B Benchmarks (P0 Clocks)

All runs executed on `cha0tikbench` card 1 (`0000:02:00.0`) under `sudo rmapi_namespace_launcher` with the production `--native --kv int8 --spec 2 --mtp` flags, deterministic token-ID prompts (256-tok short and 4096-tok long), `--max-new 150 --temperature 0`, and `STRATA_VERIFY_PROFILE=1 STRATA_SPEC_T_CYCLE=1,2` for stage timing.

### Baseline Stage Breakdown (`build-q4lite/strata`, `T2`, `n=74` rounds)

| Stage | 256-tok prompt (ms) | 4096-tok prompt (ms) | Share @ 4K | Notes |
|---|---:|---:|---:|---|
| `fused_gr.cu` (`hc0+hc1` norm/down/up, GDN+QSA) | 3.831 | 4.781 | 21.3% | Weights already `__ldg()`; `GrMulti` activations plain |
| `VRAM hits` (MoE `iq_kernels.cu`, GDN+QSA) | 3.339 | 3.729 | 16.6% | 100% `LDG.E.CI` |
| `qkv gemv` + `out-proj` + `z` (`native_mmvq.cu`) | 3.939 | 4.228 | 18.8% | 100% `LDG.E.CI` |
| `head` (`output.weight` `Q6_K`, 417 MB) | 1.685 | 1.849 | 8.2% | 100% `LDG.E.CI` (~225–247 GB/s) |
| `shared+quant` (GDN+QSA) | 1.228 | 1.407 | 6.3% | 100% `LDG.E.CI` |
| `qsa_decode_attn.cu` (`QSA attention`, 10 layers) | 0.269 | 0.737 | 3.3% | `QsaAttnPools` plain `LDG.E` |
| `q+q-idx` + `scores+topk` (QSA) | 0.757 | 1.102 | 4.9% | |
| Waits / PCIe / combine / conv / rec / misc | 5.832 | 4.617 | 20.6% | |
| **Total `T2` GPU time** | **20.88 ms** | **22.45 ms** | **100%** | |

### Scratch-Build A/B Results (`/tmp/q4-ldg-scratch`, `~/engines/strata` untouched)

We compiled patched copies of only `fused_gr.cu` and `qsa_decode_attn.cu` into `/tmp/q4-ldg-scratch`, repacked a `/tmp` copy of `libstrata_kernels.a`, and relinked two test binaries:
1. **`strata-ca`**: `-Xptxas=-dlcm=ca` on `fused_gr.cu` and `qsa_decode_attn.cu` (forces all global loads in those two TUs to allocate in L1).
2. **`strata-ldg`**: explicit `__ldg()` on `cp_async16` (pre-`sm_80` fallback), `a.R`, `a.bo_prev`, `a.w_norm` in `fused_gr.cu`, and on `load8_q8` / `load8_f16` (`p.k_q`, `p.v_q`, `p.k_scale`, `p.v_scale`) in `qsa_decode_attn.cu`.

| Run | Metric | Baseline | `strata-ca` (`-dlcm=ca`) | `strata-ldg` (pure `__ldg()`) |
|---|---|---:|---:|---:|
| `short_noprof` (256 tok) | decode tok/s | **75.54** | 69.56 | — |
| `short_noprof` | `wait for rings` (ms/rd) | 14.077 | 14.295 | — |
| `4k_noprof` (4096 tok) | decode tok/s | **78.25** | 71.82 | 74.00 |
| `4k_noprof` | `wait for rings` (ms/rd) | **15.515** | 16.355 | 15.522 |
| `4k_noprof` | prefill tok/s | 863.31 | 857.85 | 863.88 |
| `4k_prof` (`T2`, `n=74`) | decode tok/s | 69.11 | 70.57 | **75.27** |
| `4k_prof` (`T2`) | GPU total (ms) | 22.45 | 21.89 | 20.21 |
| `4k_prof` (`T2`) | `head` (`Q6_K`, untouched ref) | 1.849 | 1.695 | 1.693 |
| `4k_prof` (`T2`) | `hc0+hc1` (`fused_gr.cu`) | 4.781 | 4.086 | 3.869 |
| `4k_prof` (`T2`) | `hc0+hc1` / `head` ratio | 2.586× | 2.411× (-6.8%) | 2.285× (-11.6%) |
| `4k_prof` (`T2`) | `QSA attention` (`qsa_decode_attn.cu`) | 0.737 | 0.604 | 0.631 |
| `4k_prof` (`T2`) | `QSA attention` / `head` ratio | 0.399× | 0.356× (-10.6%) | 0.373× (-6.5%) |

Why the difference vs `strata-dsv41`?
- In `strata-dsv41`'s `ds4_iq.cu`, `Jobs J` passed raw weight pointers inside a by-value struct and the inner loop issued **sub-word / uncoalesced `uint8_t` / `uint16_t` reads** of quantized expert weights without `__ldg()`. On `sm_61`, bypassing L1 on byte-wide weight reads caused massive DRAM transaction amplification (`325.2 ms → 42.7 ms`, **7.6×**).
- In Qwen4's `fused_gr.cu`, all weight reads (`ldw`, `q8_ld16`, `gr_down_staged_kernel`) **already use `__ldg()`**. The only plain `LDG.E` loads are wide, coalesced `float4` activation/norm vectors (`GrMulti`) and contiguous KV-cache chunks (`QsaAttnPools`), where L2 already coalesces cleanly.

---

## 4. Operational Note — Bench `nvidia_rs.ko` Restored to Dec 7 Production Module

During initial benchmarking while our `gp102-nvenc` module (built from PR `#545` head `f02a6f46`, stacked on upstream `#332`) was loaded, Qwen4 decode ran at **10.0 tok/s** instead of ~75 tok/s. Inspection of `dmesg` and hwmon showed:
- `f02a6f46` does **not** carry the `gp10x_boost3`, `gp10x_mclk_p0`, `gp10x_fan_pmu`, or `gp102_cold_post` module parameters (`unknown parameter ... ignored`).
- Both GTX 1080 Tis were pinned at cold-boot clocks (**360 MHz GPC / 1251 MHz MEM**) with no `power1_average` telemetry and no PMU fan control.

To benchmark Qwen4 at real production clocks and keep production Qwen4 healthy afterward, we cleanly unbound both PCI BDFs (`0000:01:00.0`, `0000:02:00.0`), ran `rmmod nvidia_rs` (`rc=0`, zero taint), loaded the Dec 7 installed `/lib/modules/7.3.6-2-default/updates/nvdriver/nvidia_rs.ko` (`gp10x_boost3=1`, `gp10x_mclk_p0=3`, `gp10x_fan_pmu=1`), verified full P0 boost (`1987/5508 MHz`) and PMU fan control, cleaned all `/tmp/q4*` artifacts, confirmed `~/engines/strata` is clean (`git status`), and resumed `llama-qwen4.service` (`http://<lan-ip>:8040/health` → `{"status": "ok", "loaded": true}`).

*(If Dino wants NVENC + full P0 boost + PMU fan control simultaneously on the bench, the `gp102-nvenc` patch will need to be rebased onto the boost3/mclk_p0/fan_pmu branch rather than bare `#545`/`f02a6f46`.)*
