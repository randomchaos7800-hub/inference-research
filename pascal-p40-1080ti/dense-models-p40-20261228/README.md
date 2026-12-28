# Dense models on one Tesla P40, 2026-12-28

**Question:** what does a P40 do with a dense model, where nearly all the weights are read for every token?

**Short answer: 16 tok/s on Qwen3.8-27B and 13 on Gemma 4 31B, both Q4_K_M. Drafting takes the 27B to 27.5. The larger Q6_K file of the 27B also fits, at 11.6, or 21.4 with drafting.** Every answer was right.

| | Qwen3.8-27B Q4_K_M | Same, MTP drafting | Qwen3.8-27B Q6_K | Same, MTP drafting | Gemma 4 31B Q4_K_M |
|---|--:|--:|--:|--:|--:|
| Replies, median of 5 x 256 tokens | 16.1 tok/s | 27.5 tok/s | 11.6 tok/s | 21.4 tok/s | 12.9 tok/s |
| Rough ceiling without drafting | 21.6 tok/s | n/a | 15.3 tok/s | n/a | 19.7 tok/s |
| Share of that ceiling | 74% | n/a | 76% | n/a | 66% |
| 4K prompt | 277 tok/s | 272 tok/s | 246 tok/s | 241 tok/s | 188 tok/s |
| 16K prompt | 243 tok/s | 237 tok/s | 219 tok/s | 213 tok/s | 149 tok/s |
| Known-answer questions | 5 of 5 | 5 of 5 | 5 of 5 | 5 of 5 | 5 of 5 |
| Passphrase hidden in the prompt | found, both lengths | found, both lengths | found, both lengths | found, both lengths | found, both lengths |
| Card memory used, 32K context | 16,570 MiB | 16,984 MiB | 22,852 MiB | 23,370 MiB | 20,906 MiB |
| Peak temperature | 57 C | 60 C | 62 C | 63 C | 57 C |
| Power under load, average / peak | 190 / 206 W | 206 / 232 W | 195 / 229 W | 206 / 230 W | 179 / 203 W |

**The ceiling** is the card's 347 GB/s memory bandwidth divided by the file size (16.04, 22.74 and 17.65 GB). It is a rough figure: the file also holds a few parts that are not read for every token.

## Reading it
- **Drafting gains 71% on Q4_K_M and 84% on Q6_K.** Both 27B files have their own draft layer (MTP). With up to 2 drafted tokens per step, 63 to 75% of the drafts in the timed replies were accepted. Drafting can pass the ceiling because one read of the weights can yield more than one token.
- **The text is not identical with drafting on.** Four of the five timed replies differ from the plain run on Q4_K_M, and two of the five on Q6_K. The answers to the five questions and both long prompts are the same word for word. We did not look into the cause.
- **Mixture-of-experts models are much faster on this card,** because they read only part of their weights per token: [Nemotron 3.5 Lightning 30B](../nemotron-lightning-30b-p40-20261228/) does 91 tok/s in a larger file.
- **Q6_K costs about a quarter of the speed** against Q4_K_M. It leaves about 700 MiB of the card free at a 32K context with drafting on, so a much longer context would not fit without other changes.
- **None of these files fit on one 1080 Ti (11 GB),** so there is no one-card comparison. Our [two-card test](../../gtx1080ti-nvdriver/twocard-27b-speed-20261207/) ran Qwen3.8-27B Q4_0 split by layers at 17.2 tok/s. That was a different file and an older llama.cpp.
- The five questions check that the model works. They are not a quality test.

## Setup
- [`qwen38_27b-pascal-Q4_K_M.gguf`](https://huggingface.co/Beer-Gut-Boomer/Qwen3.8-27B-Pascal-GP102-GGUF), 16.04 GB, SHA-256 `fe220bd4a49a3855...`, and [`gemma4_31b-pascal-Q4_K_M.gguf`](https://huggingface.co/Beer-Gut-Boomer/Gemma-4-31B-it-Pascal-sm61-GGUF), 17.65 GB, `888f04c7dbe51faf...`. `qwen38_27b-pascal-Q6_K.gguf` from the first repository, 22.74 GB, `f0542338afc5c06f...`. All match Hugging Face.
- Tesla P40 24 GB, PCIe Gen3 x16, nvdriver v3.6.1 test build with 580.178.04 userspace. Threadripper 1920X, 64 GB DDR4-2666.
- llama.cpp `126f6a93c`, built for sm_61 with CUDA 12.9 and `GGML_CUDA_FORCE_MMQ=ON`. Flags: `-ngl 99 -fa on -c 32768 -np 1 -b 2048 -ub 512 -t 8`. Drafting adds `--spec-type draft-mtp --spec-draft-n-max 2`. Greedy. Thinking off, except in one question.
- Strata was not used: its engine for a dense 27B needs at least two cards, and we found none for Gemma 4.
- A second model was loaded and idle on another card.

## Limits
- One run each. NVIDIA's own driver was not tested with these models.
- Other draft depths were not tried.
- The core clock stayed at 1531 MHz, no reading was above 250 W, and there were no GPU errors (Xid).

## Files
`harness/` has the scripts. `runs/*/result.json` has every answer and speed, `runs/*/gpu.csv` has one sensor reading a second.
