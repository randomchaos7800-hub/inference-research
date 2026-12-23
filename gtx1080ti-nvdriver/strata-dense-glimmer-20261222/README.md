# Strata 0.2.38 dense: Muse Glimmer 1.5 30B on 2x GTX 1080 Ti

Measured 2026-12-22 on cha0tikbench (i7-9700K, 62 GB RAM, two EVGA GTX 1080 Ti 11 GB, PCIe 3.0 x8/x8, nvidia_rs). Card 0 is PCI `0000:01:00.0` (qwen4-play, port 8041). Card 1 is `0000:02:00.0` (production, port 8040).

Release: Niko1221/Strata v0.2.38 (2026-12-22 08:24 UTC). Engine `strata-glimmer 0.1.90`, source commit `91eb3c22e7e3986030e2304a5d6c77d7672c3494`. Isolated tree `~/engines/strata-0238/` on the bench. `strata update` was not run. The production binary was not replaced.

These speed numbers are **not** from the shipped CUDA 12 fat binary. That package's cubins are sm_70, sm_75, sm_80, sm_86, sm_89, and sm_90 only. A one-token probe of the shipped `strata-glimmer` on card 0 loaded the weights (`arch=pascal`, rank 0 device bytes 8576607052, 7.99 GiB, ctx 4096) and then exited:

```
FAIL glimmer_gemv_q8_1 failed for qtype=42 K=6656 N=4096 T=1
```

GGUF type 42 is this engine's Q2_0. The numbers below are a local rebuild of that same commit with `-DCMAKE_CUDA_ARCHITECTURES=61` (gcc-14, CUDA 12.9). Binary `~/engines/strata-0238/build-sm61/strata-glimmer`, sha256 `f77d67d14953bd563b88d7081eba3ebc7f1a27046b4747b58c5ebf6fc7852897`. nvcc warned that offline compilation below sm_75 will be removed. The cubins in this binary are sm_61.

## Result

Model: ISTA-DASLab `Muse-Glimmer-1.5-30B-GSQ-RCO-IQ2_XS.gguf`, 10989277440 bytes, sha256 `06ad2611f6118d314d478f52d9b99bc74e58e6185b6f7fe923e3d97ce81f9484`, pinned revision `50d3ef7c9a9df569ab7ada95cb9bd816bb9279e1`. Drafter: `dflash-Muse-Glimmer-1.5-30B-Q4_K.gguf`, 1645665280 bytes, sha256 `c3e5501f312c505bd77debe4094e45a192aa7b06ec0d7e3a7a3ce0492b15d076`. Both checked out in `runs/weights.sha256`.

Greedy, `temperature=0 top_k=1 seed=1 cache_prompt=0`. Decode is the median of five 256-token generations after one warmup, `ignore_eos=1`, short ATEM prompts (reasoning strength low, about 170 tokens). Prefill is one cold prompt of 4096 tokens and one of 16384, then 64 new tokens, `cached_tokens=0`. Context is 32768. Glimmer has no `--peer-pool`. Two cards used `--gpus 2`.

| setup | decode median tok/s | the five | 4K prefill | 16K prefill | notes |
| --- | --- | --- | --- | --- | --- |
| 1x 1080 Ti, DFlash off | 12.256 | 12.909, 11.629, 12.256, 12.088, 14.548 | 89.92 | 82.54 | KV fp16, draft=0, 9.58 GiB, 68 C |
| 1x 1080 Ti, DFlash on | 3.709 | 3.584, 3.709, 3.228, 4.336, 3.733 | 89.54 | 83.00 | KV dropped to q8_0, host selector, accept 160/1388 on the median run |
| 2x 1080 Ti, DFlash off | 13.734 | 13.763, 12.761, 13.477, 13.734, 15.502 | 134.71 | 121.88 | 9.77 GiB + 9.82 GiB, 67 C / 62 C |
| 2x 1080 Ti, DFlash on | 4.622 | 4.601, 4.622, 4.029, 5.570, 4.632 | not run | not run | KV stayed fp16, host selector, accept 159/1422 on the median run. 4K, 16K, and the open sample were skipped with 51 s left on the cap |
| David's table, RTX 3060 12 GB, IQ2_XS | 43 chat, 26 plain | | | | his column, not this protocol |
| David's table, RTX 2080 Ti 11 GB, IQ2_XS | 28 chat, 28 plain | | | | DFlash did not move his 2080 Ti chat cell |

