# Strata PR #11385 retest on a GTX 1080 Ti, 2026-12-27

[#11385](https://github.com/Niko1221/Strata/pull/11385) adds an option, `NCX_W2_COL=1`, that speeds up NemoChonk when part of the model runs on the CPU. We tested an early version on 12-26 (replies 6% faster, prompts 3% slower, on an i7-9700K). The author then reworked it. This is the new version, on a different machine.

**Result:** with the option on, replies are 3.3% faster (32.5 to 33.6 tok/s) and a 4.8K prompt is 1.1% slower (278.8 to 275.7 tok/s).

## Setup
- One GTX 1080 Ti 11 GB (sm_61), PCIe Gen3 x16. Threadripper 1920X (12 cores, AVX2), 64 GB DDR4-2133 on four channels, Linux.
- Kernel driver `nvidia_rs` (nvdriver) with 580.178.04 userspace, not NVIDIA's own module. CUDA 12.9.
- New: head `693e0a692`. Old: `669213034`, the version we tested before. Both built here for sm_61 with the same flags (`harness/b85.sh`).
- NemoChonk 95B-A7B Ultra pack, `--ctx 131072 --ram-gib 42.17 --prefix-cache 0`, greedy, a fresh engine for each run.
- Our normal model server was stopped for the test. The pack needs 42 GB of RAM and does not fit beside it.

## Speed
In the order they ran. Reply is the median of five 128-token replies. The prompt is one 4,802-token prompt per run.

| # | Version | `NCX_W2_COL` | Reply tok/s | 4.8K prompt tok/s |
|--:|---|:-:|--:|--:|
| 1 | new | 0 | 32.53 | 279.5 |
| 2 | new | 1 | 33.57 | 276.6 |
| 3 | old | 1 | 34.10 | 278.3 |
| 4 | old | 1 | 33.84 | 278.1 |
| 5 | new | 1 | 33.63 | 274.8 |
| 6 | new | 0 | 32.49 | 278.1 |

11,464 of 14,336 experts were converted in every run with the option on.

- **The new version was not faster than the old one here.** The old one gave 34.0 tok/s and 278.2 on the prompt, the new one 33.6 and 275.7. Both gaps are about 1%, from two runs each, so treat them as small and not settled.
- **We did not reproduce the 3% prompt slowdown on this machine**, even with the old version (0.2% here). The earlier test was on an i7-9700K with the card at x8. So this run cannot say whether the rework fixed it there.

## Text
- The passphrase in the long prompt was found in all six runs.
- Runs with the same version and setting gave identical text.
- On against off, four of the five short replies differ in wording with the new version, and all five with the old one. The long-prompt answer is the same.
- **The wording also changes with the option off.** The same prompt sent five times to one engine gave four different replies. Our 12-26 note about changed wording should be read with that in mind.

## The PR's own CPU test
`ncx_cpu_expert_test` with the Ultra pack, 1, 6 and 12 threads: `RESULT: PASS`. The new column-major checks all passed: error against FP64 2.55e-07 (relL2), and 0 of 23,040 floats differ between split and batched layouts. This ran on the CPU only, with our model server up.

## Not run
- The GPU part of that test (`--gpu`), 16K prompts, speculative decoding, the Compact pack, and the old version with the option off.
- A Tesla P40.

The card peaked at 72 C. No driver errors. Logs and per-run results are in `runs/`, the scripts in `harness/`.
