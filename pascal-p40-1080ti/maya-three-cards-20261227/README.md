# NemoChonk 95B on a Tesla P40 and two GTX 1080 Tis with Project Maya, 2026-12-27

**Question:** can one 95B model run across a P40 and two 1080 Tis, and are the answers right? [Maya #1955](https://github.com/mw00/project-maya/issues/1955) reports gibberish on three P40s, and a hang on one.

**Short answer: yes, and every answer was right.** 20 of 20 across four setups, including the three-way tensor-parallel mode from that report. The P40 alone also starts and answers.

| Setup | Correct | Replies, tok/s | 4.8K prompt, tok/s |
|---|--:|--:|--:|
| Three cards, layer split, no drafting | 5 of 5 | 13 to 14 | 88 |
| Three cards, layer split, drafting on | 5 of 5 | 17 to 20 | 84 |
| Three cards, tensor parallel (TP=3, 25/50/25%), no drafting | 5 of 5 | 10 to 11 | 99 |
| P40 alone, no drafting | 5 of 5 | 6 | 66 |

**These are not P40 speeds.** The open driver still leaves the P40's memory at 405 MHz instead of 3615 ([details](../p40-nvdriver-vs-stock-20261227/)), and it holds up to half the model here.

## Setup
- Tesla P40 24 GB and two GTX 1080 Ti 11 GB (all sm_61), Threadripper 1920X, 64 GB DDR4-2666, NUMA on. Kernel driver nvdriver v3.3.5 (test build).
- Project Maya v1.2.44 (`ccad2815`) with our one-line Pascal build fix ([details](../../gtx1080ti-nvdriver/project-maya-20261227/)). Model: NemoChonk-Nano-95B-A7B Maya-S (IQ2_M, 38.6 GB), 32K context.
- Card-to-card transfers off: `MAYA_NC_AR_P2P=0 MAYA_NC_PIPE_P2P=0`. Modes: `MAYA_NC_TP=0` or `1`.
- Five questions at temperature 0: a capital city, a multiplication, a prime number function, a five paragraph explanation, and a passphrase hidden in a 4.8K prompt.

## Limits and failures
- One run per setup. The code and explanation answers were checked only for a key word and for readable text. The code was not executed.
- The report used Maya v1.2.33, larger model versions and three P40s. Several multi-card fixes came after that version. We did not test the old version, so we cannot say which change matters.
- The first P40-alone start failed because our script asked for a card number Maya could not see. It was repeated with only the P40 visible.
- With the P40 alone, 6,355 of 14,336 experts were in system RAM.