David Hendrickson (@TeksEdge) posted the release table, not a personal bench. Post `2135359707846185050`, Tue 22 Dec 2026 13:00:02 GMT. He names Strata 0.2.38, Meta's official DFlash-2, GSQ-RCO IQ2 and IQ3, and automatic hardware config. Context length is not stated. The 43 and the 28 are the "Normal chat & coding" IQ2_XS cells, zero manual settings. This run is greedy, reasoning strength low, ctx 32768, short prompts. Do not read 12.3 as a match for his 43.

Against a 2080 Ti's plain 28 tok/s, one 1080 Ti landed at 12.3. Two 1080 Tis landed at 13.7. Prefill is where the second card showed up (4K 89.9 to 134.7, 16K 82.5 to 121.9). Decode moved 12.3 to 13.7.

DFlash-2 (`--draft` plus `--draft-k 15`) loaded on both shapes and made decode slower. One card: the ready line is `draft=1(host_sel=1,ring=2080)` and `kv_global=q8_0`. The selector weights were converted to BF16 on the host. Acceptance on the five runs was 156/1433, 160/1388, 147/1607, 175/1198, 161/1371. Two cards kept fp16 KV and still used the host selector. Acceptance 158/1397, 159/1422, 143/1617, 176/1170, 158/1392. Prefill on one card did not change when the drafter was loaded. The first 64 generated tokens of the same greedy prompt match for a long prefix between draft off and draft on, then diverge. The KV type also changed on the one-card pair, so this is not a lossless check.

`cpu_ffn=0/0` and `host_mib=0.0` on every ready line. No RAM spill of the weights. RSS of the process was about 3.0 to 3.5 GiB. A spot `cudaMemGetInfo` during the one-card 32K load saw 595591168 bytes free of 11710496768 (about 0.55 GiB free). The harness's own second-process sampler failed (`string index out of range`); the device-byte lines above are the VRAM record.

One card repacked 36/265 IQ matrices into an R4 shadow (1.23 GiB). Two cards repacked 206/265 (8.97 GiB) into the headroom the split opened. The planner's `split=` line was not printed. `--gpus 2` passes the planner's byte-balanced cut in as an override, and that path does not print. Equal cards, and the two device-byte totals match. The log calls the shadow "R4 TC tiles". Pascal has no tensor cores. The repack is what this build's DP4A path consumes when it is present.

Suffix speculation stayed on (`suffix=1`) even with the drafter off. The small accept counts on the draft-off rows are that suffix, not DFlash.

No `dmesg` Xid or NVRM lines before or after (`harness/xid-before.txt`, `harness/xid-after.txt`, both empty). Peak temperature was 68 C on card 0. Nothing crossed 85 C. The 90 minute watchdog did not fire.

## Coherence

Every speculative row above was judged on the decoded text (at least 30 letters, at least 8 words, no token dominating the words). All five decode runs and both prefills on every completed arm passed. The 64-token prefill replies stayed in the reasoning channel and quoted the planted passphrase `amber-falcon-1863`. They did not finish as a one-line answer.

Open sample, one card, DFlash off, greedy, 256 tokens, `ignore_eos=0`. It still hit the length cap. After a reasoning block it switched to the user channel:

```
<|eom|><|start|>assistant to=user<|message|>The Pacific Ocean is the largest ocean on Earth, covering about 165.9 million square kilometers, compared to about 106.5 million square kilometers for the Atlantic Ocean. The main reason is geogr
```

