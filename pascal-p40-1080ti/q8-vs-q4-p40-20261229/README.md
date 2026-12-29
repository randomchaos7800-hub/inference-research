# Is Q8 faster than Q4 on a Tesla P40? Two models, llama.cpp, 2026-12-29

**Question.** [@OrganicHuman2](https://x.com/OrganicHuman2/status/2137749449807913008) says a Q8 weight takes fewer clock cycles to unpack than a Q4 weight on Pascal cards, so Q8 is "actually faster than Q4". Later the same evening they put it more carefully: ["Q8 should be nearly as fast Q4_1"](https://x.com/OrganicHuman2/status/2137760562897408422). We tested their own model files.

**Short answer: the claim holds for reading prompts and not for writing replies.**
- **Reading prompts, Q8 is faster:** 8 to 15% faster, on both models.
- **Writing replies, Q8 is slower:** 30 to 33% slower, on both models. The Q8 file is about 1.8 times as big, and the card has to read all of it for every word.

## Speed
| | Q4_K_M | Q8_0 | Q8 against Q4 |
|---|--:|--:|--:|
| **Qwen3-8B**, file size | 4.94 GB | 8.71 GB | 1.76x |
| Replies | **48.8 tok/s** | 32.8 tok/s | -33% |
| 4K prompt (4,299 tokens) | 807, 810 tok/s | **912, 912 tok/s** | +13% |
| 16K prompt (15,495 tokens) | 516, 516 tok/s | **555, 555 tok/s** | +8% |
| **Gemma 4 12B**, file size | 6.98 GB | 12.67 GB | 1.82x |
| Replies | **29.6 tok/s** | 20.7 tok/s | -30% |
| 4K prompt (4,301 tokens) | 488, 485 tok/s | **557, 560 tok/s** | +15% |
| 16K prompt (15,497 tokens) | 381 tok/s (one run, see below) | **426, 427 tok/s** | +12% |

Replies are the median of five 128-token answers, and both runs of each file gave the same median within 0.01 tok/s. Order for each model: Q4, Q8, Q8, Q4, each from a fresh start. All five easy questions were answered correctly by every file, and every hidden passphrase was found.

**One reading left out:** Gemma Q4's first 16K run gave 293 tok/s. Our script paused it for 13 seconds in the middle, because the other card was answering someone. The log is in `runs/gem12b-q4-a-0832/prod.txt`.

## Accuracy
Perplexity on wikitext-2 (raw, test part), the first 60 blocks of 512 tokens. Lower is better. The last two columns compare Q4 with Q8 directly on the same text.

| | Q8_0 | Q4_K_M | Same first choice for the next word | KL divergence |
|---|--:|--:|--:|--:|
| Qwen3-8B | 9.78 ± 0.24 | 9.93 ± 0.25 | 92.8% | 0.031 |
| Gemma 4 12B | 543 ± 25 | 580 ± 26 | 65.8% | 0.975 |

- **Qwen3-8B:** Q4 is about 1.5% worse. That is a small loss.
- **Gemma 4 12B: don't read much into this row.** This model is tuned for chat and does very badly on plain text, in both files. The two files do disagree far more than Qwen's, but we can't say from this what it means for normal chat.

## Reading it
- Multiply reply speed by file size and you get the memory traffic: about 241 GB/s for Qwen Q4 and 286 for Q8, against roughly 346 GB/s the card can do on paper. Q8 does use the memory better, which fits the idea that it needs less work per weight. It isn't enough to make up for the bigger file.
- We did not measure clock cycles, so this neither proves nor disproves the 1, 2 and 9 cycle figures.
- **If both fit, Q4 gives faster chat. Q8 gives faster prompt reading and slightly better text.**

## Limits
- The question was about Q4_1. These files are Q4_K_M, which is packed differently, so the question about Q4_1's accuracy is still open.
- The "Q4_K_M" files are not all Q4: the word tables are Q6_K (1.02 GB of Qwen's 4.94, 0.83 of Gemma's 6.98). The Q8 files are Q8_0 throughout, apart from tiny F32 parts.
- Dense models that fit on one card only, no mixture-of-experts. Their Nemotron Lightning Q8_0 is 33.6 GB and doesn't fit.
- One text for accuracy, 60 blocks. One user at a time.

## Setup
- Tesla P40 24 GB, PCIe Gen3 x16, ECC off, 1531 MHz core and 3615 MHz memory throughout, 56 C at most. nvdriver v3.6.8 test build with 580.178.04 userspace. Threadripper 1920X, 64 GB DDR4-2666, openSUSE. Another model was running on a second card.
- llama.cpp built for sm_61 with CUDA 12.9, all layers on the card, flash attention on, 32K context, temperature 0. The exact command is in each `result.json`.
- Files, SHA-256:
  - `qwen3-8b-PF-Q4_K_M.gguf` `1651ad828dd68ffc5436e87a1d7bff9725cb4a9f065134384e0dc4f9166bb25c`
  - `qwen3-8b-PF-Q8_0.gguf` `a59ab04517c615135ea3cc1b03bcfc660e5c34d0d51be7073c11ee860467fa2a`
  - `gemma4_12b-pascal-Q4_K_M.gguf` `e4c390a0d73f7ea0f8641d56665dee7a8255ccb4384aaf1293822fcb82eeb9b7`
  - `gemma4_12b-pascal_q8_0.gguf` `1ce9938778e3f5fa6e0c2d9e899ca2b24104bcb7476d19e45a872df8d75efcad`
- Scripts in `harness/`, speed logs in `runs/`, perplexity logs in `ppl/`.
