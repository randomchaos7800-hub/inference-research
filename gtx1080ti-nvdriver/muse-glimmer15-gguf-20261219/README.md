# Muse-Glimmer-1.5-30B: own BF16 + 4-bit GGUFs vs Meta and Unsloth official GGUFs (KLD vs BF16)

2026-12-19/20. Bench box (`cha0tikbench`, i7-9700K, 64 GB DDR4, 2x EVGA GTX 1080 Ti 11 GB on open-source `nvidia_rs`). Official GGUFs already existed before this run (Meta, Unsloth, ggml-org, bartowski). Nothing was uploaded to Hugging Face; the GGUF files stay on the bench under `~/models/muse-glimmer15/`.

**Short answer:** `llama.cpp` `eb5ae10` converts `meta-models/Muse-Glimmer-1.5-30B` cleanly to BF16 GGUF (51.90 GiB text-only) once run with `transformers>=5` (`5.27.1`). Against our BF16 logits on wikitext-2 **test** (40 chunks x 512), both Meta's official `INT4-Q4_K` (14.61 GiB) and Unsloth's `UD-Q4_K_XL` (14.61 GiB) are statistically identical (mean KLD **0.0570** and **0.0571**, 90.65-90.68% same top token, PPL 6.495-6.500 vs BF16 6.349): both are 100% `Q4_K` conversions of Meta's INT4 QAT checkpoint. Our direct-from-BF16 plain `Q4_K_M` (15.77 GiB, +1.16 GiB) cuts mean KLD nearly in half (**0.0304**, 93.08% same top, PPL **6.441**), and our Cascade-3-v2-style custom mix `v2-Q8attn-IQ4NL` (17.92 GiB, `Q8_0` embeddings/output/attention + `IQ4_NL` FFN, no imatrix) cuts mean KLD to **0.0231** (median **0.0077**, **94.24%** same top token) while fitting 100% on 2x GTX 1080 Ti with 131K `f16` KV cache.

## Result (KLD vs our BF16, wikitext-2 test, 40 chunks x 512)

Same saved CPU BF16 logits (`base40.kld`, `Mean PPL(base) = 6.3486 +/- 0.1623`, final chunk estimate `6.3589 +/- 0.1632`) for every row (`--kl-divergence-base`). Lower KLD is better. `+/-` are `llama-perplexity`'s standard errors.

| file | source / method | size (bytes) | GiB | run on | mean KLD | p99 KLD | median KLD | same top token | PPL (BF16 = 6.3486) | PPL ratio |
|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|
| Meta `Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf` | Meta official (INT4 QAT -> 100% Q4_K) | 15,686,273,440 | 14.61 | CPU (parity ref) | 0.0584 +/- 0.0014 | 0.593 | 0.0215 | 90.48 +/- 0.29 % | 6.4997 | 1.0238 |
| Meta `Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf` | Meta official (INT4 QAT -> 100% Q4_K) | 15,686,273,440 | 14.61 | GPU (`-ngl 99`) | 0.0570 +/- 0.0014 | 0.562 | 0.0210 | 90.65 +/- 0.29 % | 6.4946 | 1.0230 |
| Unsloth `Muse-Glimmer-1.5-30B-UD-Q4_K_XL.gguf` | Unsloth official (INT4 QAT -> 100% Q4_K) | 15,686,273,120 | 14.61 | GPU (`-ngl 99`) | 0.0571 +/- 0.0014 | 0.571 | 0.0211 | 90.68 +/- 0.29 % | 6.5001 | 1.0239 |
| Ours `Muse-Glimmer-1.5-30B-Q4_K_M.gguf` | Plain PTQ `Q4_K_M` from our BF16 | 16,935,315,776 | 15.77 | GPU (`-ngl 99`) | 0.0304 +/- 0.0009 | 0.317 | 0.0111 | 93.08 +/- 0.25 % | **6.4411** | **1.0146** |
| **Ours `Muse-Glimmer-1.5-30B-v2-Q8attn-IQ4NL.gguf`** | Custom PTQ (`Q8_0` attn/embd/out, `IQ4_NL` FFN, no imatrix) | **19,246,235,712** | **17.92** | GPU (`-ngl 99`) | **0.0231 +/- 0.0007** | **0.273** | **0.0077** | **94.24 +/- 0.23 %** | 6.4597 | 1.0175 |

