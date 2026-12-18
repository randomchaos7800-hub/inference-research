# Mistral 5 Nano (NemoChonk Nano 95B-A7B Preview) in Strata on two GTX 1080 Tis (2026-12-17)

Follow-up to [mistral5-nano-20261217/](../mistral5-nano-20261217/) and [mistral5-nano-context-20261217/](../mistral5-nano-context-20261217/), same box (`cha0tikbench`, 2x EVGA GTX 1080 Ti 11 GB, Pascal `sm_61`, i7-9700K, 64 GB DDR4-2933, `nvidia_rs` driver), same weights (AtomicChat MXFP4_MOE GGUF, 53.38 GB, sha256-verified).

**Question:** Can we run Mistral 5 Nano natively in Strata on our two 2017 Pascal cards from a clean scratch build, verify correctness against `llama.cpp` PR #35028, and beat its 4K and 32K speeds?

**Answer:** **Yes.** Starting from upstream Strata PR [#10138](https://github.com/Niko1221/Strata/pull/10138) (`5533f9c67`, which added a native `strata-nemochonk` engine for `sm_75+`), we ported it to Pascal `sm_61` ([patch/strata-nemochonk-sm61.diff](patch/strata-nemochonk-sm61.diff), commit `edc559d12`, 10 files, +658 / -55 lines) and built it from scratch with CUDA 12.9 (`0` warnings, `0` register spills).

- **Correctness:** 21/21 checks in `nc_unit_test` pass in both FP32-SIMT and FP16-SIMT modes. Live HTTP `/tokenize` matches `llama.cpp` PR #35028 (`14e7c7a`) 9/9 exact. Greedy decode matches 32/32, 20/20 to EOS, and 64/64 on three prompts, and matches to near-tie splits at token 41/64 (`chat_code_bal`) and token 33/43 (`dsa_2500_needle`, through DSA top-2048 sparse attention; exact passphrase `coral-beacon-7184`). All 5 non-saturated teacher-forced next-token checks (including DSA index 33 at 2,502 tokens) match top-1 and share 9-10 of top 10 tokens (max probability difference `<= 0.0196`).
- **4K Nauta benchmark (3 arms x 3 interleaved rounds, 9/9 ok):** **41.44 to 41.88 tok/s** empty-context decode vs llama.cpp's 22.94 (**+81% to +83%**), **47.02 to 47.18 tok/s** decode at depth 3000 vs 22.83 (**+106% to +107%**), and **227.3 tok/s** prefill (`-ub 256`; 226.3 at `-ub 512`) vs 259 (**-12%**). Even on the very first cold-to-warm sample after warmup (before Strata's LRU expert cache warms on the repeated Nauta prompt), decode is **36.9 to 37.1 tok/s** (**+61%** over llama.cpp).
- **32K cold-cache needle fill (`32,256` tokens, needle at 10.0%, zero prior warmup):** **PASS** (`amber-falcon-1863` after `[/THINK]`), **234.24 tok/s** prefill (2 min 18 s) vs llama.cpp's 194.7 tok/s (2 min 46 s, **+20% faster**), and **33.05 tok/s** decode (117 tokens, 83.0% VRAM hit cold-cache) vs llama.cpp's 18.71 tok/s (**+77% faster**).

## Base, Pascal port, and clean scratch build

