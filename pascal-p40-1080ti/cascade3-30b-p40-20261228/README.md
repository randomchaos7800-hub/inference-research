# Cascade 3 30B (Pascal Q4_1 GGUF) on one Tesla P40, 2026-12-28

**Question:** how does Beer-Gut-Boomer's Pascal conversion of Nemotron Cascade 3 30B, a coding-focused model, run on a P40?

**Short answer: 74 tok/s on plain llama.cpp, with all the basic checks right. It passed 11 of our 20 coding attempts.** Four of the nine misses ran out of the 6,000 tokens we allowed.

| P40 alone, 32K context | Cascade 3 30B Q4_1 | Nemotron 3.5 Lightning 30B Q4_1 |
|---|--:|--:|
| Replies, median of 5 x 256 tokens | 73.8 tok/s | 90.7 tok/s |
| 4K prompt | 1,326 tok/s | 1,317 tok/s |
| 16K prompt | 1,201 tok/s | 1,194 tok/s |
| Known-answer questions | 5 of 5 | 5 of 5 |
| Passphrase hidden in the prompt | found, both lengths | found, both lengths |
| Card memory used | 19,962 MiB | 19,340 MiB |
| Peak temperature | 52 C | 54 C |
| Peak power | 214 W | 215 W |

Both models have the same design. **The likely reason for the speed gap is how the files are packed:** Cascade keeps 118 tensors at 8 bits, among them the Mamba, attention and shared expert layers, and Lightning keeps 2. Those layers are read for every token. We have not tested that directly.

## Coding
Five small Python tasks. We ran the code each model wrote against fixed tests, so "passed" means it worked.

| | Cascade 3 | Lightning |
|---|--:|--:|
| Temperature 0, no thinking | 3 of 5 | 3 of 5 |
| Temperature 0, thinking | 2 of 5 | 3 of 5 |
| Temperature 1.0, top_p 0.95, thinking, two tries each | 6 of 10 | 8 of 10 |
| **All attempts** | **11 of 20** | **14 of 20** |
| Ran out of 6,000 tokens (counted as misses) | 4 | 4 |

- **Too small to rank the models.** It shows what kind of mistakes to expect.
- **Cascade's five wrong answers:** three merged the ranges correctly but changed the input list, which the task forbids. One calculator called itself forever, and one failed on spaces, as in `1 + 2`.
- **Loops:** at temperature 0, one answer repeated the same line until it hit the limit. At NVIDIA's settings, one kept switching between two solutions and never answered. The other two were still thinking.
- **Our limit was low.** The model page suggests a thinking budget of 32,768 tokens. With more room some of those answers might have finished.
- This file has calibration only. The model page describes a further trained version, which was not in the repository when we tested.

## Setup
- File: [`cascade-3-30b-a3b-PF-imatrix-only-Q4_1.gguf`](https://huggingface.co/Beer-Gut-Boomer/Cascade-3-30B-A3B-Pascal-sm61-GGUF), 20.73 GB, SHA-256 `e70766fad2fc945e...`, matches Hugging Face. The Q8_0 file (33.59 GB) does not fit on one P40.
- Tesla P40 24 GB, PCIe Gen3 x16, nvdriver v3.6.3a test build with 580.178.04 userspace. Threadripper 1920X, 64 GB DDR4-2666.
- llama.cpp `126f6a93c`, built for sm_61 with CUDA 12.9 and `GGML_CUDA_FORCE_MMQ=ON`. Flags: `-ngl 99 -fa on -c 32768 -np 1 -b 2048 -ub 512 -t 8`. Strata has no engine for this design that we could find.
- A second model was loaded and idle on another card. It answered a request during each Lightning run, and our script paused the test for it. One Lightning reply reads 36.5 tok/s for that reason, and the median is not affected.

## Limits
- One speed run per model. NVIDIA's own driver was not tested.
- With temperature 1.0 both models ran about 8 to 9% slower than at temperature 0 (68 and 83 tok/s in the coding tasks).
- The core clock stayed at 1531 MHz in the speed run and there were no GPU errors (Xid).

## Files
`harness/code_q.json` has the questions and `harness/code_test.py` the tests. `runs/*/result.json` has every answer, `runs/*/code_results.json` the scores, `runs/*/gpu.csv` one sensor reading a second.
