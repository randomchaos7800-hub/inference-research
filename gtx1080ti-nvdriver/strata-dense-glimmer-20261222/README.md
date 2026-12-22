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
