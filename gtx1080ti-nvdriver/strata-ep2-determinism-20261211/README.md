# Strata two-card expert parallel (EP2): why same-prompt answers differed, the fix, and prefill -- 2026-12-11/12

**Context:** our two-card expert-parallel decode for Strata (`STRATA_EP2=1`) is open upstream as a draft, [Strata PR #9420](https://github.com/Niko1221/Strata/pull/9420) (opened 12-11). A tester reported that EP2 gave different answers to the same prompt while the layer split did not. This folder is the overnight run that chased that, plus two follow-ups the same night.

**Answer (short):**
- **On our box, both EP2 and the default layer split are nondeterministic** (5 different outputs out of 5 repeats on each of 3 prompts). Strata documents its default as timing-dependent; only `--deterministic` makes the layer split repeatable, and that mode did not cover EP2.
- **Four timing-dependent sources in EP2**, found by bisecting switches: adaptive expert swaps, the prompt's CPU share and draft window sizes, a start-up card-speed probe that splits experts slightly differently each start (`cost=1.01,1.00` vs `1.02,1.00`), and the suffix drafter's in-process state.
- **Fix** (`89572334e` on branch `ep2-determinism`, 5 files, +45/-4): `--deterministic` now also turns off EP2's adaptive swaps and uses equal card costs. With `--deterministic --suffix-draft 0`: 45 of 45 requests byte-identical across 3 fresh starts, MTP on and off. **No speed loss**: median 120.0 tok/s deterministic vs 114.1 (old binary, default) and 119.7 (new binary, default), within the spread. It is now a commit in PR #9420.
- **EP2 prefill is slower than the layer split**: -17% at 4.4K tokens (716.5 vs 867.0 tok/s), -38% at 17.4K (833.0 vs 1341.0), because EP2 prefills on card 0 alone while card 1 sits idle (131-133 W, the same as idle).
- **We wedged the bench** with a debug build that night (details below); it was rebooted at 22:37.

## Setup
2x GTX 1080 Ti on nvdriver, Strata EP2 build of `95f0e49ae` (q4_lite, sm_61), Qwen4-35B-A3B UD-IQ4_NL, `--spec 2`, int8 KV, 32K context, temperature 0, seed 1, thinking off. Harness [det.py](det.py): per session a fresh server, 1 warm-up, then 5 repeats of 3 prompts (prose, code, a counting list), 384 tokens each; "unique outputs" = distinct SHA-256 of the full text out of 5. Prefill harness [pf.py](pf.py) with per-card power and clock sampled every 0.2 s (nvdriver has no `nvidia-smi dmon`). Queues: `queue*.txt`, logs: `q*.log`.

## Results
Full tables, bisect steps and all numbers: [report-overnight.md](report-overnight.md) (written by the overnight agent, kept as is) and [summary-table.md](summary-table.md).

### Determinism (unique outputs of 5, prose / code / count)
| Configuration | Result |
|---|---|
| layer split or EP2, MTP on or off, defaults | 5 / 5 / 5 |
| layer split, `--deterministic`, MTP off | 1 / 1 / 1 |
| EP2 with the old binary, `STRATA_DETERMINISTIC=1` | 5 / 5 / 5 (the mode did not reach EP2) |
| EP2, fixed binary, `--deterministic --suffix-draft 0`, 3 starts, MTP off and on | 1 / 1 / 1 in every start, the same hashes across starts (45/45 per MTP setting) |

### Decode speed, EP2, MTP on (3 interleaved rounds, 3 prompts x 5)
| Arm | Median tok/s | Range | Session medians |
|---|---:|---|---|
| `95f0e49ae` default | 114.1 | 94.4-126.7 | 122.3 / 116.5 / 112.5 |
| fixed, `--deterministic --suffix-draft 0` | 120.0 | 100.9-123.5 | 120.0 / 120.0 / 120.0 |
| fixed, defaults | 119.7 | 101.1-126.9 | 122.3 / 119.7 / 116.2 |

The suffix drafter being off helps on these prompts, which have nothing to copy; on edit and rewrite work it should cost speed (not measured).

### Prefill, layer split vs EP2 (6 runs per arm and length, fresh prompts)
| Arm | 4.4K tok/s median | 17.4K tok/s median | Mean power during prefill, card 0 / card 1 |
|---|---:|---:|---|
| layer split | 867.0 | 1341.0 | 178 / 172 W (4.4K) |
| EP2 | 716.5 | 833.0 | 219 / 133 W |
| EP2, dense weights kept on card 0 (`STRATA_EP2_KEEP_NATIVE=1`) | 702.7 | 826.0 | 221 / 130 W |

Keeping the dense weights costs 1,692 MiB on card 0 (996 fewer expert slots) and about 3% decode (112.8 vs 115.8 median), with no prefill gain. A prefill-on-both-cards then EP2-decode handoff is sketched in the report; not built.

## What broke
- **A debug build crashed the engine and wedged the GPUs.** At about 22:30 a build with `STRATA_EP2_CPU_AUDIT=1` (a helper that recomputed each CPU-side expert from a snapshot) segfaulted (`segfault at 0 ip 0000000000000000 error 14`). After that every CUDA start on the box, including the production service, failed with `CUDA-capable device(s) is/are busy or unavailable`, with no Xid or kernel error. The bench was rebooted at 22:37; the checks passed and production came back. The helper itself was buggy (it reported every dispatch as differing), and it was removed before the commit. Which side left the device unusable (engine or driver) was not determined.
- Experiments 2 and 3 were planned before the wedge and run after the reboot.

## Files
- [report-overnight.md](report-overnight.md) -- the full report (before and after the reboot)
- [summary-table.md](summary-table.md) -- experiment 1 sessions in one table
- [det.py](det.py), [pf.py](pf.py), [analyze_e1.py](analyze_e1.py) -- harnesses; `queue*.txt` -- the run queues; `q*.log` -- queue logs
- Not here: the per-session raw JSON and engine logs (about 5 MB, kept locally); the fix itself is in PR #9420.
