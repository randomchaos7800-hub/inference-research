# Dual-GPU Pascal (`sm_61`) Qwen4-35B-A3B Optimization & Reproduction Guide

**Summary:** How a dual-GPU **GTX 1070 (2× 8 GB Pascal `sm_61`)** + **32 GiB DDR3** Linux system went from a **22.00 tok/s** legacy baseline (`262K` context) to **55–77+ tok/s** (`4-bit` & `3-bit`) up to **`262K–1M` context** with **zero decode swap**, full `temperature > 0` + `presence_penalty` sampling stability, and **5/5 recall at 396.7K and 696.4K tokens**.

---

## 1. Hardware & System Architecture (Reference Test Rig)

- **GPUs:** `2× NVIDIA GeForce GTX 1070 8 GB` (`sm_61`, `8,192 MiB` each; dual-slot asymmetric PCIe):
  - `GPU0` (`01:00.0`): **PCIe Gen3 ×16** (`10.35 GB/s` H2D, `10.17 GB/s` D2H)
  - `GPU1` (`02:00.0`): **PCIe Gen2 ×4** (`1.53 GB/s` H2D, `1.71 GB/s` D2H)
  - **Interconnect:** `PHB` (non-P2P — direct peer-to-peer DMA unsupported; host memory/mailbox used for cross-GPU coordination)
- **CPU & System Memory:** 4th-gen Intel desktop CPU (`4.4–5.0 GHz`, `performance` governor), `32,019 MiB` (`31.27 GiB`) DDR3 RAM, swap partition retained solely as a safety guard (`0 MiB` decode swap gate enforced).
- **Storage:**
  - Dedicated NVMe SSD (`/opt/models`, ext4, `noatime`) for packed models, trunks, and read-only `--ple-io direct` streaming of the `11G` PLE/n-gram table.
  - SATA SSD for OS + cold GGUF archives.
- **OS, Driver & Toolchain:**
  - Linux (`x86_64`), **NVIDIA driver `580.196.11`** (`nvidia-persistenced` active)
  - **CUDA Toolkit `12.8.93`**, **`gcc-13` / `g++-13` (`13.5.0`)**, **`cmake` + `Ninja`**, **Python `3.14`** (Strata terminal `.venv`)

### Kernel & GPU Pre-Start Tuning
1. **`/etc/sysctl.d/99-aibox-tuning.conf`:**
   ```ini
   vm.swappiness=1
   vm.vfs_cache_pressure=200
   ```
   Apply with `sudo sysctl --system`.
2. **CPU governor:** Lock to `performance` (`cpupower frequency-set -g performance`).
3. **Persistence Mode & Manual `90%` Fan Lock (via NVML, works headless without Xorg):**
   ```python
   # Run as root before starting inference service (after `nvidia-smi -pm 1`)
   import ctypes
   lib = ctypes.CDLL("libnvidia-ml.so.1")
   lib.nvmlInit_v2()
   cnt = ctypes.c_uint()
   lib.nvmlDeviceGetCount_v2(ctypes.byref(cnt))
   for i in range(cnt.value):
       h = ctypes.c_void_p()
       lib.nvmlDeviceGetHandleByIndex_v2(i, ctypes.byref(h))
       nf = ctypes.c_uint(0)
       lib.nvmlDeviceGetNumFans(h, ctypes.byref(nf))
       for f in range(max(1, nf.value)):
           lib.nvmlDeviceSetFanSpeed_v2(h, f, 90)
   lib.nvmlShutdown()
   ```
   *(Note: Some zero-RPM VBIOS cards report `0%` fan RPM on the secondary low-wattage GPU when it stays near `~35°C` under asymmetric load, while keeping the primary `~165 W` GPU locked at `90%` and `<= 69°C`.)*

---

## 2. Headline Benchmark Results (All Verified Zero/Near-Zero Swap)