The two-card DFlash-off sample is the same shape (Pacific larger, areas in the same range) and was also marked readable. The two-card DFlash-on open sample was the one skipped for time. Its five 256-token decode runs were still marked readable, and decode0 starts with the same Pacific explanation inside the reasoning channel.

## David's setup

He is relaying the v0.2.38 release notes. Quant in the cells we are comparing: GSQ-RCO-IQ2_XS. Drafter: Meta's official DFlash-2, on by default where the catalog allows it (the catalog gates that to about 12 GiB usable). Version: Strata 0.2.38 / strata-glimmer 0.1.90. Context: not stated. Sampling: the release "Normal chat & coding" column, described as zero manual settings. An 11 GB 1080 Ti is under that 12 GiB gate. On this box the drafter did load when asked, with the selector on the host, and it cost decode speed.

## How it was run

Phase A did **not** call `bench-gpu take`. That command stops `llama-qwen4.service` as well as `qwen4-play`. Card 0 was taken by stopping only the user unit `qwen4-play`, then launching through `rmapi_namespace_launcher.py` with `--gpu-node 0` only. Production on card 1 stayed up. Health after the play stop and again at the end of phase A was `"loaded": true`.

Phase B was `~/bin/bench-gpu take grok glimmer`, then the same harness with `--gpus 2` and both namespace nodes. Measurement cap was 11 minutes after the take so restore could finish inside 15 minutes of production downtime. That cap is why the two-card DFlash arm has decode only.

Commands and the harness are in `harness/`. Per-run `result.json` files are in `runs/`. Ready lines and device bytes are in `runs/*/engine.log`.

## Downtime

Production down means from `bench-gpu take` until port 8040 reported `"loaded": true` again.

| window | start | 8040 loaded again | seconds |
| --- | --- | --- | --- |
| phase A, card 0 only | play stopped 09:36:53 | production never stopped | 0 |
| phase B, both cards | take 09:55:48 | 10:06:24 | 636 |

Play (port 8041) was down for the whole window, 1771 seconds, and was back with `{"status":"ok"}`. An earlier probe of the shipped binary, before this window, stopped play for about 37 seconds and left production up. That probe is `runs/official-probe/`.

Production binary before and after: `/home/dino/engines/strata/build-q4lite/strata`, sha256 `a981ab20644b737425918563e9b3bbb8d1663a2043547db4b5c00aa124d48459`. Owner after restore: `serving qwen4 on strata (card 1, port 8040) 2026-12-22T10:05:59-08:00`. Bench drive had 304 GB free at the end. Nothing was pruned.

## Not posted

Draft reply to David is in the job report. It was not posted on X or GitHub.

## Follow-up, same day: sm_61 in the CUDA 12 arch list (upstream PR branch)

Folder `pr-sm61-arch-list/`. Branch `glimmer-cuda12-sm61` of randomchaos7800-hub/Strata, commit `c3c63875a3cf379bc357585ae3069314c7c688ed`, on upstream main `dcdffb052`. The change adds `61` to the CUDA 12 architecture list of `strata-glimmer` (standalone CMake default and `tools/packaging/glimmer/build.py`). Nothing else.

Built on cha0tikbench with the project's own packager, CUDA 12.9.86, g++ 14.4.0: `python tools/packaging/glimmer/build.py --backend cuda --variant cuda12` (`build-all.sh`, `build-all.log`). `verify_pkg.py` reported "glimmer package ok". Binary sha256 `f5c7293900f2e42d1328a69da50c1418bf98609cff21367999154c71413c6928`, 291,918,384 bytes. The shipped 0.1.90 binary is 265,760,376 bytes.

The same tree built with the old list (`--cuda-archs "70;75;80;86;89;90"`) gives 18 cubins. All 18 are byte-identical in the new build. The new build adds three sm_61 cubins and nothing else (`cubins/base.sha`, `cubins/pr.sha`).

