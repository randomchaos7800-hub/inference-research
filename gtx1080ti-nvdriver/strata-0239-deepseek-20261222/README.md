# DeepSeek-V4.1-Flash-1214 on Strata v0.2.39, GTX 1080 Ti: loads, then hangs on the first request (2026-12-22)

**Update 2027-01-01: solved.** With `DS4_WARM=0` in the environment the same model runs on the GTX 1080 Ti at 8.3 tok/s. Cause and numbers: [deepseek-v41-warm0-20270101](../../pascal-p40-1080ti/deepseek-v41-warm0-20270101/).

**Status: no tok/s number. The shipped engine loads on a GTX 1080 Ti and then hangs on the first request.** Three attempts: the shipped binary twice (the second time with nothing else on a freshly rebooted card) and our own sm_61 build of the same tag once. Each time the engine reached READY in about 7 s, took a short prompt and never returned a token. The process waits inside libcuda for the GPU, in the first kernel launch (shipped binary) or in the first layer's event wait (our build). Killing the engine leaves the card unusable until the bench is rebooted. We have not found out why. Details under [What failed](#what-failed), what we try next under [Next](#next).

**Question:** Strata v0.2.39 says DeepSeek-V4.1-Flash-1214 runs out of the box on NVIDIA Pascal, "GTX 1080 Ti ... via the CUDA 12 package". Does it, and how fast, on our two 2017 GTX 1080 Ti cards? Our last number for this model was 9.34 tok/s on 12-16 ([../dspark-mre-20261216/](../dspark-mre-20261216/)).

## What we can say tonight

| Claim or question | Result | Evidence |
|---|---|---|
| The shipped CUDA 12 DeepSeek engine has Pascal (sm_61) code | **Yes.** 9 sm_61 cubins, the same count as every other architecture in the file | [build/cuobjdump-shipped.txt](build/cuobjdump-shipped.txt), [build/BUILD.json](build/BUILD.json) |
| It starts on a GTX 1080 Ti on nvdriver | **Yes, it loads.** READY in 7.3 s. It picks its own Pascal profile (`PASCAL_11G_C1`) | [logs/smoke0-engine.log](logs/smoke0-engine.log) |
| It generates text on a GTX 1080 Ti on nvdriver | **No.** Hangs on the first request, 3 of 3 (shipped binary twice, our sm_61 build once) | [logs/s1-alone-stack.txt](logs/s1-alone-stack.txt), [logs/f1-src61-stack.txt](logs/f1-src61-stack.txt) |
| The engine's GPU unit test passes on the card (tag built from source for sm_61) | **Yes**, all checks, including the "Q5_K + Pascal FP32" one | [logs/ds4_q10_cuda_test.txt](logs/ds4_q10_cuda_test.txt) |
| The tag builds from source for sm_61 | **Yes**, CUDA 12.9, g++ 14.4, no patch | [build/build-sm61.sh](build/build-sm61.sh) |
| v0.2.39 can download the model by itself | **No, fixed in v0.2.40.** Its catalog asked Hugging Face for file names that are not there (HTTP 404) | below |
| Decode speed, prefill speed, DSpark on and off, two cards, VRAM under load, temperature | **Not measured** | |

## Setup

