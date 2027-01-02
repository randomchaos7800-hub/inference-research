# DeepSeek V4.1 Flash runs on Pascal with `DS4_WARM=0`: GTX 1080 Ti and Tesla P40, 2027-01-01

**This settles our [12-22 receipt](../../gtx1080ti-nvdriver/strata-0239-deepseek-20261222/), where the same model hung on the first request, three times out of three.**

**Short answer**
- **Setting `DS4_WARM=0` in the environment makes Strata's shipped DeepSeek engine work on both cards.** No rebuild, no patch.
- **GTX 1080 Ti (11 GB): 8.3 tok/s writing, about 131 tok/s reading a 4K prompt. Tesla P40 (24 GB): 8.1 and about 115.** This is a 476B model on one card from 2017.
- The P40 is not faster. Most of the model sits in RAM or on the disk, and the CPU does about half the expert work.

**Why it crashed.** At load the engine runs a warm-up (`warm_flow`) that uses prompt buffers. With experts in VRAM those buffers are lent out and still empty at that point, and only Pascal's conversion kernel reads through the empty pointer. @gabaldos found this in [Strata #12154](https://github.com/Niko1221/Strata/issues/12154); we read it in the v0.2.48 source too. `DS4_WARM=0` skips the warm-up. [#12142](https://github.com/Niko1221/Strata/pull/12142) guards the same spot.

## Update 2027-01-02: PR #13008 fixes it without the setting
[#13008](https://github.com/Niko1221/Strata/pull/13008) by @gabaldos skips the broken part of the warm-up. Same GTX 1080 Ti, no `DS4_WARM` set, both programs built by us from the same source, with and without the PR's change:

| | v0.2.48 | v0.2.48 + #13008, two starts |
|---|---|---|
| First request | **crashes:** `an illegal memory access was encountered`, the engine exits | works |
| Writing, five answers, median | | **9.2, 9.3 tok/s** |
| 389-token prompt, reading / writing | | 52 / 7.9, 52 / 7.6 |
| 4,096-token prompt, reading | | 120, 120, 120, 120 |
| Passphrase in the 4K prompt | | found, 4 of 4 |
| Driver faults | **one: Xid 31** | none |

- **The crash also shows in the kernel log:** `Xid (PCI:0000:41:00.0): 31` at 04:22:00, on the GTX 1080 Ti, in the run without #13008 (`base-a`, program `2057447098e4...`). It is the only Xid on this machine between 12-31 and the morning of 01-02. *Corrected the same morning: this table first said "none". Our check compared the number of kernel log lines before and after, and that misses everything once the log buffer is full. We have since read the full journal.*
- Order: with, without, with. The crash took the engine down cleanly this time and the card worked right after it. On 12-22 it hung.
- Don't compare these speeds with the table below. This time nothing else was running, so DeepSeek had about 60 GB of RAM instead of 40, and it is a different build.
- PR head `b8c959ba1`, CUDA 12.9, sm_61. Logs in [logs/pr13008/](logs/pr13008/), build in [harness/build-pr13008.sh](harness/build-pr13008.sh).

## Results

| | GTX 1080 Ti | Tesla P40 |
|---|--:|--:|
| Experts in VRAM, of 15,360 | 453 | 2,269 |
| Ready after | 13 s | 19 s |
| Writing, five answers of up to 256 tokens | 7.4, 8.3, 8.3, 8.2, 8.7 | 6.3, 7.8, 8.3, 8.1, 8.7 |
| **Writing, median** | **8.3 tok/s** | **8.1 tok/s** |
| 389-token prompt, reading / writing | 46 / 6.6 | 39 / 6.7 |
| **4,096-token prompt, reading, two runs** | **130, 132** | **113, 116** |
| Passphrase hidden in the 4K prompt | found, 2 of 2 | found, 2 of 2 |
| Driver faults | none | none |

On 12-22 the 1080 Ti hung with 458 experts in VRAM. Tonight it had 453, so the setup that failed is the one that now works. We did not repeat the run without `DS4_WARM=0` tonight, because a hang leaves the card unusable until a reboot. Tonight's engine is also newer (0.1.99, then 0.1.91).

## Setup
- Threadripper 1920X, 62 GB RAM, no swap. One card at a time. Our production Qwen4 kept running on another card and held about 20 GB of RAM, so DeepSeek had about 40 GB. More RAM should mean fewer disk reads.
- nvdriver v3.6.10 (open Rust kernel driver) with NVIDIA's 580.178.04 userspace, not NVIDIA's own kernel module. @gabaldos got 75 tok/s reading and 10 writing on a P40 with 160 GB of RAM and a patched engine.
- Engine: shipped `strata-dsv41` 0.1.99, CUDA 12 package from v0.2.47.
- Model: ISTA-DASLab DeepSeek-V4.1-Flash-1214 GSQ-RCO IQ1_S with the IQ4_NL Engram table. Checksums match Hugging Face.
- `--max-context 131072 --dspark off --vision-mode cpu`, temperature 0. Exact command in [harness/ds.sh](harness/ds.sh), all output in [logs/](logs/).

## Not tested
The DSpark drafter, two cards together, prompts over 4K, more RAM, and NVIDIA's own kernel driver.