**Read and caveats:**
- **CPU vs GPU KLD parity:** BF16 base logits (`base40.kld`) took 9,506 s (2 h 38 min) on CPU (6 threads, `nice 15 / ionice -c3`, while production Qwen4 served). Running all four 4-bit KLDs on CPU at ~31 min each would have pushed GPU benchmarking past the 04:30 PT production restore window, so we completed Meta `INT4-Q4_K` on CPU (1,846 s) as a parity anchor, then evaluated all four 4-bit quants on GPU (49-59 s each) against the exact same CPU `base40.kld`. On Meta `INT4-Q4_K`, CPU vs GPU agrees within ~1 SE (mean KLD 0.0584 vs 0.0570, same top 90.48% vs 90.65%, PPL 6.500 vs 6.495).
- **QAT vs PTQ fairness:** Meta's `INT4-Q4_K` and Unsloth's `UD-Q4_K_XL` are both **14.61 GiB** (1.16 GiB smaller than our `Q4_K_M` and 3.31 GiB smaller than our `v2-Q8attn-IQ4NL`) and are converted from Meta's **INT4 QAT** checkpoint (`meta-models/Muse-Glimmer-1.5-30B-INT4`), where every linear layer, `token_embd`, and `output` was trained in INT4 (group size 256). Because QAT updates weights during distillation, some of their KLD relative to the BF16 checkpoint reflects QAT weight drift rather than pure quantization error. Even on domain PPL alone (which does not depend on matching BF16 logits), our BF16-derived `Q4_K_M` (6.441) and `v2-Q8attn-IQ4NL` (6.460) beat both QAT files (6.495-6.500) on wikitext-2 test, at the cost of +1.16 to +3.31 GiB.
- **Same-size comparison:** Meta's and Unsloth's 14.61 GiB files differ by only 320 bytes (metadata) and are statistically indistinguishable on every metric.
- **No imatrix:** Neither of our quants used an imatrix (the dense 52 GiB BF16 would have taken >5 hours on CPU for 100 chunks, and Cascade-3 v2 showed the tensor-type mix drove the KLD gain). Adding an imatrix to `v2-Q8attn-IQ4NL` is untested.
- **Chosen file for GPU quality benchmarks:** `Muse-Glimmer-1.5-30B-v2-Q8attn-IQ4NL.gguf` (lowest mean/median/p99 KLD and highest same-top-token agreement; also fastest on `llama-bench` prefill and tied on decode — see [../muse-glimmer15-quality-20261219/](../muse-glimmer15-quality-20261219/)).

## Sources and credits

- **Base model (Meta Superintelligence Labs):** `meta-models/Muse-Glimmer-1.5-30B`, HF revision `4bc2b4050e6e7ea0d989131dbe55d7eb5b1a72aa` (Apache-2.0, 12 BF16 safetensors shards + `tokenizer.json`, 55.49 GiB total LFS). Architecture `MuseGlimmerForConditionalGeneration` (`muse_glimmer`), dense ~27.85B text params (29.6B with vision encoder, which is excluded from the text GGUF), 52 layers (39 sliding-window 2048 with `rope_theta=500000` + 13 global NoPE layers with `rope_theta=0`), hidden 6656 (26 x 256), intermediate 19968 (78 x 256), 32 Q heads / 2 KV heads of `head_dim=128`, gated attention (`attn_gate`), `final_logit_softcapping=20.0`, `max_position_embeddings=1048576`. All 13 LFS files matched the HF API sha256 ([logs/hf-sha-full-verify.txt](logs/hf-sha-full-verify.txt)). The 12 raw safetensors shards were removed after BF16 and Q4_K_M verified; config, tokenizer, chat template, and HF metadata remain in `~/models/muse-glimmer15/hf/`.
- **Meta official GGUF (credit: Meta Superintelligence Labs):** `meta-models/Muse-Glimmer-1.5-30B-GGUF`, rev `916bf4e6737f6e99751310a7d4c569f21da516aa`, file `Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf`, sha256 `ded20b3bb3e98b9872a53e6e4c59b4b2e4c77d793c9559ac5c534d415addeb91` (verified OK, [logs/official-sha-check.txt](logs/official-sha-check.txt)).
- **Unsloth official GGUF (credit: Unsloth AI):** `unsloth/Muse-Glimmer-1.5-30B-GGUF`, rev `ed6648bec6218743a833b54606b4ab8a6fce0d87`, file `Muse-Glimmer-1.5-30B-UD-Q4_K_XL.gguf`, sha256 `638bff03d01a73b9a6efb869f8044e629f42664e947d1fc41956cdc192d584fa` (verified OK, [logs/official-sha-check.txt](logs/official-sha-check.txt)).
- **llama.cpp:** commit `eb5ae105050a31583e95c668c851550d3dea066e` (2026-12-20 12:24 +0800, `llama : check draft devices for DFlash feature buffer access (#35226)`), cloned into `~/llama.cpp-muse`. Both CPU (`build/`) and CUDA sm_61 (`build-cuda/`, nvcc 12.9 + gcc-14, `-DGGML_CUDA_FA_QUANTS="f16-f16;bf16-bf16;q4_0-q4_0;q8_0-q8_0;q4_1-q4_1"`) builds from the same commit. Native support in `conversion/muse_glimmer.py`, `src/llama-model.cpp` (`LLM_ARCH_MUSE_GLIMMER`), and `common/parsers/muse-glimmer.cpp`.
- **Evaluation text:** `wikitext-2-raw/wiki.test.raw`, sha256 `173c87a53759e0201f33e0ccf978e510c2042d7f2cb78229d9a50d79b9e7dd08` ([logs/wiki-test-sha256.txt](logs/wiki-test-sha256.txt)), same copy as Cascade-3.

