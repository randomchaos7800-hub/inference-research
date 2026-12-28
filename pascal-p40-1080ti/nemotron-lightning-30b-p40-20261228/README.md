# Nemotron 3.5 Lightning 30B (Pascal Q4_1 GGUF) on one Tesla P40, 2026-12-28

**Question:** does Beer-Gut-Boomer's Pascal conversion of Nemotron 3.5 Lightning 30B run on standard llama.cpp on a P40, and how fast?

**Short answer: yes, at about 90 tok/s.** All answers were right. It used 18.9 of the card's 24 GiB at a 32K context.

| | llama.cpp `a105b19` (12-05) | llama.cpp `126f6a93c` (12-28) |
|---|--:|--:|
| Replies, median of 5 x 256 tokens | 90.1 tok/s | 90.8 tok/s |
| 4,307-token prompt | 1,223 tok/s | 1,294 tok/s |
| 15,503-token prompt | 1,107 tok/s | 1,191 tok/s |
| Known-answer questions | 5 of 5 | 5 of 5 |
| Passphrase hidden in the prompt | found, both lengths | found, both lengths |
| Card memory used | not recorded | 19,340 MiB |
| Peak temperature | 46 C | 46 C |
| Power under load, average / peak | 173 / 209 W | 180 / 219 W |

Both builds gave the same text, word for word.

## Reading it
- The model page says in one place that the model will crash on standard llama.cpp, and in another that it is a standard GGUF. It did not crash on either build here.
- The five questions are a check that the model works, not a quality test.

## Setup
- File: [`nemotron-3.5-lightning-30b-a3b-PF-Q4_1.gguf`](https://huggingface.co/Beer-Gut-Boomer/Nemotron-3.5-Lightning-30B-A3B-Pascal-sm61-GGUF), 20.92 GB, SHA-256 `3683fc094a8ceae2...`, matches Hugging Face. The file size printed in one table of the model page (31.15 GiB) is not the real one.
- Tesla P40 24 GB, PCIe Gen3 x16, nvdriver v3.4 test build with 580.178.04 userspace. Threadripper 1920X, 64 GB DDR4-2666.
- llama.cpp built for sm_61 with CUDA 12.9 and `GGML_CUDA_FORCE_MMQ=ON`. Flags: `-ngl 99 -fa on -c 32768 -np 1 -b 2048 -ub 512 -t 8`. Greedy. Thinking off, except in one question.
- A second model was loaded and idle on another card.

## Limits
- One run per build. NVIDIA's own driver was not tested with this model.
- The core clock stayed at 1531 MHz and there were no GPU errors (Xid).

## Files
`harness/` has the scripts and the build recipe. `runs/*/result.json` has every answer and speed, `runs/*/gpu.csv` has one sensor reading a second.
