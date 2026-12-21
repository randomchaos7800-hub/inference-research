# Strata #10548 serve retest, commit a54f2a6f9 (2026-12-21)

Same box, same Compact pack, same prompts, and the same direct `--peer-pool` flags as the [morning receipt](../strata-prs-10547-10550-20261221/README.md) and the [0.2.36 receipt](../strata-0236-nemochonk-20261220/README.md). `cha0tikbench`, 2x EVGA GTX 1080 Ti 11 GB (`sm_61`, PCIe 3.0 x8/x8), i7-9700K, 62 GB RAM. nvidia-smi inside the run: `580.178.04`. CUDA 12.9.86. Serve mode (`strata-nemochonk --serve`), `NCX_PEER_PP=1`.

**Credit.** Strata is Niko's (coldniko, [Niko1221/Strata](https://github.com/Niko1221/Strata)). #10548 is Adam Fugate's ([@ibbobud](https://github.com/ibbobud)). This retest is the serve fix he asked for after the morning log, commit `a54f2a6f9d913a654f305cd9b3b697f8389ab685`.

## Short answer

**The serve fix does what he said. On this link, 16K expert uploads fell from 184.52 GiB (87,643 copies) to 17.38 GiB (8,405 copies), and 32K from 368.11 GiB (174,382 copies) to 34.92 GiB (16,900 copies). Both repeats of the new binary printed those GiB figures exactly. Prefill went from 254 / 252 tok/s to 396 / 379 at 16K / 32K.**

That is 10.6x at 16K and 10.5x at 32K. His note expected about 12x, to about 16 / 32 GiB. The measured uploads are 17.38 and 34.92 GiB.

The 2,441-token fill uploaded more after the fix (12.68 GiB, 6,117 copies, to 16.86 GiB, 8,112 copies) and still prefills faster (326 to 383 tok/s). Empty decode is flat (31.85 vs 31.87). Decode after the 2,441 fill is 47.00 vs 45.11.

## ABBA

A is the morning #10548-alone binary (`sha256 54b236bce51df57d79a3573d27f9ff9e6fd40f0cf80ac98f32c182bbe8baf135`), which is the combined tree from the morning receipt with #10547 and #10550 turned off. Its #10548 commit is `72cbc887c44eeb9cffb3f20678b1870ad6328e7a`. B is a clean build of `a54f2a6f9` only. Same env on every run: `NCX_GDP_FAST=1 NCX_PP_X16=1 NCX_TRUNK_DP=0 NCX_EXP_I8=0 NCX_PEER_PP=1`. Order was A, B, B, A. Fifteen seconds idle between runs.

PCIe lines are the cold fill (the first 2,441 line, then the 15,872 line, then the 32,256 line). The 2,441 stage prefills that prompt four times, the same way the morning harness did. The later three 2,441 lines match the first on B (16.86 GiB, 8,112 copies every time) and sit within 0.7 GiB of it on A.

| Run | 2,441 upload | 16K upload | 32K upload |
|---|--:|--:|--:|
| A1 prior | 12.68 GiB, 6,117 copies | 184.52 GiB, 87,643 copies | 368.11 GiB, 174,382 copies |
| B1 a54f2a6f9 | 16.86 GiB, 8,112 copies | 17.38 GiB, 8,405 copies | 34.92 GiB, 16,900 copies |
| B2 a54f2a6f9 | 16.86 GiB, 8,112 copies | 17.38 GiB, 8,405 copies | 34.92 GiB, 16,900 copies |
| A2 prior | 12.68 GiB, 6,117 copies | 184.52 GiB, 87,643 copies | 368.11 GiB, 174,382 copies |

Tok/s. Empty decode is the median of 5 x 128. Prefill is one cold fill. Decode at 2,441 is the median of 3 x 64 after that fill. 16K is 15,872 prompt tokens. 32K is 32,256.

| Run | Empty decode | Prefill 2,441 | Prefill 16K | Prefill 32K | Decode at 2,441 | Decode at 16K | Decode at 32K |
|---|--:|--:|--:|--:|--:|--:|--:|
| A1 prior | 31.81 | 325.24 | 254.12 | 252.31 | 47.00 | 34.77 | 37.23 |
| B1 a54f2a6f9 | 31.89 | 382.16 | 396.41 | 378.97 | 44.89 | 34.44 | 36.69 |
| B2 a54f2a6f9 | 31.85 | 383.00 | 396.56 | 378.71 | 45.34 | 34.44 | 36.61 |
| A2 prior | 31.89 | 327.44 | 253.83 | 252.12 | 47.00 | 34.77 | 37.15 |
| A mean | 31.85 | 326.34 | 253.98 | 252.22 | 47.00 | 34.77 | 37.19 |
| B mean | 31.87 | 382.58 | 396.49 | 378.84 | 45.11 | 34.44 | 36.65 |

A sits on the morning #10548-alone row (31.07 / 326.59 / 254.28 / 252.21 / 47.03). The 16K and 32K copy counts on A are 87,643 and 174,382. The morning 16K line was 87,643 copies and 184.52 GiB. The morning 32K line was 368.06 GiB and 174,355 copies.

Mean B versus mean A: prefill +17.2% / +56.1% / +50.2% at 2,441 / 16K / 32K. Empty decode stays at 31.9 tok/s (31.85 and 31.87). Decode at 2,441 is 45.11 versus 47.00. Decode after the 16K and 32K fills is 34.44 versus 34.77, and 36.65 versus 37.19.

Every 16K and 32K needle (`amber-falcon-1863`) passed. Max temperature 68 C. No Xid lines. During B1 the median core clocks were 1860 MHz and 1987 MHz, median power 199 W and 128 W.

The fixed 16K log reports `0.42 GiB/s` because that average is bytes divided by the whole prefill. The prefill is no longer the transfer. The prior line was `2.95 GiB/s` over 62.6 s of repeated uploads.

## What was built and how it was run

Isolated tree `~/engines/strata-10548-retest` on the bench, detached at `a54f2a6f9d913a654f305cd9b3b697f8389ab685`. Release, `sm_61` only (`CMAKE_CUDA_ARCHITECTURES=61`, cmake logged `using CMAKE_CUDA_ARCHITECTURES = 61`), CUDA 12.9.86 nvcc, host `g++-14.4.0`, target `ncx`. Binary `~/engines/strata-10548-retest/engine/strata-nemochonk`, sha256 `94d16c5b292935906172b02e5b168438e170b011f3098c2f7db87f8f92411094`. `cuobjdump -lelf` lists only `sm_61` cubins. Production `~/engines/strata/build-q4lite/strata` was not modified (sha256 `a981ab20...d48459` before and after).

The two later commits on the PR (`8e349e96c`, `0c300826c`) are not in this binary. He asked for `a54f2a6f9`. These prompt lengths leave a remainder of 393 and 512 tokens against a 1024 chunk, so they do not hit the 1..8 tail case those later commits guard.

Planner after the take still emits Compact `--ram-gib 30.48`. The runs pass that value, plus `--ctx 131072 --peer-device 1 --peer-pool`, into `--serve`. Pack is `NemoChonk-Nano-95B-A7B-Compact.strata`, the same file as the 0.2.36 receipt. Stages are the morning ones: empty decode, the 2,441 cold fill, the 16K needle, the 32K needle. One engine launch per run. The harness is in [harness/](harness/).

## Production downtime

| | Time (bench, -08:00) |
|---|---|
| Take | 2026-12-21 13:50:50 |
| `loaded: true` again | 14:08:30 |
| Playtest `:8041` ok | 14:08:43 |
| Down | 17 min 40 s |

The 60 minute watchdog was armed at 13:50:48, saw the window finish, and did not force a free. Owner after restore: `serving qwen4 on strata (card 1, port 8040)`. Health at 14:08:30 was `{"loaded": true, "service": "strata", "model": "qwen4-35b-a3b"}`. Port 8041 returned `{"status":"ok"}` at 14:08:43 and `qwen4-play.service` was active.

The home campaign driver (`ttc-playtest.service`) logged `play instance down; sleeping` at 14:00:51 and 14:05:51, then `campaign 5` at 14:08:51 and cleared L1 at 14:09:36. The in-flight campaign aborted when the cards were taken (`aborted` in its state file went from 1 to 2). The driver picked back up on its own.

## Failures and gaps

1. **2,441 uploads went up**, 12.68 GiB to 16.86 GiB, while that prefill got faster. The 16K and 32K drops are the ones his note predicted.
2. **Decode at 2,441 is slower by 1.9 tok/s** (45.11 vs 47.00). Empty decode and the long-fill decode stay within 1 tok/s.
3. **The 32K chunk line still says `super 16384`.** The PCIe line under it, 34.92 GiB in 86.7 s, is the full 32,256-token fill (`pp_ms` 85.1 s). There is one such line per B run.
4. **Follow-up commits were not built.** `8e349e96c` and `0c300826c` are on the PR after `a54f2a6f9`.
5. **Nothing else failed.** No run wrote an error, no engine exited before READY, no needle missed, no Xid, no thermal stop. `runs/xid-before.txt` and `runs/xid-after.txt` are empty.

Per-run JSON, engine logs, and key lines are in [runs/](runs/).