### 2.1 Engine Evolution at `262K` Context (vs Legacy Baseline)
| Stack / Engine | Model / Quant | Context | KV | Cold (`tg`) | Warm (`tg`) | Prefill (`pp`) | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Legacy Ollama (MTP2) | `UD-IQ4_XS` | `262K` | `q8_0` | `22.00` | `22.81` | `189.8` | Baseline (`26.55` @ `128K`) |
| Mainline `llama.cpp` / Pascal forks (`sm61-v3`, `ik_llama`, `buun`, `Betelgeuse`) | `GSQ-IQ3_XXS` / `UD-IQ4_XS` | `32K–262K` | `q4_0`/`q8_0` | `15–36.3` | `15–38.8` | `110–570` | Hits PCIe Gen2x4 & DDR3 ceiling |
| **Patched `Strata-EP2`** *(3-bit, Flat)* | `GSQ-RCO-IQ3_XXS` | `262K` | `q4_0` | **`71.4`** | **`72.8`** *(600s avg `77.76`)* | **`506.8`** | `>3.2×` speedup, `0` swap |
| **Patched `Strata-EP2`** *(3-bit, Flat)* | `GSQ-RCO-IQ3_XXS` | `1M` | `q4_0` | **`55.8`** | **`59.3`** | `503.0` | `22.4 GiB` RAM, `0` swap |
| **Patched `Strata-EP2` + Calibrated `STRP`** | **`UD-IQ4_XS`** *(4-bit)* | **`262K`** | **`int8`** | **`55.3–56.0`** | **`71.0–73.4`** | `~506` | **`+10.2%` cold vs flat (`50.2`), `0` swap** |
| **Patched `Strata-EP2`** *(4-bit, `q4_0`)* | **`UD-IQ4_XS`** *(4-bit)* | `262K` | `q4_0` | `46.1`–`58.2` | **`62.3–77.4`** | **`510.2`** | Lowest `262K` RAM (`20.4–22.3 GiB`) |
| **Patched `Strata-EP2` + Calibrated `STRP`** | **`UD-Q4_K_XL`** *(4-bit XL)* | **`262K`** | **`int8`** | **`50.4`** | **`58.9–66.6`** | `~490` | **`+32.6%` cold vs flat (`38.0`), `3/3` coding pass** |

### 2.2 Long-Context Deep-Fill & Multi-Fact Recall (`t10_p15` Sampling, Calibrated `STRP`)
*(All tests verified with a `10s` hardware watchdog polling RSS, free RAM, swap, and GPU thermals.)*

| Preset Tier | Quant | Context | KV | Cold `300` (`hit%` vs Flat) | Warm `off` / `high` / `52.4K` | Deep Fill (`tokens` → `tok/s`, Recall) | Min Free RAM | Swap Growth | Max Temp |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `32k-fp16` | `UD-IQ4_XS` | `32K` | `fp16` | `~48.5+` | — | — | `> 9 GiB` | `0 MiB` | `< 60°C` |
| `128k-fp16` | `UD-IQ4_XS` | `128K` | `fp16` | `48.5` | — | `32K` OK | `~9.0 GiB` | `0 MiB` | `< 60°C` |
| **`262k` *(Default)*** | `UD-IQ4_XS` | `262K` | `int8` | **`55.3`** (`88.2%` vs `50.2`) | **`71.0–73.4`** (`58.3` @ `35.9K`) | `192.0K` (Flat P3): **`62.2–62.4`**, **`5/5`** | `~9.0 GiB` | `0 MiB` | `61°C` |
| `262k-xl` | `UD-Q4_K_XL` | `262K` | `int8` | **`50.4`** (`81.5%` vs `38.0`) | **`54.4–66.6`** (`51.4` @ `35.9K`) | `125.7K` (Flat P3): **`57.8`**, **`5/5`** | `~5.3 GiB` | `0 MiB` | `61°C` |
| `512k` (`int8`) | `UD-IQ4_XS` | `512K` | `int8` | **`53.7`** (`+16.7%` ctrl) | **`63.6`** / **`61.6`** / **`54.9`** | `396.7K`: **`50.6`**, **`5/5`** | `5,577 MiB` | `+1 MiB` | `67°C` |
| `512k-k8v4` | `UD-IQ4_XS` | `512K` | `k8v4` | **`56.5`** (`+29.3%` P2) | **`60.7`** / **`59.0`** / **`55.2`** | — | `7,146 MiB` | `0 MiB` | `65°C` |
| **`512k-q4`** | `UD-IQ4_XS` | `512K` | `q4_0` | **`53.4`** (`+14.1%` P2) | **`66.4`** / **`59.4`** / **`57.3`** | `396.7K`: **`50.9`**, **`5/5`** | **`8,266 MiB`** | **`0 MiB`** | `68°C` |
| `xl-512k` (`int8`) | `UD-Q4_K_XL` | `512K` | `int8` | **`46.5`** (`+23.3%` P2) | **`50.6`** / **`51.4`** / **`53.2`** | `396.7K`: **`43.2`**, **`5/5`** | `1,784 MiB` | `0 MiB` | `68°C` |
| `xl-512k-k8v4` | `UD-Q4_K_XL` | `512K` | `k8v4` | **`46.6`** (`+27.7%` P2) | **`52.1`** / **`51.4`** / **`49.1`** | — | `3,335 MiB` | `0 MiB` | `66°C` |
| `xl-512k-q4` | `UD-Q4_K_XL` | `512K` | `q4_0` | **`46.1`** (`+31.7%` P2) | **`49.3`** / **`50.9`** / **`48.0`** | `396.7K`: **`45.1`**, **`5/5`** | `4,500 MiB` | `0 MiB` | `68°C` |
| **`1m` (`q4_0`)** | `UD-IQ4_XS` | `1M` | `q4_0` | **`51.8`** (`+24.5%` ctrl) | **`58.8`** / **`55.0`** / **`54.6`** | `696.4K`: **`42.4`**, **`5/5`** | **`4,908 MiB`** | **`0 MiB`** | `69°C` |
| `1m-k8v4` | `UD-IQ4_XS` | `1M` | `k8v4` | **`49.9`** (`+22.0%` P2) | **`57.0`** / **`57.7`** / **`51.1`** | `696.4K`: **`42.9`**, **`5/5`** | `1,059 MiB` | `+14 MiB` | `69°C` |
| `xl-1m-q4` | `UD-Q4_K_XL` | `1M` | `q4_0` | **`43.7`** (`+22.8%` P2) | **`46.6`** / **`46.7`** / **`44.7`** | `696.4K`: **`36.9`**, **`5/5`** | `1,089 MiB` | `0 MiB` *(needs clean RAM)* | `69°C` |