Card 0 only (GTX 1080 Ti, PCI 0000:01:00.0). Production on card 1 stayed loaded the whole time. `qwen4-play` was stopped for 448 s, 14 s and 601 s and came back `{"status":"ok"}` each time (`harness/milestones.log`).

| check | result |
| --- | --- |
| shipped 0.1.90 binary, `--ctx 4096 --max-tokens 1 --ids 200000 --no-tc16` | rc 1, `FAIL glimmer_gemv_q8_1 failed for qtype=42 K=6656 N=4096 T=1` (`runs/A-shipped/`) |
| PR package, same command | rc 0, one token (`runs/B-pr/`) |
| PR package, ctx 32768, greedy, 5 x 256 | median 12.239 tok/s (12.466, 12.005, 12.239, 10.649, 14.022), prefill 90.20 tok/s at 4K and 82.83 at 16K, needle recalled both times, 68 C peak (`runs/pr-1card/`) |
| same-day ABBA decode, A = this morning's sm_61-only build, B = PR package | A1 12.249, B1 12.266, B2 12.244, A2 12.308 (`runs/abba-*`) |
| `glimmer_unit_tests`, sm_61 build of the branch, default | rc 1, stops at `glimmer_unit_tests.cu:2158` ("Expected ActBufFormat::MxFp8, NvFp4Lt, Fp8, Bf16, or Fp16 after Q4_K T=32") after 8 passes (`runs/unit-tests/`) |
| same with `GLIMMER_SM61_DP4A=0` | rc 0, "ALL TESTS PASSED" (`runs/unit-tests-dp4a-off/`) |

The four ABBA arms produced the same text on all seven requests. The first PR-package run (`runs/pr-1card/`) did not: 5 of its 8 requests diverge from the ABBA text partway through. Same binary. That load repacked 35 IQ matrices into the R4 shadow (1.11 GiB). The ABBA loads repacked 36 (1.23 GiB). The amount depends on free VRAM at load, and the greedy output moves with it.

The unit-test stop is an assertion on the activation buffer label. On sm_61 the engine's DP4A branch for Q4_K leaves that label `Invalid`, which the assertion does not list. With the branch off, every test passes on this card. It is not touched by this branch.

## Follow-up, same day: why decode is slow on Pascal, and a suffix-lookahead fix

Folder `pascal-perf/`. Everything here is card 0 only (one GTX 1080 Ti), one process per run through `run_exp.sh`, `strata-glimmer --model ... --ids PROMPT.ids --max-tokens N --temp 0 --ctx 32768`. Plans are `exp/plan*.txt`, prompts are `exp/*.ids`, each run has `exp/NAME/{cmd.txt,stdout.txt,stderr.txt}`.

Correction to the section above: the run that repacked 35 matrices instead of 36 and gave different text was disturbed. `qwen4-play-watch.timer` on the bench retried starting the play service on card 0 every 15 to 30 s during the window. From 12:00 the harness holds that service off with its `.disabled` flag. In the 80 controlled runs after that, every load repacked 36 matrices and the same binary and prompt always gave the same tokens. Runs before 12:00 (`p1` to `p5`) stand for their speed numbers but not for text comparisons. `p5-c3-*` failed with out of memory at load because the play service had taken the card.

Where the time goes at one token per step (`p1-prof`, `--profile-ops`): 66.8 ms per token. FFN gate and up 33.4 ms, FFN down 16.9, q/kv/gate 7.8, attention out 3.5, LM head 3.4, attention 1.9. The GEMVs read 8.28 GB of weights per token at 89 to 230 GB/s by quant type. IQ2_S is the slowest (89 GB/s) and 22 percent of the time. hwmon during decode (`p3-clocks.txt`): core about 1800 MHz, memory 5508 MHz, 99 percent utilisation, 240 to 257 W at a 250 W cap. The card is flat out.

