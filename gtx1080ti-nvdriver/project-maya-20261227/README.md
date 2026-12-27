# Project Maya v1.2.44 on two GTX 1080 Tis in a Threadripper, 2026-12-27

Mistral 5 Nano engine by Peasant Smith / Project Maya - https://github.com/mw00/project-maya (Project Maya Attribution License 1.0; the rest of the tree is MIT; the model weights keep Mistral's own license).

**Question:** how fast is NemoChonk-Nano-95B-A7B Maya-S in Maya on our new machine, and how much of the change comes from the machine and how much from the newer Maya?

## Short answer
- **Two GTX 1080 Tis, Maya v1.2.44: 63.4 and 59.1 tok/s** in two runs, with 57% of the experts in system RAM.
- **The gain comes from the newer Maya, not the new machine.** Our old v1.2.33 build gave 44.9 and 45.0 on the same day and machine.
- **One 1080 Ti: 46.5 tok/s** with drafting off, which is what Maya's setup picks for one card. Two cards with drafting off gave 45.7, so without drafting the second card did not make replies faster.
- Prompt reading did not improve: about 150 tok/s on two cards. One card read faster, 183 to 199.
- For comparison, [three Tesla P100s](https://github.com/mw00/project-maya/issues/2107) got 80.4 tok/s on the same model and context with v1.2.35. That is someone else's run, on 48 GB of VRAM against our 22 GB.

## Results
Maya's own `./maya.sh --bench`: greedy, thinking off, three 256-token answers, then 2K and 8K prompts three times each. The bench script is identical in both versions. 32K context, KV auto. In the order they ran:

| Run | Maya | Cards | Drafting | Decode median (range), tok/s | 2K prompt | 8K prompt |
|---|---|--:|---|--:|--:|--:|
| off-1 | v1.2.44 | 2 | off | 45.7 (45.4-45.8) | 158 | 152 |
| auto-1 | v1.2.44 | 2 | auto, 79% kept | **63.4** (54.3-65.4) | 153 | 148 |
| old-1 | v1.2.33 | 2 | auto, 77% kept | 44.9 (44.6-76.9) | 152 | 147 |
| old-2 | v1.2.33 | 2 | auto, 73% kept | 45.0 (44.4-64.9) | 150 | 148 |
| auto-2 | v1.2.44 | 2 | auto, 82% kept | **59.1** (55.6-76.0) | 151 | 148 |
| one-1 | v1.2.44 | 1 | off | 46.5 (43.7-46.5) | 199 | 183 |

The same v1.2.33 binary on the old machine, [2026-12-20](../project-maya-20261220/) (i7-9700K, both cards at PCIe x8):

| Machine | Decode median, two runs | 2K prompt | 8K prompt |
|---|--:|--:|--:|
| i7-9700K | 43.9, 53.6 | 155-163 | 152-157 |
| Threadripper 1920X | 44.9, 45.0 | 150-152 | 147-148 |

- **Why the newer version is faster:** in our v1.2.33 runs today, the model's own drafter (MTP) offered almost nothing on the first two answers, and only text lookup was drafting. In v1.2.44 it drafted all through. The v1.2.44 notes list a fix for the drafter locking itself out (#1935). That fits, but we did not test that change alone.
- Three answers per run is a small sample, and the third answer repeats text, so it swings a lot (64.9 to 76.9). Read this as "about 60", not as an exact number.
- Answer quality was not checked.
- Engine layout: 6,188 experts in VRAM and 8,148 in RAM on two cards; 2,281 and 12,055 on one. 18 CPU threads.

## Setup
- Threadripper 1920X, 64 GB DDR4-2133 in four channels. GTX 1080 Ti 11 GB at Gen3 x8 (0a) and Gen3 x16 (41). A Tesla P40 is in the machine and was hidden from Maya.
- Kernel driver `nvidia_rs` (nvdriver) with 580.178.04 userspace, CUDA 12.9, g++-14.
- Maya v1.2.44 `ccad28156d673d34e767ceaacef4e43f4d0fe7c8`, plus the one-line build fix below. v1.2.33 `dce6cdc8`, the untouched 12-20 build.
- Model `NemoChonk-Nano-95B-A7B-Preview-Maya-S-IQ2_M.gguf`, 38,628,042,176 bytes, sha256 `72fc45471a23d6ff9d7304a3f76f75dcf0daf467035b008d39fb2adc474fdd86`, the same file as on 12-20 and the same hash Maya pins.
- Nothing else used the GPUs.

## What went wrong
- **v1.2.44 does not compile for Pascal as released.** `nc_gpu_backend.cu(13522): error #177-D: variable "kFuseKS" was declared but never referenced`. The constant is only used by code that Pascal skips, and the build treats the warning as an error. Marking it `[[maybe_unused]]` fixed it (`logs/pascal-build-fix.patch`). It does not change what the engine runs. The engine calls itself `v1.2.44-dirty` because of it.
- **The first two-card run had drafting off by accident.** Setup kept that choice from the one-card setup before it. We kept the run, labelled, and switched drafting to auto for the rest, as on 12-20.
- Our cards' power sensors showed single readings up to 351 W. The cards are rated 250 W. We don't know if those readings are real.

## Network check
Compared v1.2.44 with v1.2.33 for anything that connects out. The only automatic call is still the dashboard's check for a new release on GitHub, and `MAYA_UPDATE_CHECK=0` turns it off. It was set for every run, and the dashboard was never opened. Setup downloads Python packages and llama.cpp's source.

## Temperatures and downtime
- Peaks: 70 C (0a), 76 C (41), CPU 59 C. No Xid. Our stop limit was 80 C.
- Our production server was off from 09:40:12 to 10:06:28 (26 min 16 s) and answered a real request afterwards.

## Files
`logs/` has every bench output, engine log and config, the failed build, temperatures, and the scripts (`win.sh`, `win2.sh`, `ns.sh`, `setup.sh`). In `win.log` the off-1 run is called `new-1`.