### 2.3 Strata-Native Logit Quality (`STRATA_LOGPOS`, 5×999 Positions, vs `UD-Q4_K_XL FP16`)
| Quant + KV | `top1` Match | Mean KL (`p99`) | Mean PPL (`code`) | `EP2 32K` `top1` / KL |
| --- | --- | --- | --- | --- |
| `UD-Q4_K_XL` + `fp16` | `100.00%` | `0.00000` | `6.3042` (`1.9599`) | `True` / `0.00000` |
| **`UD-Q4_K_XL` + `int8`** | **`92.45%`** | **`0.05725`** (`1.0385`) | `6.3084` (`1.9662`) | `True` / **`0.00020`** |
| `UD-Q4_K_XL` + `k8v4` | `92.05%` | `0.06008` (`1.0927`) | `6.2918` (`1.9695`) | `True` / `0.00096` |
| `UD-Q4_K_XL` + `q4_0` | `92.13%` | `0.06333` (`1.1953`) | `6.2364` (`1.9698`) | `True` / `0.00141` |
| `UD-IQ4_XS` + `fp16` | `90.05%` | `0.09843` (`1.5209`) | `6.4197` (`1.9545`) | `True` / `0.00334` |
| `UD-IQ4_XS` + `int8` | `89.97%` | `0.10107` (`1.8383`) | `6.3434` (`1.9547`) | `True` / `0.00254` |
| `UD-IQ4_XS` + `k8v4` | `89.89%` | `0.09565` (`1.5140`) | `6.3900` (`1.9653`) | `True` / `0.00096` |
| `UD-IQ4_XS` + `q4_0` | `89.87%` | `0.10286` (`2.0086`) | `6.3817` (`1.9565`) | `True` / `0.00103` |

*(NVMe wear note: `--ple-io direct` streams the `11G` PLE table read-only from NVMe without touching swap or writing to SSD; across staging + 250+ benchmark runs total NVMe writes were only `~0.15 TB` / `1%` wear, `0` thermal warnings.)*

---

## 3. Source Code, PRs, & Our Two Custom C++ Patches