Strata `v0.2.33` has no NemoChonk support, but upstream PR [#10138](https://github.com/Niko1221/Strata/pull/10138) by Ruben Torney (head `5533f9c67`) adds a standalone `strata-nemochonk` engine supporting both Mistral safetensors and multi-shard GGUFs (`Q8_0` trunk + `MXFP4` routed experts). It targets `sm_75+`.

We cloned fresh into `~/engines/strata-nano` (leaving production `~/engines/strata` Qwen4 and `~/engines/strata-dsv41` untouched), branched `nemochonk-sm61` from `5533f9c67`, and applied commit `edc559d12` ([patch/strata-nemochonk-sm61.diff](patch/strata-nemochonk-sm61.diff), [runs/strata-commit.txt](runs/strata-commit.txt)):

1. **Pascal `sm_61` FP32-SIMT prefill and checked cuBLAS** (`CMakeLists.txt`, `nc_kernels.cuh`, `nc_kernels.cu`, `nc_kquant_kernels.cu`, `nc_engine.cu`, `nc_unit_test.cpp`):
   - GTX 1080 Ti (`sm_61`) has no Tensor Cores and runs native FP16 at 1/64 FP32 throughput. We added `nc_device_has_fp16_tc(dev)` (`sm >= 70`) and `nc_use_fp32_prefill(dev)` (default `true` on `sm < 70`, overrideable with `STRATA_NC_PREFILL_FP16=1` / `STRATA_NC_PREFILL_FP32=1`).
   - On `sm < 70`, all prefill linear GEMMs (BF16, FP8, F16, F32, and K-Quant / `Q8_0` dequant-to-GEMM paths) run in FP32-SIMT (`CUDA_R_32F`, `CUBLAS_COMPUTE_32F`, `CUBLAS_GEMM_DEFAULT`), avoiding Tensor Core flags and eliminating FP16 (`> 65504`) overflow risk. `d_fp8_deq` scratch is doubled to 4 B/elem in FP32 prefill mode (cost: ~119 MiB/GPU = 3 expert slots/layer).
   - Every `cublasGemmEx` call now goes through fail-loud `std::abort()` error wrappers (`nc_check_cublas`, `kq_check_cublas`).
   - `CMakeLists.txt` suppresses deprecated target noise for `60`/`61`/`70` (including `61-real`/`61-virtual`).
2. **Pascal SASS verification:** We inspected compiled `sm_61` SASS with `cuobjdump --dump-sass`. All hot weight and activation loads in `k_mxfp4_w1_act_batched` (9/0), `k_mxfp4_w2_accum_batched` (10/0), `k_kquant_gemv<Q8_0>` (840/0), and `k_mqa_attn_mqa16` (5/0) emit cached `LDG.E.CI` (no repeat of the DeepSeek struct-pointer uncached-load bug from [deepseek-v41-flash-20261214/](../deepseek-v41-flash-20261214/)), and `k_wait_flag_ge` emits `LDG.E.CV` + `MEMBAR.SYS.IVALLD`.
3. **Architecture semantics check against `llama.cpp` PR #35028 (`src/models/nemochonk.cpp`):** Confirmed AtomicChat's GGUF has 1,048 tensors (402 `Q8_0` trunk/embed/head, 56 `MXFP4` routed up/down expert stacks across 28 MoE layers, 518 `F32` norms/biases/router/conv, 72 `F16` strictly diagonal 3x3 `hc_*_mix` with `max_offdiag = 0.0`), matching `k_gdp_o_norm_gated` (`rms_norm(x * silu(z)) * w`), `nc_dsa_indexer_topk` (`w_scale = 1/sqrt(idx_dim * idx_heads)`), and `MXFP4` layout conversion.
4. **Tekken v15 tokenizer fix** (`nc_tekken.hpp`): Added `encode_with_special()` and the leading-space-before-punctuation merge rule (` ?[^\s\p{L}\p{N}]+[\r\n]*`), matching `llama-vocab.cpp` (`LLAMA_VOCAB_PRE_TYPE_TEKKEN_NUM3`).
5. **Harness compatibility and prompt caching** (`nc_http_server.hpp`, `nc_engine.hpp`, `nc_engine.cu`, `nc_main.cpp`): Added llama.cpp-compatible `/tokenize`, `/detokenize`, `/completion` (strict finite-integer and vocab-bounds HTTP 400 validation, HTTP 500 on decode failure, `predicted_n = gen_ids.size()`, `predicted_per_second = decode_steps / (tg_ms / 1000)`), `cache_prompt` GDP conv+SSM snapshot/restore with untouched append-only DSA KV reuse (invalidated at the top of `reset_state()` and `save_prompt_snapshot()`), and `-m`, `-c`, `-ub`, `--list-devices` CLI aliases so unmodified `nauta_kit.py` and `fill.py` drive `strata-nemochonk` directly.

**Clean scratch build (`~/engines/strata-nano/build-sm61`):**
- Toolchain: CUDA 12.9.86, `g++-14`, `CMAKE_CUDA_ARCHITECTURES=61`, `-DNEMOCHONK_PTXAS_VERBOSE=ON`.
- Build diagnostics: **0 compiler warnings, 0 register spills (`0 bytes spill stores/loads`), 0 stack frames, max 10,240 B shared memory** across all `sm_61` kernels.
- Binary SHA-256 ([runs/build-sm61.sha256](runs/build-sm61.sha256)):
  - `strata-nemochonk`: `1b9fae35b38eef92837dcae3036d72d3adceee087062bd751fca084da3297c37`
  - `nc_unit_test`: `67bbdb377c9cd14cd06550246fd2eccd72a93a866dec66da1989c58438f88a34`

## Correctness evidence

All parity checks ran on the final scratch binary (`1b9fae35...`) against `llama.cpp` PR #35028 (`14e7c7a`, `-ncmoe 28 -ts 30,10 -ub 512`) on the exact same AtomicChat MXFP4_MOE GGUF.

### 1. Kernel unit tests (`nc_unit_test`)

All **21/21 `[PASS/CHECK]`** assertions passed (`ALL UNIT TESTS: PASS`) in both default FP32-SIMT ([runs/unit_test_final_fp32.log](runs/unit_test_final_fp32.log)) and `STRATA_NC_PREFILL_FP16=1` ([runs/unit_test_final_fp16.log](runs/unit_test_final_fp16.log)), including:
- MXFP4 CPU (AVX2-FMA) vs GPU (CUDA): `cos=1.0000000` (single-token and grouped 5-token).
- GDP Householder=3 recurrence GPU vs CPU ref: `max_abs=0.000000`.
- DSA Lightning Indexer top-2048 over 2,500 tokens and 256K 11-bit parallel radix top-2048 over 65,536 tokens: `bad=0`.
- FP8-E4M3 GEMV/GEMM, S4_K / S3_K / S2_K (`cos=1.0000000`), MoE routers (`id_mismatch=0`).
- K-Quant `Q4_K`/`Q6_K`/`Q5_K`/`Q3_K`/`Q8_0` (`min_cos >= 0.9999827`), fused `Q8_1` epilogues (`0 byte diff`), MQA-16 shared KV (`kv=64/1024`, `cos=0.9999987`).
- Peer Direct Signal MXFP4 (`GPU1->GPU0` under `nvidia_rs`): `cos=1.0000000`, `flag=1`.

### 2. Live HTTP `/tokenize` parity

**9/9 exact** token-ID match against `llama-server /tokenize` ([runs/parity/strata_final_parity.json](runs/parity/strata_final_parity.json)): `raw_france` (5/5), `nauta_short` (15/15), `numbers_punct` (32/32), `nauta_3000` (2,440/2,440), `fill_prefix` (13/13), `fill_end_think` (1/1), `fill_end_inst` (1/1), `fill_needle` (28/28), and `fill_question` (29/29).

### 3. Greedy generation (temperature 0) vs `llama.cpp`

Normalized for EOS reporting (`llama.cpp` appends trailing EOS id `2` to `tokens`; Strata stops before appending it). Full token arrays and texts are in [runs/parity/llama_ref.json](runs/parity/llama_ref.json) and [runs/parity/strata_final_parity.json](runs/parity/strata_final_parity.json).

| Prompt | Prompt tokens | Exact token prefix | Result / notes |
|---|---|---|---|
| `raw_france` | 6 | **32 / 32** | Bit-identical continuation (` Paris. It is the largest city...`) |
| `chat_australia` | 27 | **20 / 20 (to EOS)** | Bit-identical through `[THINK]...[/THINK]Canberra` |
| `chat_time_math` | 30 | **64 / 64** | Bit-identical reasoning and answer (`155`) |
| `chat_code_bal` | 36 | **41 / 64** | Near-tie flip at index 41 (`" can"` vs `" should"`, reconverges at tokens 42-46) |
| `dsa_2500_needle` | 2,469 (> 2,048 DSA) | **33 / 43 (to EOS)** | Near-tie flip at index 33 (`" exact"` vs `" exactly"` in reasoning); exact passphrase `coral-beacon-7184` |

### 4. Teacher-forced top-10 distribution parity (including divergence points)

For every non-saturated check (including the two greedy split points and through DSA sparse attention at 2,502 tokens), both engines agree on the top-1 token and share 9-10 of the top 10 tokens ([runs/parity/llama_tf_ref.json](runs/parity/llama_tf_ref.json), [runs/parity/strata_final_parity.json](runs/parity/strata_final_parity.json), [runs/parity/llama_dsa33.json](runs/parity/llama_dsa33.json), [runs/parity/strata_dsa33.json](runs/parity/strata_dsa33.json)):

| Check | Prefix len | Top-1 match | Shared top-10 | Max shared prob diff | llama.cpp top-2 | Strata top-2 |
|---|---|---|---|---|---|---|
| `raw_france` tok 0 | 6 | yes | 10 / 10 | 0.01961 | `' Paris'` 0.7049, `' **'` 0.1257 | `' Paris'` 0.7245, `' **'` 0.1207 |
| `raw_france` tok 1 | 7 | yes | 10 / 10 | 0.00558 | `'.'` 0.4483, `','` 0.2506 | `'.'` 0.4427, `','` 0.2542 |
| `chat_code_bal` idx 41 | 77 | yes | 10 / 10 | 0.00955 | `' can'` 0.4828, `' should'` 0.4562 | `' can'` 0.4733, `' should'` 0.4581 |
| `chat_code_bal` idx 55 | 91 | yes | 10 / 10 | 0.00482 | `'.'` 0.4918, `' closing'` 0.4615 | `'.'` 0.4870, `' closing'` 0.4663 |
| `dsa_2500_needle` idx 33 | 2,502 (DSA) | yes | 9 / 10 | 0.01354 | `' exact'` 0.4955, `' exactly'` 0.4701 | `' exact'` 0.4837, `' exactly'` 0.4836 |

On the split points, both engines agree on top-1 under teacher-forced batch prefill, while each engine itself flips a 0.01 to 3.0 percentage-point tie between its own batch prefill and single-token decode paths (for example, at `chat_code_bal` idx 41 Strata's prefill favors `' can'` while its decode picked `' should'`, and at idx 55 llama.cpp's prefill favors `'.'` while its decode picked `' closing'`). At `dsa_2500_needle` idx 33, Strata's top-2 gap is `0.000108` (`0.483746` vs `0.483638`), with top 9 of 10 tokens in identical rank order through DSA top-2048 attention.

### 5. `cache_prompt` and HTTP input validation

- Repeating `dsa_2500_needle` (len 2,469) with `cache_prompt: true` hit `cache_n=2469` twice with bit-identical tokens to the uncached run.
- Sending an unrelated prompt invalidated the snapshot cleanly (`cache_n=0` on the next `dsa_2500_needle` call) and still produced identical output.
- 5/5 malformed token-array inputs (`float`, `string`, negative ID, out-of-vocab ID on `/completion`, out-of-vocab ID on `/detokenize`) returned HTTP 400.

## 4K Benchmark (Nauta kit) vs `llama.cpp`

### Method

Same unmodified [`kit/nauta_kit.py`](https://github.com/nauta-project/nauta/blob/03af6905d0aad6645af820d30580f8f48df24dae/kit/nauta_kit.py) (`03af690`, sha256 `3158c4aa...5481`) as [mistral5-nano-20261217/](../mistral5-nano-20261217/), wrapped only by [harness/rounds-strata.py](harness/rounds-strata.py) to swap the arm list for 3 chunk sizes (`-ub 256`, `-ub 512`, `-ub 1024`) across 3 interleaved rounds:

```
round 1: ub256  ub512  ub1024
round 2: ub1024 ub256  ub512
round 3: ub512  ub1024 ub256
```

Every load launched `strata-nemochonk` through [harness/strata-server-ns](harness/strata-server-ns) with:

```
strata-nemochonk -m NemoChonk-Nano-95B-A7B-Preview-MXFP4_MOE-00001-of-00002.gguf -c 4096 \
  -ub {256|512|1024} --gpus 2 --split 20 --cpu-threads 7 --vram-reserve-gb 0.5 --promote 3
```

`--split 20` places blocks 0..19 on GPU 0 and blocks 20..39 (plus the 262k-vocab head) on GPU 1, splitting the 8 DSA attention layers 4/4 and the 28 MoE layers 14/14. Every load logged `P2P=1`, `overlap=1`, `CPU=7 thr (mxfp4=avx2-fma)`, and `Host RAM experts: 44.62 GiB`.

### Results (medians over 3 rounds; spread = `(max - min) / mean`)

| Engine / arm | Loads ok | Decode, empty ctx (tok/s) | Spread | Prefill 3000 (tok/s) | Spread | Decode at 3000 (tok/s) | Spread | VRAM experts (GPU0 / GPU1 slots per MoE) |
|---|---|---|---|---|---|---|---|---|
| **Strata `-ub 256`** | 3/3 | **41.50** (40.96 / 41.58 / 41.50) | 1.5% | **227.3** (227.33 / 222.85 / 227.34) | 2.0% | **47.02** (46.42 / 47.02 / 47.24) | 1.7% | 4,872 / 14,336 (34.0%: 183 / 165) |
| **Strata `-ub 512`** | 3/3 | **41.44** (41.74 / 41.44 / 41.39) | 0.9% | **226.3** (224.03 / 226.33 / 226.25) | 1.0% | **47.12** (47.12 / 47.70 / 45.94) | 3.7% | 4,788 / 14,336 (33.4%: 180 / 162) |
| **Strata `-ub 1024`** | 3/3 | **41.88** (41.88 / 42.16 / 41.55) | 1.4% | **209.0** (209.02 / 208.52 / 211.15) | 1.3% | **47.18** (45.83 / 47.41 / 47.18) | 3.4% | 4,634 / 14,336 (32.3%: 175 / 156) |
| llama.cpp `-ncmoe 27 -ts 30,10 -ub 2048` (baseline) | 3/3 | 22.94 (23.30 / 22.94 / 22.90) | 1.7% | 259 | 0.5% | 22.83 | - | 9 of 28 whole MoE layers on GPU (32.1%) |

Full JSON and all 9 server logs are in [runs/strata4k/result.json](runs/strata4k/result.json) and [runs/strata4k/result_logs/](runs/strata4k/result_logs/).

### Important note on Strata's LRU expert cache in Nauta's kit

Unlike llama.cpp's static whole-layer placement (`-ncmoe 27`), Strata maintains a dynamic per-layer LRU VRAM cache across **all 28 MoE layers** (156 to 183 of 512 experts per layer on GPU, promoted after 3 hits). Nauta's kit sends one discarded 32-token warmup, then 3 x 128-token samples on the same short prompt, then a 2,441-token prefill and 2 x 64-token cached samples. Within every fresh load, the cache warms across samples:

| Stage inside each fresh load | Median across 3 rounds (`ub256` / `ub512` / `ub1024`) | Observed VRAM expert hit rate | vs llama.cpp (22.94 / 22.83) |
|---|---|---|---|
| Empty-ctx sample 1 (first 128 tok after warmup) | **37.05 / 36.92 / 36.95 tok/s** | 85.8% to 86.2% | **+61%** |
| Empty-ctx sample 2 (warmed on repeated prompt) | 41.61 / 41.70 / 42.16 tok/s | 92.8% to 93.3% | +81% to +84% |
| Empty-ctx sample 3 (Nauta median = middle of 3) | **41.50 / 41.44 / 41.95 tok/s** | 93.1% to 93.4% | **+81% to +83%** |
| Depth-3000 sample 1 (cached prompt) | 44.47 / 44.81 / 43.65 tok/s | ~95.8% | +91% to +96% |
| Depth-3000 sample 2 (cached prompt, warmed) | 48.67 / 49.43 / 49.93 tok/s | ~98.9% | +113% to +119% |

Even the first cold-to-warm sample (37 tok/s) and the cold-cache 32K fill decode below (33.05 tok/s, zero prior warmup) are 61% to 77% faster than llama.cpp. The reason is architectural: llama.cpp puts 19 of 28 MoE layers 100% on CPU, whereas Strata keeps the hottest third of experts resident on GPU in every single layer and overlaps the remaining cold AVX2-FMA experts on the i7-9700K.

On 4K prefill, Strata trails llama.cpp's `-ub 2048` by 12% (227.3 vs 259 tok/s) because Pascal runs dequantized FP32-SIMT SGEMM on the `Q8_0` trunk. Raising Strata's `-ub` from 512 to 1024 hurts prefill (226.3 -> 209.0 tok/s) because the larger chunk scratch (`0.24 -> 0.44 GiB/GPU`) displaces 154 VRAM expert slots (4,788 -> 4,634), sending more prefill experts to CPU.

## 32K cold-cache needle fill vs `llama.cpp`

We ran the exact `fill.py` harness and the same shuffled real-text corpus (`corpus.txt` + `corpus.txt.ids.json`, sha256 `e7f2cac2...`) from [mistral5-nano-context-20261217/](../mistral5-nano-context-20261217/) against a freshly started `strata-nemochonk` server (`-c 32768 --gpus 2 --split 20 -ub 512 --cpu-threads 7 --vram-reserve-gb 0.5 --promote 3`, **zero prior warmup**).

Full JSONL record, `free -m` snapshots, and server log are in [runs/fill32k/](runs/fill32k/).

| Engine / config | Prompt tokens | Needle pos (10%) | Prefill tok/s | Fill time | Decode tok/s (tokens) | Needle (`[/THINK]` answer) | Host RAM used / avail (MiB) |
|---|---|---|---|---|---|---|---|
| **Strata `-c 32768 -ub 512 --split 20`** (4,704/14,336 VRAM experts = 32.8%) | 32,256 | 3,239 | **234.24** | **2 min 18 s** (137.7 s) | **33.05** (117, 83.0% VRAM hit) | **pass** (`amber-falcon-1863`) | 48,353 / 15,784 (Swap: 0) |
| llama.cpp Config A (`-c 262144 -ncmoe 36 -ts 20,20 -ub 2048`, f16 KV) | 32,256 | 3,239 | 194.7 | 2 min 46 s (166 s) | 18.71 (118) | pass (`amber-falcon-1863`) | 46,719 / 17,418 |

Why Strata pulls ahead by **+20% on prefill** and **+77% on decode** at 32K: Strata tiles the DSA lightning indexer score matrix (`IDX_TILE = 32`), so its `kv+scratch` allocation at 32K is only **0.24 GiB per GPU** (versus llama.cpp's 1,697 MiB compute buffer, which forced `-ncmoe 36` on the long-context config and pushed almost all expert layers to RAM). Strata keeps 177/159 expert slots per MoE layer in VRAM at 32K.

## Cross-family reviews

- **Implementation, build, and benchmark execution:** Antigravity / Gemini 4 Neon (Pascal `sm_61` port, clean scratch builds, parity suites, 4K Nauta and 32K needle runs).
- **Claude Fable 5.2 (pre-build design and diff review):** Caught non-aborting cuBLAS check wrappers, two unchecked F32 router-gate `cublasGemmEx` calls, missing `-ub` alias for `nauta_kit.py`, missing snapshot invalidation in `reset_state()` and top of `save_prompt_snapshot()`, `predicted_n` reporting `decode_steps` instead of `gen_ids.size()`, benchmark-shaped snapshot save guard, missing `61-real` CMake regex, and requested `k_wait_flag_ge` SASS inspection. All fixed before building.
- **OpenAI Codex (`gpt-6-astra`) (adversarial diff and Window 3 parity review):** Caught silent HTTP 200 on decode failure in `/completion`, the F16-weight branch ignoring `nc_use_fp32_prefill`, non-integer / out-of-vocab token acceptance, a broken `top_logprobs` key in the Window 3 parity script, residual ASCII-only Tekken classification, and requested teacher-forced logprob parity at divergence points. All code bugs were fixed, cleanly rebuilt, and verified in Window 4.
- **Claude Fable 5.2 (final diff and Window 4 parity review):** Independently verified the live git diff, binary SHA-256 checksums, unit-test timestamps, and JSON parity receipts; cleared both benchmark runs; requested the additional teacher-forced DSA index-33 check (run at the start of Window 5, confirming top-1 match and a 0.01-point top-2 coin flip); and flagged the batch-vs-decode near-tie framing used above.

## Failures, caveats, and what's left

- **Window 2 script typo (47 s downtime):** `capture_llama_ref.py` failed to parse due to a Python f-string backslash before starting any server; the EXIT trap freed the GPUs cleanly. Added `python3 -m py_compile` and `bash -n` pre-checks before all later GPU windows.
- **Window 3 parity script bug:** An early comparator script read `probs` instead of llama.cpp's `top_logprobs` key; caught by Codex and replaced by [harness/verify_final_parity.py](harness/verify_final_parity.py) for Window 4.
- **Orphaned pre-restart session:** A duplicate agent session briefly ran Window 1 (46 s, stock unit test) before being terminated; its working tree changes were audited before our clean commit and scratch build.
- **No GPU or driver faults:** Zero Xid or fault lines in `dmesg`, zero OOMs, disk stayed at 75%, and both `~/engines/strata` and `~/engines/strata-dsv41` were untouched.
- **What's left / untested:**
  - Context ladder above 32K (128K, 256K, 1M) in Strata was not run in this session.
  - MTP speculative decoding was not tested (AtomicChat's GGUF has no MTP tensors).
  - `--peer-device` sweeps and a full `STRATA_NC_PREFILL_FP16=1` Nauta sweep were not run (a Window 3 spot-check showed FP32-SIMT and FP16-SIMT within 0.5% on prefill: 258.6 vs 260.0 tok/s, while FP32 eliminates FP16 overflow risk).
  - `nc_tekken.hpp` still uses ASCII character helpers inherited from PR #10138 (non-ASCII Unicode punctuation/letter edge cases are untested; all 9 English/code/special-token test strings matched `llama.cpp` 9/9 exact).
  - Unmodified `nauta_kit.py` records `"engine": {"name": "llama.cpp", "version": "unknown"}` and prints `"Some loads failed"` at the end because its summary expects its built-in 4-arm layout; all 9 loads are `"status": "ok"` in [runs/strata4k/result.json](runs/strata4k/result.json).
  - Updated 2026-12-18: focused Pascal `sm_61`-only upstream PR opened at [RubenTorney/Strata#35](https://github.com/RubenTorney/Strata/pull/35) (see [Upstream PR](#upstream-pr) below).

## Bench downtime (Qwen4 service)

Every GPU session used `bench-gpu take`, released with `bench-gpu free --resume`, and verified `loaded: true` on production Qwen4 `/health` ([runs/downtime.log](runs/downtime.log)):

| Window | Take (Pacific) | Qwen4 `/health` ok | Duration | Purpose |
|---|---|---|---|---|
| 1 | 18:58:22 | 18:59:08 | 46 s | Stock PR #10138 unit test probe (pre-restart session) |
| 2 | 19:14:00 | 19:14:47 | 47 s | `sm_61` unit tests; aborted cleanly on Python syntax typo |
| 3 | 19:15:13 | 19:18:31 | 198 s | Initial llama.cpp ref capture + Strata FP32/FP16 parity |
| 4 | 19:24:52 | 19:26:47 | 115 s | Final clean build: 21/21 unit tests (FP32+FP16) + teacher-forced parity |
| 5 | 19:31:05 | 19:43:14 | 729 s | DSA index-33 check + 4K Nauta 3x3 benchmark + 32K cold-cache needle fill |
| **Total** | | | **1,135 s (18.9 min)** | Production Qwen4 healthy (`loaded: true`) after every window |

## Files

- [patch/strata-nemochonk-sm61.diff](patch/strata-nemochonk-sm61.diff): exact `git diff 5533f9c67..edc559d12` against Strata PR #10138 (10 files, +658 / -55 lines).
- [harness/](harness/): `strata-server-ns` (nvdriver namespace launcher), `rounds-strata.py` (3x3 arm override for unmodified `nauta_kit.py`), `run_window4_parity.sh`, `run_window5_bench.sh`, `capture_llama_ref.py`, `capture_tf_llama.py`, `verify_final_parity.py`, `check_dsa33.py`.
- [runs/](runs/): `strata-commit.txt`, `build-sm61.sha256`, `downtime.log`, `unit_test_final_fp32.log`, `unit_test_final_fp16.log`, `parity/` (llama.cpp and Strata JSON receipts for greedy, teacher-forced, and DSA index 33), `strata4k/` (`result.json`, `run-all.log`, and all 9 server logs in `result_logs/`), `fill32k/` (`strata-32k.jsonl`, `fill.log`, `strata-32k.server.log`, `free-before-fill.txt`, `free-after-fill.txt`).

## Upstream PR

- **PR:** [RubenTorney/Strata#35](https://github.com/RubenTorney/Strata/pull/35) (`randomchaos7800-hub:nemochonk-sm61-v2`, commit `906f39c1b` rebased onto `RubenTorney/Strata:feat/nemochonk-nano-95b` at `baf8bbfc0`, 6 files, +305 / -33 lines), linked on [Niko1221/Strata#10138](https://github.com/Niko1221/Strata/pull/10138#issuecomment-7841746721).
- **Scope:** Pascal `sm_61` FP32-SIMT prefill support only (dropped the `/completion` + `/tokenize` HTTP shim per Strata's one-problem-per-PR rule; Tekken v15 Unicode parity, `dense_gib` guard, and KV+GDP prefix caching had already landed upstream). Every behavioral change is gated on `sm < 70` (or explicit `-DCMAKE_CUDA_ARCHITECTURES=61`); default `sm_75..120a` fatbin built cleanly (`0` errors, `0` spills, `0` warnings in `engine/src/nemochonk/*`; not run on `sm_70+` hardware).
- **Re-validation on 2x EVGA GTX 1080 Ti (`sm_61`, CUDA 12.9.86, `g++-14`):** `0` warnings in `engine/src/nemochonk/*`, `0` register spills across 345 device functions, `check_no_ggml` / `check_no_mmq` / `check_isa_guard` CLEAN, `29/29` `nc_unit_test` suites PASS (including new BF16, FP8-BF16, and F16 `M=8` prefill parity checks), `4/4` greedy prompts bit-identical to `llama.cpp` PR #35028 (`raw_france` 32/32, `chat_australia` 20/20, `chat_time_math` 64/64, `dsa_2500_needle` 43/43), and 4K `--serve` rerun at **43.10 tok/s** median empty-ctx decode (`37.11`/`43.10`/`43.39`), **218.44 tok/s** 2,441-token prefill, and **46.93–48.45 tok/s** depth-3000 decode (Qwen4 downtime across 3 verification windows: 163 s; healthy after every window).

## Demo video

A 22.6 s screen recording of the model streaming an answer on the two cards, with the server's measured **41.6 tok/s** decode: [video/](video/) (mp4, scripts, stills, sha256; run on the v2 build, Qwen4 downtime 6 min 20 s).

## Credits

- Mistral AI and NVIDIA for the model and open weights.
- Ruben Torney and Niko1221 for Strata and the native `strata-nemochonk` engine (PR [#10138](https://github.com/Niko1221/Strata/pull/10138)).
- ngxson for the `llama.cpp` NemoChonk port (PR [#35028](https://github.com/ggml-org/llama.cpp/pull/35028)).
- AtomicChat for the MXFP4_MOE GGUF conversion and published checksums.
- Nauta ([@i_wanna_trip](https://x.com/i_wanna_trip)) for `nauta_kit.py`.