## Per-tensor type map (full dump: [logs/tensor-type-maps.txt](logs/tensor-type-maps.txt))

All four files have 731 tensors (313 F32 norms + 418 weight tensors). Because `hidden_size=6656` and `intermediate_size=19968` are both multiples of 256, K-quants fit every tensor cleanly without Cascade-3's 256-block fallback.

| tensor group (count) | Meta `INT4-Q4_K` & Unsloth `UD-Q4_K_XL` | Ours plain `Q4_K_M` | Ours `v2-Q8attn-IQ4NL` |
|---|---|---|---|
| `token_embd.weight` (1) | Q4_K | Q4_K | **Q8_0** |
| `output.weight` (1) | Q4_K | Q6_K | **Q8_0** |
| `attn_q / attn_k / attn_output / attn_gate` (208) | Q4_K | Q4_K | **Q8_0** |
| `attn_v` (52) | Q4_K | 26 Q6_K, 26 Q4_K | **Q8_0** |
| `ffn_down` (52) | Q4_K | 26 Q6_K, 26 Q4_K | **IQ4_NL** |
| `ffn_gate / ffn_up` (104) | Q4_K | Q4_K | **IQ4_NL** |
| norms (`attn_norm`, `ffn_norm`, `post_*_norm`, `attn_q/k_norm`, `output_norm`) (313) | F32 | F32 | F32 |

Totals: Meta/Unsloth `Q4_K:418 F32:313` (4.49 BPW); plain `Q4_K_M` `Q4_K:365 Q6_K:53 F32:313` (4.86 BPW); `v2-Q8attn-IQ4NL` `Q8_0:262 IQ4_NL:156 F32:313` (5.52 BPW).

## Outputs (sha256)

| file | size (bytes) | sha256 |
|---|---:|---|
| `Muse-Glimmer-1.5-30B-BF16.gguf` | 55,725,521,088 | `9248d59f31b95577cbb7d84a4503cad4bb56b6d017fdc574f984fe9ad2a441df` |
| `Muse-Glimmer-1.5-30B-Q4_K_M.gguf` | 16,935,315,776 | `20e3b754b16af336eb10fed4e868131638a1caaa1f3c9560a6025d0242f0ad8c` |
| `Muse-Glimmer-1.5-30B-v2-Q8attn-IQ4NL.gguf` | 19,246,235,712 | `647bc1d82d3bd94fb59be9b5518f0e8015fb39becc242e8e35788a49d6d05d8f` |
| `Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf` (Meta) | 15,686,273,440 | `ded20b3bb3e98b9872a53e6e4c59b4b2e4c77d793c9559ac5c534d415addeb91` |
| `Muse-Glimmer-1.5-30B-UD-Q4_K_XL.gguf` (Unsloth) | 15,686,273,120 | `638bff03d01a73b9a6efb869f8044e629f42664e947d1fc41956cdc192d584fa` |

## Commands and timings