### 3.1 Base Repo & PR Stack
Upstream `Niko1221/Strata` (verified through `v0.2.36`) does **not** yet include the dual-GPU `ep2_decode` stack on `main`. Build from `Niko1221/Strata` **`v0.2.31` (commit `7275c58d6`)** with these PRs merged:
- **`#8269`**: `STRATA_HC_Q8_WIDE=1` (16-byte loads for `Q8_0` hyper-connection weights on `sm_61`)
- **`#8693`**: `8 GB / 256K` Qwen4 optimizations (decoupled prefill, PLE overlap/reuse)
- **`#8738`**: `int8` prompt kernels + 5th wave for i-quant downs (`IQ2_XXS`..`IQ3_S`, `IQ4_XS`)
- **`#8950`**: CUDA SWAR sign negation for `IQ3_XXS`/`IQ3_S` on GPUs `< sm_120` (mandatory on Pascal `sm_61`)
- **`#9420` + `#9776`**: Dual-GPU `STRATA_EP2=1` TP+EP decode (`q4_lite`), `STRATA_EP2_HOST_MBOX=1` non-P2P mailbox sync, asymmetric `TP=2` (`STRATA_EP2_GDN_K0`), host `--kv-resident` streaming without GPU0 KV duplication, `>=262K` `grid.y` fix, split-vocab top-K sampler
- **`#9453`**: Primary-GPU expert fallback during prefill when peer cannot execute the layer
- **`#9762`**: Opt-in `--sgf` runtime for `strata-q4-lite` *(optional)*

### 3.2 Custom C++ Patch #1 — Fix `temperature > 0` + `--mtp` Logit-Gather Bug (`engine/src/core/ep2_decode.cpp`)
In commit `a4f67f264`, `r_[1].head_logits` was switched to `cudaMemcpy2DAsync` with a trailing `break;`, leaving `r_[0].head_logits` inside a `for (int t = 0; t < T; ++t)` loop. Whenever `T > 1` (`--mtp`) and `temperature > 0` or `presence_penalty > 0`, GPU0 logits `t = 1..T-1` were never copied, corrupting sampled output into random multilingual tokens.

