# Chinook v0.9.3 vs v0.9.2, Inkling-2-Mini on 2x GTX 1080 Ti (sm_61), 2026-12-10

Context: Chinook issue #3 (github.com/danexpo/chinook), rerun after the v0.9.3 notes.

## Setup
- v0.9.3 = tag `v0.9.3` (13efd75), built fresh in `build-chinook-cuda-093` with the same cmake line as 092 (CUDA 12.9, arch 61, gcc-14). `fnfl-adaptive-test`: 1666 pass, 0 fail. `fnfl-safety state-blob-test`: PASS, 0 failures. v0.9.2 = the existing `build-chinook-cuda-092` binary, unchanged.
- Model: Inkling-2-Mini-UD-IQ4_XS.gguf, dspark Q8_0 sibling auto-discovered (plan line `md=...dspark-Inkling-2-Mini-Q8_0.gguf (auto)`).
- Same launch as the 092 report: `-c 32768 -np 1 -t 7`, temperature 0, seed 1, `CHINOOK_HOST_RESERVE_MIB=1024`, namespace launcher, production nvidia_rs left loaded. "short" = 11 tokens, "long" = 3930 tokens (4401 is for other tokenizers). 3 requests each on `/completion`, plus 2 chat-endpoint requests (max_tokens 64).
- Both versions were run back to back in the same session, so thermals match. Window 09:48-10:10 PST, Strata down 22 min. Max temperature on any card: 71 C. No Xid/wedge; no resets, module swaps or reboots.

## 1. Two cards, v0.9.2 vs v0.9.3 (default flags)

| | v0.9.2 | v0.9.3 |
|---|---|---|
| Loads | yes, ~18 s | yes, ~15 s |
| VRAM per card (max) | 9676 / 8918 MiB | 9676 / 8918 MiB |
| Weights line | `7.39 GiB/card, host experts 0.00 GiB` | `7.39 GiB/card, host experts 0.00 GiB` |
| Host spill / LRU expert cache | none: no `expert cache` line in the log, 0.00 GiB host | same: none |
| Decode graphs | `graphs=on` | `graphs=on` |
| Decode short (3 req) | 14.62 / 14.62 / 14.62 tok/s | 14.62 / 14.62 / 14.62 |
| Decode long 3930 (3 req) | 14.95 / 14.95 / 14.95 | 14.96 / 14.97 / 14.96 |
| Prefill long 3930 | 53.4 tok/s | 53.4 tok/s |
| Prefill short | 33.0-34.7 | 33.7-34.7 |
| Chat decode short / long | 15.28 / 16.91 | 15.29 / 16.92 |
| Chat prefill short / long | 41.1 / 53.5 | 41.2 / 53.5 |
| Errors (`error word`, `err_all_nan`, HTTP 500) | 0 / 0 / 0 | 0 / 0 / 0 |
| Max temp card 0 / 1 | 71 / 69 C | 69 / 69 C |

Result: **no change on this box.** On the 10.9 GiB cards the v0.9.2 build was already fully VRAM-resident with graphs on (the 092 report's 9.7 / 8.9 GiB was the dspark drafter on card 0 plus the KV, not a host spill; there is no `expert cache` line and `host experts 0.00 GiB` in the v0.9.2 log). So the budgeting bug reported upstream does not show up at this card size, and there was nothing for v0.9.3 to fix here. Draft reserve moving to card 0 only did not change the per-card VRAM either (9676 / 8918 in both). Re-running v0.9.3 with `CHINOOK_HOST_RESERVE_MIB` unset gave the same plan, VRAM and speeds (decode 14.61-14.62 short, 14.96-14.97 long, prefill 53.4).

## 2. Text through the chat endpoint, first 64 tokens

`/v1/chat/completions`, temperature 0, seed 1, max_tokens 64, two cards. The full message JSON is **byte-identical between v0.9.2 and v0.9.3** for both prompts (cmp, md5 fca21cc6c9 short, b1ce7a4726 long).
- Short (`Write a short paragraph explaining what a GPU driver does.`): `<|content_thinking|>The user asks for a short paragraph explaining what a GPU driver does. Need answer concise. Need ensure accuracy: GPU driver is software that allows OS and applications to communicate with graphics processing unit, translating high-level graphics commands into hardware-specific instructions, managing memory, scheduling tasks, handling rendering, ensuring`
- Long (3945 tokens): `<|content_thinking|>The user wants a one-sentence summary of the provided text. Need summarize. The text is a repetitive list of 111 sections, each with a quick brown fox number, jumps over lazy dog with increasing number, committee reviews budget item increasing by 13, notes weather in city cycling `
- Raw `/completion` text is also unchanged (short: `Prepare for the NCTI Field Tech IV Exam with comprehensive questions...`; long: `The text consists of 111 sections, each containing a unique sentence with a quick brown fox...`), identical across all 3 repeats on both versions.

## 3. One card (`--fnfl-single-card 0`): loads on v0.9.3, slightly better

| | v0.9.2 (rerun today) | v0.9.3 |
|---|---|---|
| Loads | yes, ~15 s | yes, ~18 s |
| Plan | `card 0` | `card 0` |
| Weights line | `5.13 GiB/card, host experts 9.51 GiB`, 18 host-expert layers | `5.31 GiB/card, host experts 9.33 GiB`, 17 host-expert layers |
| LRU expert cache line | `392 slots x 5.2 MiB (2047 MiB) over 18 host-expert layers, eager decode` | `392 slots x 5.2 MiB (2047 MiB) over 17 host-expert layers, eager decode` |
| Decode graphs | `graphs=off` | `graphs=off` |
| VRAM card 0 (max) / card 1 | 10224 MiB / idle | 10408 MiB / idle |
| Decode short (3 req) | 5.63 / 5.65 / 5.64 tok/s | 5.78 / 5.80 / 5.80 (+2.8%) |
| Prefill short | 2.5-3.5 tok/s | 2.6-3.7 |
| Chat decode short | 5.22 | 5.64 |
| Errors | 0 | 0 |

One layer fewer lives on the host, so about 0.2 GiB more sits on the card, and decode is about 3% faster. Still graphs off, still ~3.7 tok/s prefill, so a 4K prompt on one card is still not practical (I did not run the long prompt on one card; the 092 run timed out at 300 s). The 1-card chat text for the short prompt matches v0.9.2 exactly (md5 c0f0db5f2a) but differs from the 2-card text at about token 52 (`scheduling tasks` vs `scheduling work ... rendering/compute`), which is the usual cards-split numerics difference at temperature 0.

## Issues seen
1. None on v0.9.3: 0 `error word`, 0 `err_all_nan`, 0 HTTP 500, no Xid, no wedge, no OOM.
2. The v0.9.3 reserve and LRU-cache fix has no visible effect at 2x 10.9 GiB on sm_61 (already resident on 0.9.2). It only moves the 1-card case by one layer.
3. A real P40 24 GB data point is still the open item for #3; I can't give that.