```bash
# convert (fresh venv with torch 2.11.0+cpu, transformers 5.27.1): 494 s
nice -n 15 ionice -c3 venv/bin/python ~/llama.cpp-muse/convert_hf_to_gguf.py \
  ~/models/muse-glimmer15/hf --outtype bf16 --outfile Muse-Glimmer-1.5-30B-BF16.gguf

# plain Q4_K_M: 320 s
nice -n 15 ionice -c3 llama-quantize Muse-Glimmer-1.5-30B-BF16.gguf Muse-Glimmer-1.5-30B-Q4_K_M.gguf Q4_K_M 6

# custom v2 mix (q8_0 embd/out/attn, iq4_nl ffn): 213 s
TT="--token-embedding-type q8_0 --output-tensor-type q8_0 --tensor-type attn_(q|k|v|output|gate)=q8_0 --tensor-type ffn_(gate|up|down)=iq4_nl"
nice -n 15 ionice -c3 llama-quantize $TT Muse-Glimmer-1.5-30B-BF16.gguf Muse-Glimmer-1.5-30B-v2-Q8attn-IQ4NL.gguf IQ4_NL 6

# CPU BF16 base logits (40 chunks x 512, 6 threads, contended): 9,506 s (2 h 38 min)
nice -n 15 ionice -c3 llama-perplexity -m Muse-Glimmer-1.5-30B-BF16.gguf \
  -f wiki.test.raw -c 512 --chunks 40 -ngl 0 -t 6 --kl-divergence-base base40.kld

# CPU KLD parity anchor (Meta INT4-Q4_K, 6 threads): 1,846 s (30.8 min)
# GPU KLD sweep (all 4 quants, GGML_CUDA_DISABLE_FUSION=1, 2x 1080 Ti): 49-59 s each
```

CPU smoke test (`llama-cli -m Muse-Glimmer-1.5-30B-Q4_K_M.gguf -ngl 0 -t 6 -c 2048 -n 64 --temp 0 -st -p "Explain in two sentences why the sky is blue."`): template applied cleanly, opened `[Start thinking]` and reasoned coherently about the two-sentence constraint (prompt 11.1 t/s, gen 1.9 t/s, contended; [logs/smoke-q4km.log](logs/smoke-q4km.log)).

## What failed / caveats

- **First conversion attempt failed in the Cascade-3 venv (`transformers 4.57.6`):** `ValueError: Tokenizer class TokenizersBackend does not exist` and `AttributeError: 'list' object has no attribute 'keys'` on `extra_special_tokens` (Muse Glimmer 1.5 uses the `transformers` 5.x tokenizer config schema). Solved by creating an isolated `~/models/muse-glimmer15/venv` with `transformers 5.27.1` (`convert-bf16.log` overwritten by the succeeding run; failure recorded here).
- **CUDA link step initially failed** on `undefined reference to cudaFuncSetAttribute@libcudart.so.12` (see `logs/build-cuda.log` and `logs/build-cuda-fix.log`); reconfiguring with `-Wl,-rpath-link,/home/dino/cuda-12.9/lib64` for exe + shared linker flags (logged in `logs/build-cuda-fix2.log`) resolved the link cleanly for `llama-server`, `llama-cli`, `llama-perplexity`, and `llama-bench`.
- **First GPU KLD run aborted (exit 134):** `CUDA error: too many resources requested for launch` in `ggml_cuda_op_rms_norm_fused` on Pascal `sm_61` ([logs/kld-gpu-fusion-crash.log](logs/kld-gpu-fusion-crash.log)). Setting `GGML_CUDA_DISABLE_FUSION=1` resolved it cleanly across every GPU run.
- **CPU-to-GPU handoff for KLD:** Only Meta's `INT4-Q4_K` completed on CPU alongside the CPU BF16 base; Unsloth's `UD-Q4_K_XL` and our two quants were evaluated on GPU against the same CPU `base40.kld` (with Meta's file run on both CPU and GPU to verify parity within ~1 SE) so the GPU quality benchmark could finish before the 04:30 PT production restore deadline.

## Files

- [logs/](logs/): `hf-sha-full-verify.txt`, `official-sha-check.txt`, `*-sha256.txt`, `tensor-type-maps.txt`, `quant-*-dryrun.log`, `smoke-q4km.log`, `kld-base-bf16.log`, `kld-cpu-meta-INT4-Q4_K.log`, `kld-gpu-*.log`, `kld-gpu-fusion-crash.log`, `*.secs`.
- [scripts/](scripts/): `dl-hf.sh`, `stage1b.sh`, `kld-pipeline.sh`, `kld-gpu.sh`, `build-cuda.sh`.