What did not matter for one-token decode: the R4 repack on or off (14.89 against 14.94 tok/s), more of it at ctx 4096 (14.87), `GLIMMER_SM61_DP4A=0` (14.87), `-maxrregcount` 32, 48 or 64 (14.76, 14.84, 14.78).

What did: the suffix lookahead. It is on by default. One forward at verify width 1, 2, 4, 8, 16 costs 68, 108, 184, 336, 656 ms on this card (`p4`, `p5`, timer in a test build). The standalone loop opens 16 wide on any 4-gram hit, and on prose most of those rounds accept 0 to 2 tokens.

Fix tried: on Pascal, under `--suffix auto`, open a suffix run 4 wide and go wide only right after a fully accepted round. Branch `glimmer-pascal-suffix-probe` of randomchaos7800-hub/Strata. Same-day ABBA, A = upstream main `dcdffb052`, B = the branch at `36e549948`, both built for sm_61, greedy, 256 tokens (`plan9.txt`, `p9-*`):

| prompt | A1 | B1 | B2 | A2 | B over A |
| --- | --- | --- | --- | --- | --- |
| d0 prose | 12.77 | 14.41 | 14.38 | 12.77 | +12.7% |
| d1 prose | 11.68 | 14.69 | 14.68 | 11.62 | +26.1% |
| d2 prose | 12.17 | 14.00 | 14.03 | 12.24 | +14.8% |
| d3 prose | 12.07 | 14.09 | 14.09 | 12.11 | +16.5% |
| d4 prose | 14.49 | 14.88 | 14.89 | 14.49 | +2.7% |
| copy (code edit, repeat the function) | 16.15 | 18.11 | 17.91 | 16.24 | +11.2% |
| c1 (list to JSON) | 9.67 | 13.85 | 13.81 | 9.74 | +42.5% |
| c2 (repeat a paragraph) | 18.22 | 18.14 | 18.07 | 18.36 | -1.0% |

Geometric mean +15.0 percent. Token ids identical between A and B and between repeats on every prompt. Cold 4,096-token prefill, A B B A: 90.10, 90.01, 90.04, 90.11 tok/s. The 64 tokens after that long repetitive prompt: 11.66 and 11.59 on A, 11.44 and 11.30 on B (2.4 percent slower). At temperature 0.7 both arms ran 12.86 to 12.95 with identical tokens (the suffix loop does not run there by default). On B, `--suffix 1` gives A's speed and tokens (9.67 on c1, 11.68 on d1) and `--suffix 0` gives 14.81. An earlier ABBA of the first commit `7413e6d91` is `plan6.txt` (+15.3 percent, same pattern). `plan10.txt` reran the eight prompts on the final commit `651aff983` (same tokens, 14.39, 14.71, 14.03, 14.07, 14.86, 18.03 on the first six) plus the unit tests (15 passes with `GLIMMER_SM61_DP4A=0`).

Prefill was checked and left alone: `gemmbench.cu` times the two cuBLAS calls a tiled prefill could make. At T=256 the FP16-input `cublasGemmEx` the engine uses runs at 6.3 to 6.9 TFLOP/s, `cublasSgemm` at 5.1 to 6.7 (`p7-gemm-*`).

DFlash-2 was 3x slower this morning for the same reason the lookahead hurts: a 16-wide verify costs 9.7 single steps and a round yields about 2.7 tokens.

Against the RTX 2080 Ti's 28 tok/s in the release table: same T=1 kernels, 4352 cores against 3584, and Turing's per-core integer rate is roughly 1.5 times Pascal's. 14.9 x 1.21 x 1.5 is 27. With the lookahead out of the way the 1080 Ti is about where these kernels should put it. That last step is an estimate, not a measurement.

## Follow-up, same day: sm_61 kernel work, rerun independently

The kernel changes are by Neon (Gemini), working from the profile above. Its notes and patches are in `pascal-perf/neon/`. Everything below is my own rerun, not Neon's numbers.