Apply this patch to `engine/src/core/ep2_decode.cpp`:
```diff
--- a/engine/src/core/ep2_decode.cpp
+++ b/engine/src/core/ep2_decode.cpp
@@ -5159,21 +5159,76 @@ bool Ep2Decode::run(int T, const int32_t* tokens, int64_t pos0, ExpertDispatch&
     }
 
     if (sampled || hist_d_ != nullptr || sampling_.logit_bias != nullptr) {
-        OnDevice on0(r_[0].dev);
-        const size_t full_b = (size_t) max_t_ * (size_t) n_vocab_ * sizeof(float);
-        if (full_logits_dev0_ == nullptr && !ck(cudaMalloc((void**) &full_logits_dev0_, full_b), "full_logits_dev0", err))
-            return false;
-        for (int t = 0; t < T; ++t) {
-            if (!ck(cudaMemcpyAsync(full_logits_dev0_ + (size_t) t * (size_t) n_vocab_,
-                                    r_[0].head_logits + (size_t) t * (size_t) r_[0].head.rows,
-                                    (size_t) r_[0].head.rows * sizeof(float), cudaMemcpyDeviceToDevice, r_[0].cs),
-                    "gather logits0", err))
+        strata::kernels::SamplerParams sp = sampling_;
+        sp.counter = (uint64_t) pos0;
+        const bool fast_split_sample =
+            sampled && hist_d_ == nullptr && sampling_.logit_bias == nullptr &&
+            sampling_.penalty_last_n <= 0 && !sampling_.greedy &&
+            sampling_.temperature > 0.0f && sampling_.top_k >= 1 && sampling_.top_k <= 64 &&
+            !ep2_env_on(std::getenv("STRATA_EP2_OLD_SAMPLE"));
+        bool did_fast = false;
+        if (fast_split_sample) {
+            const size_t pair_bytes = (size_t) max_t_ * 64u * 2u * sizeof(int32_t);
+            if (d_topk0_ == nullptr) {
+                void* p0 = nullptr;
+                if (alloc_owned(r_[0].dev, r_[0].owned_allocs, pair_bytes, &p0, "d_topk0", err)) {
+                    d_topk0_ = static_cast<int32_t*>(p0);
+                }
+            }
+            if (h_topk1_ == nullptr) {
+                void* hp = nullptr;
+                void *m0 = nullptr, *m1 = nullptr;
+                if (alloc_mapped_portable(pair_bytes, r_[0].dev, r_[1].dev, &hp, &m0, &m1, "h_topk1", err)) {
+                    h_topk1_ = static_cast<int32_t*>(hp);
+                    d_topk1_mapped0_ = static_cast<int32_t*>(m0);
+                    d_topk1_mapped1_ = static_cast<int32_t*>(m1);
+                }
+            }
+            if (d_topk0_ != nullptr && d_topk1_mapped0_ != nullptr && d_topk1_mapped1_ != nullptr) {
+                bool ok0 = false, ok1 = false;
+                {
+                    OnDevice on1(r_[1].dev);
+                    ok1 = strata::kernels::sample_shard_topk(
+                        r_[1].head_logits, T, r_[1].head.rows, r_[1].head.row_offset,
+                        (int) n_vocab_, sp, d_topk1_mapped1_, r_[1].cs);
+                }
+                {
+                    OnDevice on0(r_[0].dev);
+                    ok0 = strata::kernels::sample_shard_topk(
+                        r_[0].head_logits, T, r_[0].head.rows, r_[0].head.row_offset,
+                        (int) n_vocab_, sp, d_topk0_, r_[0].cs);
+                }
+                if (ok0 && ok1) {
+                    {
+                        OnDevice on1(r_[1].dev);
+                        if (!ck(cudaStreamSynchronize(r_[1].cs), "ep2 topk1 sync", err)) return false;
+                    }
+                    {
+                        OnDevice on0(r_[0].dev);
+                        strata::kernels::sample_merge_two_topk(
+                            d_topk0_, d_topk1_mapped0_, T, (int) n_vocab_, sp, r_[0].m_out, r_[0].cs);
+                        if (!ck(cudaStreamSynchronize(r_[0].cs), "ep2 topk merge sync", err)) return false;
+                    }
+                    did_fast = true;
+                }
+            }
+        }
+        if (!did_fast) {
+            OnDevice on0(r_[0].dev);
+            const size_t full_b = (size_t) max_t_ * (size_t) n_vocab_ * sizeof(float);
+            if (full_logits_dev0_ == nullptr && !ck(cudaMalloc((void**) &full_logits_dev0_, full_b), "full_logits_dev0", err))
+                return false;
+            if (!ck(cudaMemcpy2DAsync(full_logits_dev0_, (size_t) n_vocab_ * sizeof(float),
+                                      r_[0].head_logits, (size_t) r_[0].head.rows * sizeof(float),
+                                      (size_t) r_[0].head.rows * sizeof(float), (size_t) T,
+                                      cudaMemcpyDeviceToDevice, r_[0].cs), "gather logits0", err))
                 return false;
             if (p2p_active_) {
-                if (!ck(cudaMemcpyAsync(full_logits_dev0_ + (size_t) t * (size_t) n_vocab_ + (size_t) r_[0].head.rows,
-                                        r_[1].head_logits + (size_t) t * (size_t) r_[1].head.rows,
-                                        (size_t) r_[1].head.rows * sizeof(float), cudaMemcpyDefault, r_[0].cs),
-                        "gather logits1 p2p", err))
+                if (!ck(cudaMemcpy2DAsync(full_logits_dev0_ + (size_t) r_[0].head.rows,
+                                          (size_t) n_vocab_ * sizeof(float),
+                                          r_[1].head_logits, (size_t) r_[1].head.rows * sizeof(float),
+                                          (size_t) r_[1].head.rows * sizeof(float), (size_t) T,
+                                          cudaMemcpyDefault, r_[0].cs), "gather logits1 p2p", err))
                     return false;
             } else {
                 const size_t need = (size_t) max_t_ * (size_t) r_[1].head.rows;
@@ -5198,13 +5253,10 @@ bool Ep2Decode::run(int T, const int32_t* tokens, int64_t pos0, ExpertDispatch&
                                           (size_t) T, cudaMemcpyHostToDevice, r_[0].cs),
                         "gather logits1 h2d", err))
                     return false;
-                break;
             }
+            strata::kernels::sample_tokens(full_logits_dev0_, T, (int) n_vocab_, hist_d_, hist_len_, sp, r_[0].m_out, r_[0].cs);
+            if (!ck(cudaStreamSynchronize(r_[0].cs), "sample_tokens sync", err)) return false;
         }
-        strata::kernels::SamplerParams sp = sampling_;
-        sp.counter = (uint64_t) pos0;
-        strata::kernels::sample_tokens(full_logits_dev0_, T, (int) n_vocab_, hist_d_, hist_len_, sp, r_[0].m_out, r_[0].cs);
-        if (!ck(cudaStreamSynchronize(r_[0].cs), "sample_tokens sync", err)) return false;
     }
 
     for (int t = 0; t < T; ++t) out[t] = h_out_[t];
```

