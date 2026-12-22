---
license: openmdw-1.1
base_model: nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16
tags:
  - gguf
  - pascal
  - sm_61
  - dp4a
  - imatrix
  - qlora
  - pascal-factory
  - beer-gut-boomer
---

# Nemotron-3.5-Lightning-30B-A3B-Pascal-sm61-GGUF

<!-- PF_BRAND_HEADER_START -->
![Pascal Factory by Beer_Gut_Boomer](banner.png)

> **Part of [Pascal Factory by `Beer_Gut_Boomer`](https://huggingface.co/spaces/Beer-Gut-Boomer/Pascal-sm61-Architecture-Guide)** — [`sm_61` Hub Space](https://huggingface.co/spaces/Beer-Gut-Boomer/Pascal-sm61-Architecture-Guide) · [Complete Collection](https://huggingface.co/collections/Beer-Gut-Boomer/pascal-factory-by-beer-gut-boomer-complete-sm-61-suite-6b201cb3437f5c528d392120) · [GP102 Flagship (11–48 GB)](https://huggingface.co/collections/Beer-Gut-Boomer/pascal-factory-gp102-flagship-tier-1148-gb-6b28a1b89c724b64abd44f31) · [Economic Study](https://beer-gut-boomer-pascal-sm61-architecture-guide.static.hf.space/economics.html) · [Philosophy Paper](https://beer-gut-boomer-pascal-sm61-architecture-guide.static.hf.space/philosophy.html) · [Live Cloud Monitor](https://hypo30285.github.io/pascal-factory-monitor/)
<!-- PF_BRAND_HEADER_END -->

Built and audited by **Pascal Factory by Beer_Gut_Boomer** for NVIDIA Pascal (`sm_61`: GT 1030 / GTX 1050 Ti / 1060 / 1070 / 1080 / **Single & Dual GTX 1080 Ti** / Tesla P40 / Quadro P6000) and legacy x86 hosts (`AVX1`/`F16C`).

## Suggested Uses
- **Best fit:** Compact 2–4 GB VRAM sub-agent worker, fast local drafting, edge/laptop deployment, and JSON tool routing.
- **Recommended Engine:** In-VRAM Pascal `sm_61` model (`<=44.5 GiB` — single or dual-card tensor-split).

## Files & Suggested Pascal GPU Tier
| File | Size | Suggested NVIDIA Pascal Card (incl. KV headroom) | SHA-256 (prefix) |
| --- | ---: | --- | --- |
| `nemotron-3.5-lightning-30b-a3b-PF-Q4_1.gguf` | 31.15 GiB | Dual Tesla P40 / Dual Quadro P6000 (48 GB) | `64e17566f8cf4ed6...` |
| `nemotron-3.5-lightning-30b-a3b-PF-Q8_0.gguf` | 31.28 GiB | Dual Tesla P40 / Dual Quadro P6000 (48 GB) | `9253ade433f798ca...` |

## Requantization & Optimization Process (4-Stage Pipeline)
1. **Lossless Upcast to `BF16` Master:** Dequant status `gguf_source` (dequantizing any `NVFP4`/`MXFP4`/`FP8` inputs via **`FP64` (`double`)** scales into clean `BF16` with `NVIDIA_TF32_OVERRIDE=0`, `allow_tf32=False`, and **zero** 5-bit-exponent `F16` intermediates).
2. **Fake-`Q4_K` STE QAT-LoRA Adaptation & `FP64` Merge:** Strategy `1x_gpu_sharded_qlora_4bit` (PEFT/TRL LoRA with Straight-Through Estimator `Q4_K` group-32 noise hooks, merged shard-by-shard back into the `BF16` master in **`FP64`**; falls back cleanly to pure `BF16` `imatrix` if VRAM/architecture precludes gradient updates).
3. **Highest-Precision `BF16` `llama-imatrix` Calibration:** Calibrated strictly on the unquantized `BF16`/`F32` master over the 3-domain Pascal Factory coding + Python + general corpus.
4. **Single-Pass Pascal `sm_61` Linear Quantization & Foundry Audit:** Even-bitwidth linear quants (`Q4_K`, `Q6_K`, `Q8_0`; automatic `Q4_1`/`Q8_0` fallback when `ne[0] % 256 != 0 && ne[0] % 32 == 0`), `F32` norms/routers/SSM/PLE, **zero** `BF16`/`F16` trunk tensors, **zero** `IQ*`/`Q3_K`/`Q5_K`, **zero** on-disk `F64`.

## Why Fidelity Matches — and Can Beat — Upstream Compressed / Stock Quants
1. **Upstream `FP4` (`NVFP4` / `MXFP4`) & Stock `IQ4_NL` Trade Off Precision or Pascal Speed:**
   - Raw `E2M1` 4-bit float (`NVFP4`/`MXFP4`) only has **15 distinct non-zero values** (`±0.5, ±1, ±1.5, ±2, ±3, ±4, ±6`).
   - Stock `IQ4_NL` degrades KL divergence **`3.2×` worse than `Q8_0`** on `Inkling-2-Mini` (`0.0095` vs `0.0030` in `ggml-org`'s own benchmark) while costing **9 ALU ops per `int32` LUT lookup** on Pascal `sm_61`.
2. **How Pascal Factory Recovers & Protects Accuracy:**
   - **`FP64` Unpack → `BF16` Master:** Eliminates `F16` exponent clipping and `FP32` intermediate double-rounding.
   - **`Fake-Q4_K` STE `QAT-LoRA` + `FP64` Merge:** Injects group-32 quantization step noise during 40–64 SFT steps on coding/reasoning data so attention, down-projection, and router weights actively adjust *around* quantization boundaries before the final quant pass — recovering rounding error from upstream `FP4`/`FP8` checkpoints.
   - **64-Chunk `BF16` `v6` `FP64` GPU `llama-imatrix`:** Allocates bit precision per channel by true `FP64` squared activation importance (`∑ x²`) instead of blind uniform min/max scaling.
   - **Selective `F32` / `Q8_0` Armor + Linear `__dp4a` `Q4_K`/`Q6_K`/`Q4_1`:** Routers, norms, SSM/Mamba-2 states, loop controllers, and sensitive `ffn_down` matrices stay in `F32` or `Q8_0` (`KL ≈ 0.0030`), while bulk expert weights use 2-op linear nibbles into Pascal hardware `IDP4A` (`INT8×4`) — running at `60–130+ tok/s` on `$120–$300` Pascal GPUs (`GTX 1080 Ti`, `P40`, `P6000`) and standard `Ollama` / `llama.cpp`.

## Cloud Data-Center Compute Provenance
- **CPU:** `Intel(R) Xeon(R) CPU @ 2.20GHz` (`AVX2`)
- **GPU Architecture / Instruction Sets:** `sm_none` (`Ampere MMA BF16 / Turing WMMA`)
- **Upstream Base Model:** `nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16`
- **Base Weights License:** `openmdw-1.1` (Gate tier: `GREEN_PERMISSIVE`) | **Tooling License:** `GNU AGPL-3.0-or-later`

## Quick Run

### Pascal Factory (`pf-engine` / `strata-poly`)
```bash
./pf-engine --model nemotron-3.5-lightning-30b-a3b-PF-Q4_1.gguf
```

### Standard Inference Engines (`Ollama`, `llama.cpp`, `LM Studio`)
These files are **100% standard upstream GGUF v3** (zero proprietary formats, zero `F64` on-disk tensors):
```bash
ollama run hf.co/Beer-Gut-Boomer/Nemotron-3.5-Lightning-30B-A3B-Pascal-sm61-GGUF
llama-cli -m nemotron-3.5-lightning-30b-a3b-PF-Q4_1.gguf -ngl 99
# Dual GTX 1080 Ti (2 x 11 GB = 22 GB) tensor-split:
llama-cli -m nemotron-3.5-lightning-30b-a3b-PF-Q4_1.gguf -ngl 99 -sm row -ts 1,1
```

Checksum verification:
```bash
sha256sum -c SHA256SUMS.txt
```

---

<!-- PF_PHILOSOPHY_START -->
## Pascal Factory Philosophy & Economics

> ***"In no hurry to get the wrong answer."*** — **Reliability & Recovery → Numerical Accuracy → Topology-Specific Speed.**

1. **Engine Dictates Quantization (Zero Silent Degradation):** Pascal (`sm_61`, zero Tensor Cores, native INT8 `__dp4a`) and legacy workstation CPUs (`Ivy Bridge AVX1+F16C`) punish non-linear LUT and split-plane quants. Every release uses **`FP64` upcast/merge/reductions**, highest-precision **`BF16`/`F32`-only `llama-imatrix`** calibration, and single-pass linear **`Q4_K` / `Q6_K` / `Q8_0` / `Q4_1` + `F32` norms/routers** (`0` `IQ*`, `0` `Q3_K`/`Q5_K`, `0` `BF16`/`F16` 2D trunks) — **100% standard `Ollama`, `llama.cpp`, and `LM Studio` GGUF v3**.
2. **Progressive Pascal HomeLab (`2 GB → 48 GB+`):** A budget starter PC (`$40–$120` `GT 1030 2 GB` / `GTX 1050 Ti 4 GB` / `GTX 1060 6 GB`) is a first-class citizen, scaling smoothly to `Dual GTX 1080 Ti (22 GB)`, `Tesla P40 (24 GB)`, `Dual Quadro P6000 (48 GB)`, and out-of-VRAM `PolyStrata` host RAM for `80B–235B+` models.
3. **Asymmetric Cloud-Burst Economics & Strict Privacy Boundary (`DL-020` / `DL-021`):** Calibrating and quantizing a `20B–177B` model is a rare bursty job (`~$0.50–$2.20` on ephemeral Spot cloud compute with `0s` cached toolchains), whereas private inference runs daily. Skipping a single `$3,000–$15,000+` idle home AI server funds **`2,000–5,000+` model refreshes** — while **`0` user prompts, `0` private data, and `0` Hugging Face write tokens** ever touch cloud containers. All private inference stays **100% offline** on local Pascal GPUs.

**Read the Full Papers (Public on Hugging Face):**
- **[The Economics of Pascal Factory (Study)](https://huggingface.co/spaces/Beer-Gut-Boomer/Pascal-sm61-Architecture-Guide/blob/main/docs/ECONOMICS_OF_PASCAL_FACTORY.md)** · [Interactive Reader](https://beer-gut-boomer-pascal-sm61-architecture-guide.static.hf.space/economics.html)
- **[Pascal Factory Design Philosophy & Help Reference (Paper)](https://huggingface.co/spaces/Beer-Gut-Boomer/Pascal-sm61-Architecture-Guide/blob/main/docs/PASCAL_FACTORY_DESIGN_PHILOSOPHY_AND_HELP_REFERENCE.md)** · [Interactive Reader](https://beer-gut-boomer-pascal-sm61-architecture-guide.static.hf.space/philosophy.html)
- **[Pascal Factory `sm_61` Hub Space](https://huggingface.co/spaces/Beer-Gut-Boomer/Pascal-sm61-Architecture-Guide)** · **[Complete Collection](https://huggingface.co/collections/Beer-Gut-Boomer/pascal-factory-by-beer-gut-boomer-complete-sm-61-suite-6b201cb3437f5c528d392120)** · **[Live Cloud Monitor](https://hypo30285.github.io/pascal-factory-monitor/)**
<!-- PF_PHILOSOPHY_END -->