Branches on randomchaos7800-hub/Strata, all on upstream main `dcdffb052`:
- `glimmer-sm61-iq2-t1` (T): faster IQ2_S and IQ2_XS single-token GEMV on sm_61. 2 files, +185 -7.
- `glimmer-sm61-wide-verify-v2` (W): T plus a shared-memory wide verify for T = 2 to 16. 6 files, +590 -8 on top of T.
- `pascal-combined` (K): W plus the suffix probe.
- `glimmer-ut-pascal-actbuf`: one assertion in `glimmer_unit_tests.cu`.

Why wide verify was slow, from Neon's notes: the 3-column GEMV has every warp read each activation column from global memory with a 22.5 KiB stride, which does not fit GP102's 24 KiB L1. The new kernel stages the activations in shared memory, decodes each weight block once and dots it against up to 8 columns.

Four arms, one GTX 1080 Ti, greedy, 256 tokens, ctx 32768, defaults, order A T W K K W T A (`exp/plan13.txt`, `p13-*`). A = main. Decode tok/s, both repeats:

| prompt | A main | T | W | K |
| --- | --- | --- | --- | --- |
| d0 prose | 12.88 12.81 | 15.76 15.70 | 18.27 18.20 | 19.09 19.09 |
| d1 prose | 11.61 11.62 | 13.71 13.72 | 18.90 18.90 | 20.96 20.91 |
| d2 prose | 12.28 12.25 | 14.88 14.84 | 18.06 18.07 | 19.11 19.11 |
| d3 prose | 12.07 12.10 | 14.63 14.51 | 18.22 18.22 | 19.31 19.28 |
| d4 prose | 14.48 14.50 | 18.50 18.34 | 19.07 19.10 | 19.19 19.20 |
| copy (code edit) | 16.28 16.43 | 17.51 17.78 | 36.01 36.13 | 37.45 37.45 |
| c1 (list to JSON) | 9.71 9.68 | 10.54 10.56 | 20.55 20.56 | 24.48 24.44 |
| c2 (repeat paragraph) | 18.31 18.27 | 19.93 20.10 | 37.97 38.03 | 37.41 37.20 |

Geometric mean over A: T +16.7 percent, W +68.7, K +78.7. K over W +5.9. **The token ids are identical in all four arms on all eight prompts**, and between repeats.

`--suffix 0` (one token per step), d0 and c1: A 14.8, T 19.0 to 19.1, W 19.0 to 19.1, same tokens. Cold 4,096-token prefill: 89.8 to 90.0 tok/s in every arm. The 64 tokens after that prompt: A 11.3 and 11.6, T 12.9 and 13.1, W 20.4 and 20.4, K 19.5 and 19.6, same tokens.

Still true in every arm, main included: with the lookahead on, the tokens are not the same as with `--suffix 0` on prose (first difference at token 49 on d0, 68 on c1). A wide verify is not bit-identical to a single step. The four arms agree with each other because they share that behaviour. Neon is looking at where the two paths part.

An earlier rerun of Neon's first, unsplit patch is `plan11.txt` (`p11-*`): default geomean +67 percent, `--suffix 0` +28.7 percent with identical tokens, but with the lookahead on its tokens differed from main on 6 of 8 prompts. The split v2 above does not have that difference. DFlash-2 on that build, d0: `--draft-k 15` 3.56 on main and 11.70 patched, `--draft-k 8` 6.25 and 14.19, `--draft-k 4` 8.38 and 18.96. No drafter (18.05) is as fast as the best of those, and the drafter forces the KV cache to q8_0 on one card.