### 3.3 Custom C++ Patch #2 — Unlock EP2 `output_hc` `Q8_0` Quantization (`engine/src/core/native_dense.cpp`)
```diff
--- a/engine/src/core/native_dense.cpp
+++ b/engine/src/core/native_dense.cpp
@@ -1,4 +1,5 @@
 #include "strata/core/native_dense.hpp"
+#include "strata/core/ep2_policy.hpp"
 #include "strata/core/gfx11_extra.hpp"
@@ -295,13 +296,15 @@ bool NativeDense::weight_bytes_for(const std::vector<std::string>& shards, Weigh
         }
-        if (hc_q8_env())
+        if (hc_q8_env()) {
+            const bool ep2_hc = ep2_requested() || ep2_pp2_requested();
             for (const auto& [name, ref] : table.table_) {
-                if (name.rfind("blk.", 0) != 0 || !in_stage(name) || !hc_q8_name(name) || hc_seen.count(name) ||
+                if ((name.rfind("blk.", 0) != 0 && !ep2_hc) || !in_stage(name) || !hc_q8_name(name) || hc_seen.count(name) ||
                     !(name.ends_with("_down.weight") || name.ends_with("_up.weight")))
                     continue;
                 if (ref.ne0 % 32 == 0 && ref.elements == ref.ne0 * ref.ne1) total += alloc_bytes((uint64_t) ref.elements / 32 * 34);
             }
+        }
@@ -623,8 +626,9 @@ bool NativeDense::load(const std::vector<std::string>& shards, WeightTable& tabl
             uint64_t made = 0;
+            const bool ep2_hc = ep2_requested() || ep2_pp2_requested();
             for (auto& [name, ref] : table.table_) {
-                if (ref.q8_scale != nullptr || ref.hc_q8 != nullptr || name.rfind("blk.", 0) != 0 || !in_range(name) ||
+                if (ref.q8_scale != nullptr || ref.hc_q8 != nullptr || (name.rfind("blk.", 0) != 0 && !ep2_hc) || !in_range(name) ||
                     !hc_q8_name(name) || !(name.ends_with("_down.weight") || name.ends_with("_up.weight"))) continue;
```

### 3.4 Build Commands (`sm_61` Native)
```bash
cmake -G Ninja -S engine -B build-cuda12 \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_C_COMPILER=/usr/bin/gcc-13 -DCMAKE_CXX_COMPILER=/usr/bin/g++-13 \
  -DCMAKE_CUDA_COMPILER=/usr/local/cuda-12.8/bin/nvcc -DCMAKE_CUDA_HOST_COMPILER=/usr/bin/g++-13 \
  -DSTRATA_ENABLE_CUDA=ON -DSTRATA_BUILD_TESTS=OFF -DSTRATA_EXPERIMENTAL_SM60=ON \
  -DSTRATA_NATIVE_EXPERTS=ON -DSTRATA_PORTABLE=OFF -DSTRATA_Q6K_EXPERTS=ON \
  -DSTRATA_BUILD_HY4_FLASH=OFF -DSTRATA_GEOMETRY=q4_lite \
  -DCMAKE_CUDA_ARCHITECTURES="61-real;61-virtual" \
  -DCMAKE_BUILD_WITH_INSTALL_RPATH=ON -DCMAKE_SKIP_BUILD_RPATH=OFF -DCMAKE_INSTALL_RPATH='$ORIGIN'
cmake --build build-cuda12 --target strata -j 4

mkdir -p /opt/engines/strata-ep2-pascal
cp build-cuda12/strata /opt/engines/strata-ep2-pascal/
cp -L /usr/local/cuda-12.8/lib64/libcudart.so.12* \
      /usr/local/cuda-12.8/lib64/libcublas.so.12* \
      /usr/local/cuda-12.8/lib64/libcublasLt.so.12* /opt/engines/strata-ep2-pascal/
```

---

## 4. Model Splitting, Packing, MTP Drafter & Calibrated `STRP` Profile

1. **Split Shard-1 Trunk (removes `blk.40` MTP & splits merged tensors for `qwen4exp`):**
   ```bash
   PYTHON=terminal/.venv/bin/python
   $PYTHON terminal/tools/qwen4_split_gguf.py \
     --gguf /opt/models/gguf/UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf \
     --out /opt/models/strata_packs/qwen4-ud-iq4_xs-trunk40.gguf
   ```
   *(Repeat identically for `UD-Q4_K_XL` or `GSQ-RCO-IQ3_XXS`; pass `--iq1s-as-iq1m` if your source contains `IQ1_S` experts.)*
