# Qwen4 35B, same file and same prompts: Tesla P40 and a Mac Studio M5 Max

One used Tesla P40 (2016) against any Mac that can hold a 33 GB file. Same model file, same prompts, same settings, plain llama.cpp on both.

| Qwen4 35B A3B, Q4_K_M | Tesla P40 24 GB | Mac Studio M5 Max, 128 GB | Mac against P40 |
|---|--:|--:|--:|
| Replies | **46 tok/s** | **86.5 tok/s** | 1.9x |
| Reading a 4K prompt (4,551 tokens) | 977 tok/s | 1,919 tok/s | 2.0x |
| Reading a 16K prompt (16,347 tokens) | 825 tok/s | 2,014 tok/s | 2.4x |
| Memory used on the card | 21.1 GB (21,072 MiB), plus an 11.5 GB table in system memory | not reported | |
| Hottest / most power | 46 C / 184 W | not measured | |

**Mac numbers (added 2026-12-29):** run and published by [@HormoneForge](https://x.com/HormoneForge/status/2137927289363132430), 40-core GPU, llama.cpp 1.2.0. We copied them from the chart in that post and have not seen the results file. Both machines found both passphrases. The chart's power figure for the Mac is an estimate from someone else's test, so we leave it out.

P40: two runs, each from a fresh start: 45.1 and 46.2 tok/s. The answers were word for word the same.

## Run it on the Mac
You need a recent llama.cpp (`brew install llama.cpp`), Python 3, and about 33 GB of free disk space.

**1. Start the server.** The first start downloads the model.

```sh
llama-server -hf ggml-org/Qwen4-35B-A3B-GGUF:Q4_K_M --no-mmproj -ngl 99 -fa on -c 32768 -np 1 -b 2048 -ub 512 --jinja --port 8080
```

**2. In a second terminal,** with [`mac_bench.py`](mac_bench.py) from this folder:

```sh
python3 mac_bench.py --name "Mac Studio 128GB"
```

It takes about a minute on the P40. It prints the numbers and saves `results-<name>.json`. **Nothing is uploaded.** The script talks only to the server on your own machine, and it is short enough to read first. Close other models before the run.

To compare, send the printed lines or the JSON file, plus the chip name (for example M2 Ultra) and memory size.

## What it measures
- **Replies:** five questions, 256 tokens each, and we take the median. "Explain how a bicycle stays upright.", "Describe how bread rises.", "Explain why the sky is blue.", "Describe how a refrigerator works." and "Explain how tides happen.", each followed by "Write several paragraphs."
- **Prompts:** a long list of shelves with one passphrase hidden in the middle. The model has to find it, which shows it really read the text. It did, both times and at both lengths.
- Temperature 0, thinking off, no draft model, and no reuse of an earlier prompt.

## The exact file
[`ggml-org/Qwen4-35B-A3B-GGUF`](https://huggingface.co/ggml-org/Qwen4-35B-A3B-GGUF) at revision `3491e7cd686ae33d406931faf76db98fc6cb9c06`, 32.9 GB in three parts:

| File | SHA-256 |
|---|---|
| `Qwen4-35B-A3B-Q4_K_M-00001-of-00003.gguf` | `3541f3a49fa532033534566924d059f408365636fb0bb7e43743e3a1868e972c` |
| `Qwen4-35B-A3B-Q4_K_M-00002-of-00003.gguf` | `5adee87dac6970b651dae0221d822f8ffbe99f3dbd49b9f654c750ae091a0634` |
| `Qwen4-35B-A3B-Q4_K_M-00003-of-00003.gguf` | `70d8ede707bb6c36bdd91c3d728b76378e61a991177cdcc7b65bee70dde5f5e7` |

## Our side
- Tesla P40 24 GB, PCIe Gen3 x16, nvdriver v3.6.3a test build with 580.178.04 userspace. Threadripper 1920X, 64 GB DDR4-2666, openSUSE.
- llama.cpp `126f6a93c` (b748), built for sm_61 with CUDA 12.9 and `GGML_CUDA_FORCE_MMQ=ON`. Same flags as above, plus `-t 8`.
- Another model was loaded but idle on a second card.

## Limits
- One quant, short answers, one user at a time. This is a speed test, not a quality test.
- A different llama.cpp version on the Mac can change the numbers a little. The script records the version.
- We have no Mac, so the Mac side is @HormoneForge's own run. The script is the same one we ran on the P40.
- The llama.cpp versions differ: 1.2.0 on the Mac, `126f6a93c` on the P40.