Unit tests on the card (`p13-ut-*`, `p14-*`): with `GLIMMER_SM61_DP4A=0`, T passes 16, W and K pass 17 (Neon's new parity tests included). In default mode all of them, and main, stop at the old assertion at `glimmer_unit_tests.cu:2158`. The branch `glimmer-ut-pascal-actbuf` allows the Pascal DP4A path there, and with it main's suite passes all 15 in default mode and with the switch off (`p14-utfix-*`; `p14-utmain-default` is main failing in the same window).

Other architectures: `cubincmp.py` compares extracted cubins kernel by kernel. For Neon's first patch, built for sm_70 to sm_90, 12 existing `k_r4_dp4a_gemv` kernels per architecture changed and some kernels were renamed. So that patch was not a no-op off Pascal. The same check on the split branches is pending.

### The before/after video run

`pascal-perf/video/`. Same prompt, greedy, 500 tokens, engine in `--serve` mode, one warmup first. A = main for sm_61: 11.40 tok/s. K = `pascal-combined` `9b6cb3f7d`: 19.19 tok/s. The 500 token ids are identical (`before.json`, `after.json`). The casts are the raw terminal recordings.

## Final stack, rerun independently (15:25 to 16:05, `exp/plan17.txt`, `p17-*`)

Neon's reviewed patches (`neon/neon-A2.patch`, `neon-B2.patch`, `neon-C.patch`), committed on randomchaos7800-hub/Strata:
- T = `glimmer-sm61-iq2-t1` `bbcc054dd` (IQ2_S / IQ2_XS single-token GEMV, 2 files, +219 -7)
- W = `glimmer-sm61-wide-verify-v2` `3dac22c1d` (T + shared-memory wide verify, 6 files, +577 -4 on T)
- C = `glimmer-sm61-lossless-verify` `d8625dbea` (W + wide verify bit-identical to single steps, 2 files, +109 -29 on W)
- K = `pascal-combined-v2` `18959b9de` (C + the suffix probe)
- A = upstream main `dcdffb052`

One GTX 1080 Ti, greedy, 256 tokens, ctx 32768, defaults, order A T W C K K C W T A. Decode tok/s, both repeats:

| prompt | A main | T | W | C | K |
| --- | --- | --- | --- | --- | --- |
| d0 prose | 12.78 12.77 | 15.53 15.49 | 17.87 17.88 | 17.85 17.85 | 18.74 18.73 |
| d1 prose | 11.68 11.63 | 13.49 13.55 | 18.59 18.57 | 18.38 18.40 | 20.58 20.56 |
| d2 prose | 12.25 12.18 | 14.61 14.66 | 17.73 17.72 | 18.13 18.15 | 18.71 18.72 |
| d3 prose | 12.12 12.06 | 14.33 14.33 | 17.85 17.85 | 18.25 18.27 | 19.27 19.29 |
| d4 prose | 14.48 14.49 | 18.05 18.06 | 18.70 18.67 | 18.51 18.52 | 18.88 18.88 |
| copy (code edit) | 16.33 16.39 | 17.63 17.45 | 35.37 35.41 | 36.36 36.50 | 37.61 37.77 |
| c1 (list to JSON) | 9.68 9.64 | 10.45 10.50 | 20.17 20.16 | 19.94 19.98 | 23.03 23.00 |
| c2 (repeat paragraph) | 18.46 18.30 | 20.01 19.48 | 37.24 37.34 | 38.24 38.31 | 37.64 37.66 |

Geometric mean over main: T +15.3 percent, W +65.6, C +67.0, K +76.2. Prose mean 12.64 on main, 19.24 on K.

Tokens:
- A, T and W give identical token ids on all eight prompts (default settings).
- C and K give identical token ids to each other.
- C differs from W on 6 of 8 prompts (first difference at token 40 to 177). That is the point of C: with C, the default output equals the same build's `--suffix 0` output on all eight prompts (0 differences in 2,014 tokens, also for K). On main it does not (first difference at token 24 to 208 on every prompt).
- C's `--suffix 0` output is not main's `--suffix 0` output on 7 of 8 prompts. C stops using the R4-repacked copies on Pascal and changes the attention split layout, so the float sums are taken in a different order. Both are valid evaluations of the same model. So: T and W keep main's tokens exactly; C trades that for a lookahead that cannot change the answer.

`--suffix 0` mean over the eight prompts: main 14.80, C 18.71, K 18.70. Cold 4,096-token prefill: A 90.20, T 90.03, W 90.16, C 88.93, K 89.08 tok/s (C costs about 1.3 percent of prefill, one run each). The 64 tokens after it: 11.57, 12.81, 19.84, 20.53, 19.78, same tokens in all arms. `--profile-ops` at T=1: 67.1 ms per token on main, 53.1 on C; IQ2_S 88.8 to 180.2 GB/s, IQ2_XS 120.7 to 151.7. Device memory 9.58 GiB on main, 8.34 GiB on C (no R4 shadow). DFlash-2 on K: `--draft-k 15` 10.75, `--draft-k 4` 17.34. Still no faster than no drafter.

Unit tests on the card: T 16, W 17, C 18 passes with `GLIMMER_SM61_DP4A=0`. The full stack merged with the assertion fix (`pascal-combined-v2-utfix` `87c3a6e5b`) passes all 18 in the default mode too (`p17-ut-fU-default`).

The before/after video was recorded from the earlier `pascal-combined` `9b6cb3f7d` (T + W + probe, without C), which is why its 500 tokens are identical to main's.

## Upstream PR #10799 on the same card (16:05 to 16:18, `exp/plan18.txt`, `p18-*`)

Niko1221/Strata#10799 head `a05172a538144e5bedb8a6f411796eb07ac24a7b`, built with `-DCMAKE_CUDA_ARCHITECTURES=61`, against main `dcdffb052` built the same way. It builds for sm_61 (its two Volta source files included) and runs.

| check | main | #10799 |
| --- | --- | --- |
| `--ctx 4096 --max-tokens 1 --ids 200000 --no-tc16` | exit 0 (sm_61 build) | exit 0, no `glimmer_gemv_q8_1` failure |
| 5 prose prompts, 256 tokens, greedy, defaults, A B B A | 12.90/12.84, 11.64/11.65, 12.28/12.28, 12.10/12.05, 14.50/14.51 | 12.88/12.81, 11.63/11.64, 12.26/12.25, 12.02/12.11, 14.52/14.50 |
| median of the five | 12.28 | 12.25 |
| code-copy prompt | 16.46 | 16.26 |
| `--suffix 0`, d0 | 14.87 | 14.85 |
| cold 4,096-token prefill | 90.16 | 90.08 |
| 64 tokens after it | 11.49 | 11.51 |

Token ids are identical to main on every run. On Pascal #10799 is neutral: same speed, same output. `glimmer_unit_tests` from its head: default mode stops at the same assertion as main (`glimmer_unit_tests.cu:2158`, 8 passes before it); with `GLIMMER_SM61_DP4A=0`, "ALL 19 SELECTED TESTS PASSED" (16 pass, 4 skip). The shipped-package qtype-42 failure is a missing sm_61 cubin and is not something #10799 changes: its CUDA 12 architecture list is still `70;75;80;86;89;90`.

`plan19.txt` (`p19-*`, 16:24 to 16:37) repeats the #10799 run on its newer head `511319736560b84c8d7b16f2063c5aa02b780ca8`: five prose prompts 12.82/12.81, 11.64/11.57, 12.29/12.26, 12.07/12.03, 14.48/14.48 (median 12.28) against main's 12.77/12.82, 11.68/11.66, 12.23/12.25, 12.03/12.06, 14.48/14.44 (median 12.24). Code copy 16.21 against 16.31, `--suffix 0` 14.84 against 14.83, cold 4K prefill 90.22 against 90.21. Token ids identical to main on every run. Unit tests: default stops at line 2158 after 8 passes, `GLIMMER_SM61_DP4A=0` gives "ALL 20 SELECTED TESTS PASSED" (16 pass, 5 skip).