2. **Pack Dense Weights for Strata (`--compat-bf16`):**
   ```bash
   $PYTHON terminal/tools/iq_pack.py \
     --gguf /opt/models/strata_packs/qwen4-ud-iq4_xs-trunk40.gguf \
     --compat-bf16 \
     --out /opt/models/strata_packs/pack-iq4_xs
   ```
3. **Extract & Pack the Neural `blk.40` MTP Drafter:**
   ```bash
   $PYTHON terminal/tools/qwen4_mtp_rt.py \
     --gguf /opt/models/gguf/MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf \
     --out /opt/models/strata_packs/mtp-gsq-blk40-rt \
     --experts native
   ```
4. **Install the Calibrated `STRP` Expert Ordering (`v0.2.33` Improvement):**
   - Do **not** use the sequential `(0, 1, 2, 3...)` flat profile. Copy `terminal/data/qwen4_strp_ranks.bin` (`81,944` bytes `STRP v1`) to `/opt/models/strata_packs/expert-profile-40x256.bin`.
   - Because dual `8 GB` cards (`16 GB` VRAM) spill `16.25–19.92 GiB` of 4-bit experts to system RAM, calibrated ordering boosts cold-start speed by **`+10%` to `+36.7%`** (`UD-Q4_K_XL` jumped `38.0 → 50.4 tok/s`, `1M` `UD-IQ4_XS` jumped `41.6 → 51.8 tok/s`) and raises expert cache hit rates (`78–91.5%`).

---

## 5. Exact Runtime Configuration & Anti-Loop Sampling

### 5.1 Golden Environment Variables & CLI Flags
```json
{
  "exe": "/opt/engines/strata-ep2-pascal/strata",
  "args": [
    "--pack", "/opt/models/strata_packs/pack-iq4_xs",
    "--native", "/opt/models/strata_packs/qwen4-ud-iq4_xs-trunk40.gguf",
    "--native-dense-gguf", "/opt/models/strata_packs/qwen4-ud-iq4_xs-trunk40.gguf",
    "--ple-gguf", "/opt/models/gguf/UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf",
    "--ple-io", "direct",
    "--expert-profile", "/opt/models/strata_packs/expert-profile-40x256.bin",
    "--expert-cache", "auto",
    "--prefill", "4096",
    "--max-context", "262144",
    "--kv", "int8",
    "--vram-reserve-mib", "192",
    "--kv-resident", "32768",
    "--spec", "4",
    "--suffix-draft", "3",
    "--mtp", "/opt/models/strata_packs/mtp-gsq-blk40-rt",
    "--pool-workers", "6"
  ],
  "env": {
    "CUDA_DEVICE_ORDER": "PCI_BUS_ID",
    "CUDA_VISIBLE_DEVICES": "0,1",
    "STRATA_NO_ARENA_THP": "1",
    "STRATA_EP2": "1",
    "STRATA_EP2_HOST_MBOX": "1",
    "STRATA_SIDE_MIXER": "2",
    "STRATA_FUSE_WAIT": "2",
    "STRATA_B6_MMVQ_ROWS": "1",
    "STRATA_FUSE_DECODE": "1",
    "STRATA_GR_UP75": "0",
    "STRATA_ADAPT_NOWAIT": "1",
    "STRATA_ADAPT_LAG": "2",
    "STRATA_SPEC_COST": "1",
    "STRATA_PREFILL_CPU_SHARE": "0",
    "STRATA_HC_Q8": "1",
    "STRATA_HC_Q8_WIDE": "1",
    "STRATA_EP2_GDN_K0": "10",
    "STRATA_EP2_RESERVE0_MIB": "256",
    "STRATA_EP2_RESERVE1_MIB": "192"
  },
  "sampling": {
    "temperature": 1.0,
    "top_p": 0.95,
    "top_k": 20,
    "presence_penalty": 1.5,
    "repetition_penalty": 1.0,
    "penalty_last_n": 128
  }
}
```

