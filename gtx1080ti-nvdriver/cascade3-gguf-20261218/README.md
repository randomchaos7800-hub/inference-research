# Nemotron-Labs-Cascade-3-30B-A3B: our own GGUF (CPU-only build on the bench)

2026-12-18. No GGUF of this model was published when we made this one. Everything ran on the bench (`cha0tikbench`), CPU only: no GPU, no production Qwen4, no `qwen4-play`, no Strata. Nothing was uploaded; the GGUF files stay on the bench.

## Sources
- Model: `nvidia/Nemotron-Labs-Cascade-3-30B-A3B`, HF revision `69f8b672dd1512d2c3025183798d2276ef400c52` (arch `NemotronHForCausalLM`, 13 BF16 safetensors shards, 59 GB, license OpenMDW 1.1).
- All 13 shards matched the sha256 that the HF API reports (`hf-sha256.txt`).
- llama.cpp: fresh shallow clone of ggml-org/llama.cpp master into `~/llama.cpp-cascade3`, commit `79513e8fbb9d1d668b5d5f085789576aa077b061` (2026-12-19 10:58 +0800). CPU build (`-DGGML_CUDA=OFF -DGGML_NATIVE=ON`). The older checkouts on the bench were left alone.
- Converter: `NemotronHForCausalLM` is handled by `conversion/nemotron.py` (`NemotronHModel`). The converter is a package now; `convert_hf_to_gguf.py` is a 345-line stub, so grepping it for the arch finds nothing.

## config.json diff vs nvidia/Nemotron-Cascade-2-30B-A3B
Architecture fields are identical (52 layers, same `hybrid_override_pattern`, 128 routed experts, 6 per token, hidden 2688, etc.). Differences:
- `max_position_embeddings`: 262144 -> 1048576
- `dtype`: Cascade-3 adds `"dtype": "float32"` (while `torch_dtype` is `bfloat16`). The shards are BF16 regardless.
- `mamba_ssm_cache_dtype: "float32"`: in Cascade-2, absent in Cascade-3
- `transformers_version`: 4.55.4 -> 4.56.1

No new fields. The converter ran without errors or warnings.

## Commands
```
# download: resumable curl of every file at the pinned revision, nice/ionice (37 min, ~20 MB/s)
curl -sSL -C - --fail -o $f https://huggingface.co/nvidia/Nemotron-Labs-Cascade-3-30B-A3B/resolve/69f8b672.../$f

# build
cmake -B build -DGGML_CUDA=OFF -DGGML_NATIVE=ON -DCMAKE_BUILD_TYPE=Release
cmake --build build -j6 --target llama-quantize llama-cli llama-server llama-perplexity

# convert (venv with torch 2.11.0+cpu, deps from requirements-convert_hf_to_gguf.txt): ~6 min
python convert_hf_to_gguf.py ~/models/cascade3/hf --outtype bf16 --outfile Nemotron-Labs-Cascade-3-30B-A3B-BF16.gguf

# quantize: 90 s
llama-quantize Nemotron-Labs-Cascade-3-30B-A3B-BF16.gguf Nemotron-Labs-Cascade-3-30B-A3B-Q4_K_M.gguf Q4_K_M 8

# smoke test
llama-cli -m ...Q4_K_M.gguf -ngl 0 -t 8 -c 2048 -n 64 --temp 0 -st --reasoning-format none -p "Explain in two sentences why the sky is blue."

# perplexity (wikitext-2-raw test, ggml-org/ci copy, sha256 173c87a5...9dd08)
llama-perplexity -m <gguf> -f wiki.test.raw -c 512 --chunks 20 -ngl 0 -t 8
```

## Outputs (sha256)
| file | size | sha256 |
|---|---|---|
| Nemotron-Labs-Cascade-3-30B-A3B-BF16.gguf | 63,181,505,088 B (58.8 GiB) | `9db4db8f013597c9b3fdff6ce0bb70e3a6abfce64e30c9f8a8cb5929d453e4ab` |
| Nemotron-Labs-Cascade-3-30B-A3B-Q4_K_M.gguf | 24,515,137,440 B (22.8 GiB) | `f09ea280ea0b8e9dfa3183ee36c4d192d531bff218c2e46f2c06b663e41b7b96` |

Both are in `~/models/cascade3/` on the bench. The raw HF safetensors were deleted after the Q4 verified (config, tokenizer and chat template remain in `hf/`).

## Q4_K_M is 22.8 GiB, not the ~18 GB expected
134 of 401 tensors fell back to a bigger type, because their row length is not a multiple of 256: 2688 (hidden size) and 1856 (expert intermediate size). 110 tensors went to q5_0 (including `token_embd`, `ssm_in`) and 24 went to q8_0 (the `ffn_down_exps` that Q4_K_M would have made q6_K). Result: 6.21 bits per weight overall. This is a shape property of the Nemotron-H family, not a conversion fault.

## Smoke test (CPU, 8 threads, `-ngl 0`)
Prompt: `Explain in two sentences why the sky is blue.` The chat template was applied through the model's jinja template, and the reply opens with `<think>`. Output, cut at 64 tokens (`smoke-raw.txt`):
```
<think>The user wants an explanation of why the sky is blue in exactly two sentences. This is a straightforward scientific explanation involving Rayleigh scattering. I need to be concise and accurate.

Key points to include:
- Sunlight contains all colors of the spectrum
- Shorter wavelengths (blue/violet) scatter more easily when hitting
```
Speed (contended: the production Qwen4 server was running on the same CPU): prompt 28.7 t/s, generation 10.8 t/s.

## Perplexity (wikitext-2 test, 20 chunks x 512 ctx, CPU)
| quant | PPL |
|---|---|
| BF16 | 9.8703 +/- 0.39744 |
| Q4_K_M | 9.9653 +/- 0.39133 |

Q4_K_M is +0.095 PPL (about +1%) over BF16. That is well inside the error bars, and a small sample. It is a sanity check, not a quality benchmark.

## What didn't work
- `llama-cli -no-cnv` is not a valid flag in this build. Single-turn is `-st`.
- The wikitext data was not on the box. Fetched `wikitext-2-raw-v1.zip` from the ggml-org/ci dataset.
- Not tested: GPU runs, long context, tool calls, the reasoning parser (`scripts/nano_v3_reasoning_parser.py` in the HF repo), and the MTP tensors path (no MTP tensors were reported).

## Time
Download ~37 min, build ~7 min, convert ~6 min, quantize 90 s, smoke test 54 s, perplexity ~3.5 min (Q4) + ~29 min (BF16). About 1 h 40 min wall clock including waits.