- **Box:** 2x GTX 1080 Ti (11 GB each), PCIe 3.0 x8/x8, i7-9700K, 64 GB DDR4 (62 GB usable), Kingston NV3 NVMe, openSUSE Tumbleweed, Linux 7.3.6. nvdriver production build (`nvidia_rs`, srcversion `56C69D1AD6A2808576C1C60`) with NVIDIA's 580.178.04 userspace. `nvidia-smi` does not work with this driver, so VRAM figures are the engine's own.
- **Card 1 kept serving our production Qwen4 the whole time** and was never touched. That service and the rest of the box hold about 23 GB of system RAM, so the one-card test had about 39 GB of RAM to work with, not 62.
- **Engine:** `strata-dsv41-0.1.91-linux-x86_64-cuda-cuda12.tar.gz` from the v0.2.39 release, sha256 `eedc0a77...c17a3b64b` (matches the release's SHA256SUMS). Binary `strata-dsv41` sha256 `568efd47...3e56ccf0`, build id `0e462ef1a751+cuda12.8-x86_64`. Unpacked into its own folder; our production Strata install was not updated or touched. v0.2.40 came out at 02:47 UTC during this work and says it keeps the same 0.1.91 engine binaries; `git compare v0.2.39...v0.2.40` shows one engine file changed, the version number.
- **Source build for comparison:** tag `v0.2.39` (`4258c7b2`), `-DCMAKE_CUDA_ARCHITECTURES=61`, sha256 `4000be38...2ad3f6bd843`. Built, not yet run on a model.
- **Model:** [ISTA-DASLab/DeepSeek-V4.1-Flash-1214-GSQ-RCO-GGUF](https://huggingface.co/ISTA-DASLab/DeepSeek-V4.1-Flash-1214-GSQ-RCO-GGUF) at commit `02631ea9`: the IQ1_S build (1.50 bpw, 5 shards, 103.84 GB), the Engram table at IQ4_NL (110.60 GB), the DSpark drafter (MXFP4, 8.51 GB) and the Q8_0 vision projector (0.52 GB). 223.5 GB in all. Every file's sha256 matches Hugging Face's ([model/verify.log](model/verify.log), [model/SHA256SUMS.hf](model/SHA256SUMS.hf)).
- **Why IQ1_S:** it is the smallest build that is public, and it is what v0.2.40 now picks by default. The benchmark table in the v0.2.39 notes and in Niko's post is for a 1.25 bpw build (80.7 GiB). That build is not in the public repo, so nothing we measure will be like for like with that table.
- **Engine flags:** exactly what Strata's own planner builds for this box. We called `strata_control.dsv41_fit.launch_plan(model, 11.0, 62.0)` from the release's control package: `--model <shard 1> --max-context 131072 --eos 1 --engram <IQ4_NL> --dspark-gguf <drafter> --dspark auto --mmproj <Q8_0> --vision-mode cpu`. For the first test we used `--dspark off` in place of the two drafter flags. No environment variables. The `strata launch` screen itself was not used; we drove the engine binary directly ([harness/run1.sh](harness/run1.sh)).

## Findings

### 1. The package really has sm_61 code
This morning the v0.2.38 Muse-Glimmer CUDA 12 package turned out to have no sm_61 kernels ([../strata-dense-glimmer-20261222/](../strata-dense-glimmer-20261222/)). So we checked this one before running it. `cuobjdump -lelf -lptx` on the shipped `strata-dsv41` lists 9 cubins and 9 PTX entries for each of sm_61, sm_70, sm_75, sm_80, sm_86, sm_89, sm_90 and sm_120a. `BUILD.json` says `"archs": "61;70;75;80;86;89;90;120a"`.

### 2. v0.2.39 could not fetch the model; v0.2.40 fixes that
v0.2.39's catalog (`terminal/strata_control/dsv41_family.py`) lists five builds, 1.25 to 2.25 bpw, as single files such as `DeepSeek-V4.1-Flash-1214-GSQ-RCO-1.25.gguf`, plus `dspark.gguf` and `mmproj-Q8_0.gguf`. The public repo holds three builds (IQ1_S 1.50, IQ1_M 1.75, IQ2_XXS 2.00 bpw), each in five shards, and the companion files under longer names. We checked five of the v0.2.39 names against Hugging Face at about 01:45 UTC: four returned 404, only the Engram file resolved. A user reported the same 404 under Niko's post. v0.2.40 (02:47 UTC) replaces the catalog with the three public builds and makes IQ1_S the default. We downloaded by hand ([model/fetch.sh](model/fetch.sh), [model/fetch2.sh](model/fetch2.sh)).

### 3. The planner calls an 11 GB card too small
`dsv41_fit.py` has `MIN_VRAM_GIB = 11.5`. A GTX 1080 Ti reports 11264 MiB, which is 11.0 GiB. `dsv41_fit.plan(11.0, 62.0)` returns `eligible=False` with the note "requires 12 GB+ GPU (or 64 GB+ unified memory)", for one card and for two. With 12.0 it returns `eligible=True`. The value is unchanged in v0.2.40. We did not check what the app or `strata launch` does with that flag. The engine itself does not refuse the card (next point).

### 4. The engine loads on the 1080 Ti and has a Pascal profile
From [logs/smoke0-engine.log](logs/smoke0-engine.log), one card, 131072 context, drafter off:

```
ds4: tight-VRAM profile: PASCAL_11G_C1 (c1_only=1, chunk_cap=4096, ring=128 MB, ix_mb=16, recent=4, cache_inf=16/2T, dspark_hot=4, suffix=1)
ds4: vision tower (32 blocks) on CPU: 0 MiB (0 VRAM), up to 9189 patches, 0.7 s
ds4: experts per word: 5 (faster mode; full quality: --experts 6)
ds4: RAM store: 38.9 GB of RAM free after the GPU's weights: store sized 26.9 GB, not 30.1
ds4: CUDA0 layers [0, 39] + head: weights 5.86 GB, experts 3.93 GB (458 of 15360 in VRAM), caches 0.12 GB, 562 MiB free
ds4: 14902 routed experts on the CPU lane (95.2 GB, in place in the model's files), 6 threads
```

- Load to READY: 7.3 s. Process memory after load: 3.2 GiB.
- VRAM by the engine's count: 5.86 GB dense weights, 3.93 GB of experts, 0.12 GB caches, 562 MiB left free.
- 458 of the 15,360 routed experts (3 percent) sit on the card. The other 14,902 (95.2 GB) are read from the model files, with a 26.9 GB RAM store in front of the SSD. On this box that store is smaller than it would be on an idle 64 GB PC, because production holds part of the RAM.
- On cards with 16 GiB or less in total the engine routes each token to 5 experts, not the model's 6 ("faster mode"). That is the engine's default, stated in its log, and it applies to any single 12 GB or 16 GB card.

### 5. Unit tests on the card
Built from the tag for sm_61 ([build/build-tests61.sh](build/build-tests61.sh)) and run on card 0:
- `ds4_q10_cuda_test`: all 6 checks pass (Q1_0 kernels, the three Engram formats, "Q5_K + Pascal FP32" with `bit_diffs=0` and `wmma_rejected=ok`). [logs/ds4_q10_cuda_test.txt](logs/ds4_q10_cuda_test.txt)
- `ds4_q10_test` and `ds4_mv_arch_test` (CPU only): pass.

These tests cover a few kernels on synthetic data. They do not show that a whole forward pass works.

## What failed

Times are Pacific, 2026-12-22. Milestones: [harness/milestones.log](harness/milestones.log).

1. **20:26:13.** Shipped engine started on card 0 with the flags above. READY after 7.3 s.
2. **20:26:21.** Our harness then started a second, tiny CUDA program on the same card to read free VRAM (`cudaMemGetInfo`). With 562 MiB free on the card, that program never returned. It sat at 100 percent of a CPU core. The card was idle and cooling during this minute (61 C down to 55 C, [logs/smoke0-mon.jsonl](logs/smoke0-mon.jsonl)).
3. **About 20:27:20.** The harness gave up on the probe after 60 s but did not kill it, and sent the engine its first request: an 11-token prompt, 32 tokens to generate.
4. **No token came back.** For the next 3.5 minutes the engine's main thread spun on the CPU, the card reported 99 percent utilisation at 123 W with 0 percent memory activity (a busy 1080 Ti here draws about 250 W), and the process read nothing from disk. The CPU expert threads were idle. So the engine was waiting on the GPU in the first layers.
5. **20:30.** We killed the probe. Nothing changed. **20:31.** We stopped the engine. Card 1 kept serving through all of this; production was only down for the reboots (three, about 21 minutes in all).
6. **After that card 0 is wedged.** Every new CUDA program on it fails with "CUDA-capable device(s) is/are busy or unavailable" (error 46), utilisation reads a stuck 99 percent, and the driver logs `bringup note 53430001 dead0002` on each attempt ([logs/dmesg-wedge-excerpt.txt](logs/dmesg-wedge-excerpt.txt)). A second start of the engine at 20:34 failed the same way ([logs/smoke1-engine.log](logs/smoke1-engine.log)). There is no Xid line. Card 1 and production were not affected.

### Second attempt, engine alone (22:20)

The first attempt could not tell a Strata problem from our probe, so after the bench was rebooted we ran the engine with nothing else on the card. Both cards answered a CUDA probe first (11.57 of 11.71 GB free each).

7. **22:20:12.** Same binary, same flags. READY after 7.7 s, the same load lines as before ([logs/s1-alone-engine.log](logs/s1-alone-engine.log)).
8. **22:20:20.** The same 11-token request. **No token in 300 s.** Same picture: 99 percent utilisation, 0 percent memory activity, 125 W, no disk reads, one thread spinning.
9. **22:23.** Stack of the running process ([logs/s1-alone-stack.txt](logs/s1-alone-stack.txt)): the main thread is in `strata::ds4::embed` -> `cudaLaunchKernel` -> libcuda (`cuLibraryGetModule` and below). `embed` is the first kernel the forward pass launches. It never gets past the launch call.
10. **22:25.** The harness gave up and stopped the engine. Card 0 was wedged again in the same way (error 46, `dead0002`). The bench was rebooted a second time at 22:30.


### Third attempt, our sm_61 build of the tag (22:36)

After the second reboot, same flags, the binary from [build/build-sm61.sh](build/build-sm61.sh), alone on the card.

11. READY after about 7 s with the same load lines, 562 MiB free ([logs/f1-src61-engine.log](logs/f1-src61-engine.log)).
12. The same request. **No token in 300 s.** Same 99 percent utilisation, 0 percent memory activity, 125 W, no disk reads.
13. Stack ([logs/f1-src61-stack.txt](logs/f1-src61-stack.txt)): this build gets past the embedding kernel. The main thread waits in `Model::Impl::layer` -> `cudaEventSynchronize`, three samples in a row. The libcuda frames under it are the same wait loop as in the shipped binary's stack.
14. 22:42 stopped by the harness. Card 0 wedged a third time.

**What this shows.** On this box the v0.2.39 DeepSeek engine does not generate, shipped or built from source for sm_61. The model loads, the first forward pass starts, and the GPU never finishes its first piece of work. Three out of three. So the single-architecture build is not a fix here, unlike the Muse-Glimmer case this morning.

**What it does not show.**
- Whether the cause is Strata, the driver stack here, or the two together. This bench runs nvdriver, an open-source kernel driver, under NVIDIA's 580.178.04 libcuda. We have no run on NVIDIA's own driver. Both stacks end in the same libcuda wait loop, with 562 MiB of VRAM left free. A small second CUDA program also hung on the same card in the first attempt, before any request. "Something this engine does with the card nearly full, on this driver" is as far as the evidence goes.
- Whether a GTX 1080 Ti on NVIDIA's driver has the problem.
- Which part of the first forward pass stalls the card. The engine's unit test and Strata's other engines (Qwen4, Muse-Glimmer, the v0.2.13 DeepSeek engine) all run on this driver.

**Our mistakes, for the record.**
- The VRAM probe. A second CUDA context on a card with 562 MiB free was a bad idea, and the harness left it running when it timed out. Removed ([harness/bench.py](harness/bench.py) no longer calls it; the health probe in [harness/window.sh](harness/window.sh) runs only while the card is empty).
- The download took about 1.5 hours longer than it had to. A restart of the download script left the first script's retry loops alive, so two `curl -C -` processes appended to each of four shards. The files came out about twice their size. We caught it from the sizes, deleted the four shards and fetched them again with one writer per file ([model/fetch2.sh](model/fetch2.sh)). All final files pass sha256.

## Against our 12-16 numbers and the published ones

| | Model build | Hardware | Decode, no drafter | Decode, DSpark | Prompt reading |
|---|---|---|---:|---:|---:|
| Ours, 12-16, Strata v0.2.13 engine, our sm_61 build | IQ2_XXS pruned to 192 experts a layer, 72 GB | 2x GTX 1080 Ti, 64 GB RAM | 9.34 tok/s | 7.00 tok/s | 42 tok/s at 389 tokens |
| **Ours, tonight, Strata v0.2.39 shipped engine** | IQ1_S, 1.50 bpw, full 384 experts, 96.7 GiB | 1x GTX 1080 Ti, about 39 GB RAM free | **hangs on the first request (source build too)** | not reached | not reached |
| Strata v0.2.39 notes | 1.25 bpw (not public) | RTX 3060 12 GB | 24 to 32 tok/s | 31 tok/s | 236 / 310 tok/s at 4K / 8K |
| Strata v0.2.39 notes | 1.25 bpw (not public) | Tesla V100 32 GB | 20 to 23 tok/s | 19 to 29 tok/s | 433 / 633 / 845 tok/s |
| Strata v0.2.39 notes, old 1017 engine | | RTX 3060 12 GB | 4.1 tok/s | 4.2 to 4.8 tok/s | 201 / 273 tok/s at 4K / 8K |

The published rows are copied from the v0.2.39 release notes; we did not check them. Niko's post says they were "tested mostly on systems with 64GB or 32GB of system memory and a BF16 PLE table", and that most of the list had experts on SSD. Our run will differ from them in four ways: a larger build (1.50 against 1.25 bpw), the Engram table at IQ4_NL instead of BF16, a Pascal card, and less free RAM on the one-card test. The release notes list no Pascal number at all, only the line that the 1080 Ti is supported.

## Next

Every failed try wedges the card and costs a bench reboot, which also takes our production model down for some minutes. So no more tries tonight. In order, when we pick it up:
1. Shipped binary with `--reserve-mib 1024` or more, so the engine leaves real VRAM headroom.
2. The Tesla P40 (24 GB, same GP102 chip, same driver) arrives tomorrow. If the same engine generates there, the 1080 Ti problem is about the nearly full card. If it hangs there too, it is Pascal on this driver.
3. `CUDA_MODULE_LOADING=EAGER`, and the engine's zero-copy and RAM-store switches one at a time.
4. A report to Strata with these logs, and to nvdriver if it points there.

If one of them generates, the full list is scripted: median of 5 x 256 greedy tokens, the 12-16 prompt, prefill at 4,096 and 16,384 tokens, drafter on and off, then two cards ([harness/sequence.sh](harness/sequence.sh), [harness/run2.sh](harness/run2.sh)).

## Files
- [build/](build/): `cuobjdump` listing of the shipped binary, its `BUILD.json` and component manifest, our two build scripts.
- [harness/](harness/): prompt builder, the serve-mode driver, the card 0 window script (holds our second Qwen4 on card 0 off for the window, never touches card 1), the two-card script, the run order, the milestone log.
- [logs/](logs/): engine logs and results of the attempts (`smoke0` first, `smoke1` on the wedged card, `s1-alone` after the first reboot, `f1-src61` our source build after the second), the stacks of the hung processes, the temperature and memory trace, the unit test outputs, the driver log excerpt.
- [model/](model/): download scripts and logs (both passes), the sha256 check.

Paths are the bench's own (`/home/dino/...`). The LAN address in health-check lines is replaced with `<lan-ip>`. Launcher step lines are stripped from the logs. The model files are not included; get them from the ISTA-DASLab repo.