### 5.2 Why Each Key Flag Matters
- **`STRATA_EP2_GDN_K0=10`**: Shifts `10K/20V` GatedDeltaNet state onto the faster Gen3×16 `GPU0` and `6K/12V` onto Gen2×4 `GPU1` (`12` overshifted `GPU0`).
- **`STRATA_HC_Q8=1 + STRATA_HC_Q8_WIDE=1 + STRATA_GR_UP75=0`**: Uses the fast Pascal 16-byte hyper-connection path (`+6.0 tok/s` vs default).
- **`RESERVE0=256 / RESERVE1=192 + --vram-reserve-mib 192`**: Keeps `~92.1%` of `GSQ-IQ3_XXS` experts resident across both 8 GB cards without NVIDIA driver paging stalls.
- **`--pool-workers 6`**: Sweet spot for host expert execution on a 4C/8T CPU (`8` workers starved the host dispatch thread and dropped speed to `14.7 tok/s`).
- **`--ple-io direct`**: Streams the `11G` PLE table via direct read-only NVMe I/O instead of filling Linux page cache (saves `~596 MiB` RAM).
- **`--kv-resident`**: Keeps the newest `32,768` tokens of QSA KV on GPU (`20,480` on `512K`/`1M` `UD-Q4_K_XL` and `1M k8v4` to preserve RAM headroom) while streaming older KV smoothly in host DDR3.
- **Anti-Loop Sampling (`t10_p15`):** Greedy `temperature=0.0` bypasses `presence_penalty` and loops during long compacted reasoning/tool sessions; `temperature=1.0 + presence_penalty=1.5` (`penalty_last_n=128`) stops loops while `repetition_penalty=1.0` keeps C/CUDA/Python syntax & JSON keys intact. Uncoupled MTP outperforms `STRATA_SPEC_COUPLED=1` by `+2–5 tok/s` with fewer echoes.

### 5.3 Launch Pattern (`serve.server` / OpenAI Router on `:8080`)
```bash
LD_LIBRARY_PATH=/opt/engines/strata-ep2-pascal \
PYTHONPATH=/opt/strata/terminal \
/opt/strata/terminal/.venv/bin/python -m serve.server \
  --engine strata \
  --config /etc/aibox/presets/qwen4-4bit-262k_strata.json \
  --tokenizer /opt/models/strata_packs/pack-iq4_xs/tokenizer \
  --host 127.0.0.1 --port 8081 --offline --fit-max-tokens
```
Place a lightweight OpenAI-compatible HTTP proxy in front on `0.0.0.0:8080` → `127.0.0.1:8081` if you want automatic preset switching across `32K/128K fp16`, `262K/512K/1M` (`UD-IQ4_XS` vs `UD-Q4_K_XL`) from IDE coding agents.

---

## 6. Pitfalls & Ruled-Out Options (What *Not* to Waste Time On)

1. **`QuixiAI/nvdriver` on Pascal:** Devices enumerated, but CUDA context creation (`cudaSetDevice`) hung inside `libcuda` with PFIFO runlist timeouts (`rmapi_engine.rs`); stock NVIDIA `580.196.11` is required.
2. **All `llama.cpp` / `ik_llama` / `buun` / `Betelgeuse` builds:** Capped at `15–38 tok/s` on dual GTX 1070 due to PCIe Gen2×4 transfer + lack of asymmetric EP2 host-mailbox caching (`Betelgeuse` `nvfp4` also unsupported on `sm_61`).
3. **`--kv fp8` on Pascal (`sm_61`):** Pascal lacks native FP8 tensor cores (`sm_89+`), whereas `sm_61` has native `dp4a` `int8` hardware — software `fp8` ran **`1.75×` slower** (`28.2 tok/s` vs `49.4 tok/s`) with the exact same `1 B/elem` RAM footprint. Always use **`int8`**, **`k8v4`**, or **`q4_0`** on Pascal.
4. **`262K fp16` KV on `32 GiB` Host RAM:** Trips swap (`+664 MiB` on load for `UD-IQ4_XS`); keep `fp16` KV at **`32K`–`128K`**, use `int8` at **`262K`–`512K`**, and use `q4_0` at **`1M`** (`~4.8 GiB` free headroom even at `696.4K` filled tokens).
5. **`DFlash2` on Pascal (`sm_61`):** Measured `16–24%` slower than `blk.40` MTP on `sm_61` and uses extra 8 GB VRAM. Stick with `--mtp`.
6. **Stock upstream `Strata v0.2.36` on dual-1070 Qwen4:** `v0.2.36` focuses on `NemoChonk-Nano-95B` and AMD/Ampere+, still excludes `ep2_decode.cpp` and our `sm_61` fixes, and includes zero Qwen4 code changes — if installing `v0.2.36` for newer models, keep it side-by-side rather than overwriting `strata-ep2-pascal`.
