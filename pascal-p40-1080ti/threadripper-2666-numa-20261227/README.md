# Threadripper 1920X, DDR4-2666 with NUMA on, GTX 1080 Ti reruns, 2026-12-27

**Question:** we raised the RAM from 2133 to 2666 MT/s and made the two CPU dies visible to Linux (NUMA on). What changed against [last night](../threadripper-20261226/)?

**Short answer**
- **Models that mostly fit the card: no clear change.**
- **NemoChonk 95B Ultra, which keeps 42 GB in RAM, got slower:** 45.6 and 42.2 tok/s, against 47.4 and 47.3. Its prompts did not change.
- **Pinning it to the die next to the card made it worse:** 38.2 and 37.9 tok/s.

RAM speed and NUMA changed together, so we cannot say how much each did.

## NemoChonk 95B Ultra on one card (41, x16, die 1)
Production off. Same build, flags and card as the 47.4 run. Five replies of 128 tokens, then a 4,802 token prompt.

| Order | Cores | Replies, median tok/s | 4.8K prompt tok/s | Reply after it | Engine memory, die 0 / die 1 |
|---|---|--:|--:|--:|---|
| last night | all, NUMA off, 2133 | 47.4, 47.3 | 468, 467 | 41.7, 41.6 | one pool |
| 1 | all | 45.6 | 462 | 38.0 | 51% / 49% |
| 2 | die 1 only (6 cores, 12 threads) | 38.2 | 464 | 30.7 | 63% / 37% |
| 3 | die 1 only | 37.9 | 465 | 27.5 | 62% / 38% |
| 4 | all | 42.2 | 468 | 35.3 | 69% / 31% |

- Every run gave word for word the same replies as last night, and found the passphrase.
- The model needs more RAM than one die has (32 GB), so it always spans both. The run with an even split was the fastest of the four. That fits uneven memory being the problem, but four runs do not prove it.
- Pinning also halves the physical cores. We did not separate that from memory placement.
- Not tested yet: spreading the memory evenly over both dies in software.

## One card, production loaded and idle on another
| | 2133, NUMA off | 2666, NUMA on |
|---|--:|--:|
| Qwen4 UD-IQ4_NL, MTP on | 69.7 | 70.6 |
| Qwen4 UD-IQ4_NL, MTP off | 57.8 | 59.1 |
| Qwen4 GSQ-RCO-IQ3_XXS, MTP on | 76.3 | 61.0, 70.7, 77.5 (three runs) |
| Muse-Glimmer 1.5 30B IQ2_XS | 12.6 | 12.7 |
| NemoChonk Compact, defaults | 31.9 | 32.7 |
| NemoChonk Compact, `NCX_TRUNK_DP=1 NCX_EXP_I8=2` | 46.6 | 46.6 |

Prompts: Qwen4 IQ4_NL 940 (4K), 977 (16K) and 950 (32K) tok/s, against 930, 974 and 947. NemoChonk Compact 16K: 272 default and 298 tuned, against 295 and 297.

IQ3_XXS varies a lot between runs. In the first one, three replies were slow (57 to 61) and two normal (73 to 74). We do not know why.

## Limits and failures
- One run each unless listed. Differences of a few percent are within noise.
- An earlier attempt at this set ran beside a driver build and was thrown out. It is not included.
- Not rerun yet: memory bandwidth, two Qwen4 servers, one Qwen4 over two cards.

Kernel driver: nvdriver v3.3.5 (test build), 580.178.04 userspace. `runs/ultra/*-placement.txt` shows the cores and memory per die. GPU IDs and addresses were removed.
