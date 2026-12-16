# STQ-Trellis experts on Pascal: worth stealing for DeepSeek 1214 on two GTX 1080 Ti? -- 2026-12-16

**Question:** Basalt (a Blackwell-only engine) ships "STQ-Trellis" packs for DeepSeek-V4.1-Flash: routed experts quantized one by one at 1.50 to 4.00 bits per weight, with lower KL divergence than the i-quant packs at a smaller size. Would that format make our DeepSeek setup (Strata's DeepSeek engine, 1214 pruned to 192 experts per layer, two GTX 1080 Ti, 64 GB of RAM) faster or better?

**Answer: no-go on this box, decided by measurement before building a pack.**
- Our decode is limited by the CPU, not by bytes. Each token, the CPU computes about 108 experts (the ones that do not fit in VRAM) and spends about 67 of the 107 ms on them. Only 6 ms of that is waiting for disk.
- STQ shrinks the bytes, but each expert costs about **twice as much CPU time** to compute. Basalt's own AVX2 kernel on our i7-9700K takes **1.04 ms** per expert (7 threads). The pack's current formats take 0.50 ms (IQ2_XXS), 0.60 ms (IQ1_M, the same size as STQ at 1.75 bpw) and 0.53 ms (IQ2_XS).
- On the GPU, our own sm_61 STQ kernel takes **183 µs** per expert. The engine's IQ2_XXS kernel takes 37 µs. We did not tune our kernel, so this gap is an upper bound.
- Projected warm decode with an all-STQ 1.75 bpw pack: about **6.5-8 tok/s**, against 9.34 today. So we stopped after Stage 1, as planned for this outcome. No STQ pack was made, and no end-to-end, perplexity or KLD run was done.
- The quality side could not be tested here either. A real STQ pack has to be quantized from the original weights with calibration data. Sushi's encoder, which made the published packs, runs only on Apple Metal. Basalt itself has no quantizer, only a packer for STQ files that are already quantized.

## What STQ-Trellis is
Read from Basalt commit `f6cca213` (MIT) and Sushi commit `b2fe4540` (MIT). Basalt pins Sushi at `1334bb2d`, and the codebook constants are the same there.

- **Underneath, it is EXL3.** EXL3 is ExLlamaV3's trellis format, based on QTIP. Each weight matrix is `W = diag(suh) · H · inner · H · diag(svh)`, where `H` is a 128-point Hadamard rotation on both sides and `suh`/`svh` are fp16 sign and scale vectors. `inner` is made of 16x16 tiles. Each tile is a tail-biting trellis: a bit stream of `n` 16-bit words, where every weight reads a 16-bit window that slides along the stream.
- **What PAIR1 changes is the codebook.** One 16-bit window decodes to *two* weights:
  - `p = cw * mult` (32-bit, wrapping);
  - `w0 = halfsum(p & mask0)`;
  - `w1 = halfsum(rotl(p, rot) & mask1)`;
  - `halfsum` adds the word's two fp16 halves, then scales by 4096.

  The masks leave each half a tiny fp16 number. There is one `(mult, rot, mask0, mask1)` row per rate. Rates are even `n` from 24 to 64 halfwords per tile, which is n/16 = **1.50 to 4.00 bpw in 0.125 steps**. Tiles are stored pair-major (`[OT/2][IT][2][n]`), so a 32-row output band reads one contiguous run.
- **What "mixed-bitrate per expert" means.** Basalt's v8 layout stores each expert's own `(gate/up type, down type, offset, bytes)`, so a pack can give every expert its own rate and pack the experts tightly. The rates come from a JSON rate plan (`exls-rate-plan-1`) given to Sushi's encoder. The plan can set the gate/up and down rates per expert, per layer. The code we read does not show how the published plans were chosen. The published "FullLoopCoda" pack is per layer: layers 0-23 at 1.75 bpw, layers 24-39 from a 2.7 bpw source (`stq_pack.py --hybrid full-loop-coda`).
- **How the encoder works** (Sushi `docs/encoder.md`): ExLlamaV3's procedure re-implemented. Calibration captures give each expert a Hessian. Then LDLQ rounding (GPTQ-like) in the rotated basis, and a plain Viterbi search with tail-biting pinning per tile. That search runs on a Metal GPU (about 15 µs per tile on an M5 Max). The gain over i-quants comes from this pipeline (trellis + Hessian-aware rounding), which EXL3 already has. The codebook itself barely matters: Sushi's own table puts PAIR1 between -1.1% and +3.3% MSE of EXL3's MCG codebook at 1.5-4 bpw (`docs/usage-stq.md`). PAIR1 exists to make the GPU decode cheap (one multiply per two weights), not to improve quality.
- **Basalt's quality numbers** (`docs/precision/deepseek41.md`). These are for the 1017 model, all 384 experts, KLD against BF16 on their hardware, not ours:

  | Pack | KLD | Top-1 |
  |---|---:|---:|
  | STQ-1.75bpw-Q8Trunk (121 GiB active) | 0.2153 | 86.2% |
  | UD-IQ2_XXS | 0.2408 | 85.2% |
  | UD-IQ1_M | 0.2779 | 83.9% |
  | STQ-FullLoopCoda (2.14 bpw) | 0.1518 | 88.6% |

  The STQ packs also have a Q8_0 trunk, so the gap is not the experts alone.

## Attribution
- Basalt, MIT, Copyright (c) 2026 Jesús Gulfo, <https://github.com/jesdga95/basalt>, commit `f6cca213a1edadd10463e826989e29a6a515d859`. Files read: `tools/convert/stq.py` (the numpy reference), `tools/convert/stq_pack.py` (the packer), `src/kernels/cpu/stq_pair_{cpu,avx2,avx512}.cpp`, `include/basalt/kernels/cpu/exl3_cpu.hpp`, `docs/precision/{exl3,deepseek41}.md`, `docs/models/deepseek41.md`, `docs/basalt-file-changelog.md`, `THIRD_PARTY_LICENSES`.
- Basalt's `THIRD_PARTY_LICENSES` credits the STQ parts to **Sushi** (MIT, Copyright (c) 2026 Theinruj Toranavikrai, plus David Dalcu for the mlx-serve parts; <https://github.com/beamivalice/sushi>, commit `1334bb2d5f65d4ee8344d8259c5d97b402fb4a01`). Credited: the PAIR1 weight format, the `PAIR1_ROWS` / `w15Pairs` / `w16Pairs` constants, and the pair-major tile order (`tensorCorePerm` / `tileMajorInverse`) from `src/exl3/expert_exl3.zig`, plus the parity fixtures. We checked that `PAIR1_ROWS` is in `src/exl3/expert_exl3.zig` at that commit.
- The trellis format and the EXL3 reader parts come from **ExLlamaV3** (MIT, turboderp, <https://github.com/turboderp-org/exllamav3>; Basalt pins commit `bd1f5191`). Sushi's NOTICE says its `src/exl3/` and encoder re-implement ExLlamaV3's format and quantizer procedure without copying code. ExLlamaV3's trellis follows QTIP (Tseng et al., 2024).
- What we took. Basalt's AVX2 PAIR1 kernel (`stq_pair_avx2.cpp`), vendored with only its includes and one log call changed. A port of its scalar reference and activation prep. Sushi's constants, through Basalt. Both MIT licence texts are in the branch at `third_party/basalt-stq/NOTICE.md`. The GPU kernel is ours: Basalt's GPU PAIR1 path uses sm_80+ tensor-core MMA and cannot run on Pascal.
- Both repositories were cloned to `/home/dino/work/basalt-src` on cha0tikhome, read, and not built. Nothing from them was run as root.

## Stage 1: feasibility
**Where our decode time goes**, from the 12-16 no-drafter logs ([../dspark-mre-20261216/logs/r3-A-none.log](../dspark-mre-20261216/logs/r3-A-none.log)), 1214 pruned-192, 9.34 tok/s:
- 107 ms a token.
- 240 expert calls a token. 131 run on the GPUs (1,216 of the 7,680 experts sit in VRAM). **108.5 run on the CPU lane** (7 threads): 105.5 found in the RAM store, 3.0 read from disk.
- The CPU lane takes **67 ms a token**, of which 6.3 ms is waiting for the disk.
- The 1214 pack is already mixed-precision per layer: gate/up/down in IQ1_M (1.75 bpw), IQ2_XXS (2.06) or IQ2_XS (2.31). That is 66.0 GB of experts, 1.94 bpw on average.

**So the most a smaller format can buy is about 6 ms a token** (the disk wait), plus a few more experts fitting in VRAM. Anything that makes a CPU-lane expert more expensive costs about 108 times that per token.

**Decode cost on Pascal / this CPU** (per weight, single token):
- **CPU (i7-9700K, AVX2 + FMA, no AVX-512, no VNNI).** Basalt's AVX2 kernel decodes 8 codewords (16 weights) with one 32-bit `vpmullo` plus about 20 shift, mask, saturating-add and sign ops, then `vpmaddwd` against q15 activations. Basalt's own write-up calls this kernel issue-bound, not memory-bound. On our CPU it reaches 7.4 GB/s of weights at 1.75 bpw, while IQ2_XXS reaches 18.3 GB/s.
- **GPU (sm_61).** Nothing Pascal lacks is strictly required. The decode is integer multiply, funnel shift, masks, fp16-to-fp32 conversion and FP32 FMA, and our kernel uses 16.9 KB of shared memory. But Basalt's GPU path relies on tensor cores and fp16x2 arithmetic, and Pascal has neither in usable form (GP102's FP16 rate is 1/64). So the decode has to run on CUDA cores with conversions. By our count that costs about 15 instructions per codeword, against a dp4a-and-grid-lookup i-quant that is limited by memory bandwidth.

**Decision rule.** Measure both decodes in isolation first, on the real CPU and card. Go on to build a pack only if a CPU-lane STQ expert costs no more than the current mix (about 0.55 ms on 7 threads).

## Measurements
Scripts: [micro.sh](micro.sh), then [micro2.sh](micro2.sh) after one fix (below). Log: [logs/micro.log](logs/micro.log), [logs/micro2.log](logs/micro2.log). Each GPU run has its full launcher output in `logs/*.raw`.

Conditions:
- Production Qwen4 was stopped with `bench-gpu take` and resumed after; the health check passed.
- The data is random but valid, shaped like a DeepSeek-V4.1-Flash expert: 5120 -> 2304 -> 5120, gate + up + down, one token.
- More experts were used than the caches hold: 24 per format on the CPU, 40 layers x 6 on the GPU.
- Sources: [src/stq_lane_bench.cpp](src/stq_lane_bench.cpp), [src/stq_gpu_bench.cu](src/stq_gpu_bench.cu). The full branch commit, vendored files included, is [src/0001-stq-microbenchmarks.patch](src/0001-stq-microbenchmarks.patch).

**Correctness:**
- **CPU.** The AVX2 rows match the scalar reference to rel RMS 1.3-1.4e-7 at n = 24, 28, 32, 40 and 64. The reference sums the two halves exactly, as Basalt's integer kernels do. Against Sushi's fp16-rounded `halfSumScaled` weights the error is 0.5-2.4e-4. That is a real difference between the two definitions: the integer path does not round the sum of the halves to fp16, which moves a weight by up to half an fp16 step. It is not a bug in the port. Basalt documents the CPU paths as bit-exact among themselves, not against the GPU's fp16 decode.
- **GPU.** Both decodes match a host double reference to rel RMS 2.4-2.6e-7. The first run of the integer decode failed this check (rel RMS 4.1e3): we had put a wrong output scale in the launcher (4096x too large). Fixed and rerun in micro2. The timing did not change.

**CPU lane, one token, ms per expert** (best of 5 rounds, each the median of 8 calls; two runs gave the same numbers to ±1%):

| Format | MB an expert | 1 thread ms | 7 threads ms | GB/s of weights |
|---|---:|---:|---:|---:|
| IQ2_XXS (pack) | 9.12 | 2.87 | **0.50** | 18.3 |
| IQ1_M (pack) | 7.74 | 3.45-3.49 | **0.60** | 12.9 |
| IQ2_XS (pack) | 10.23 | 2.98 | **0.53** | 19.4 |
| EXL3 mul1 K2 (Strata's existing trellis kernel) | 8.85 | 3.79 | 0.67 | 13.3 |
| STQ PAIR1 1.50 bpw | 6.64 | 5.99 | **1.04** | 6.4 |
| STQ PAIR1 1.75 bpw | 7.74 | 6.02-6.03 | **1.04** | 7.4 |
| STQ PAIR1 2.00 bpw | 8.85 | 6.15-6.21 | **1.07** | 8.3 |
| STQ PAIR1 2.50 bpw | 11.06 | 6.08-6.12 | **1.06** | 10.5 |

STQ's cost per expert hardly depends on the rate. The work is decoding the 128 codewords in each tile, which is the same at every rate, and reading the bits is the small part. At the same size as IQ1_M (1.75 bpw), STQ is 1.75x slower; against IQ2_XXS it is 2.1x. Strata's EXL3 mul1 kernel is faster than Basalt's PAIR1 on this CPU.

**GPU, one GTX 1080 Ti, one token, 6 experts x 40 layers** (best of 5 x 10 tokens; IQ from Strata's own `ds4_iq_test --bench`):

| Format | ms a token (6 x 40 experts) | µs an expert | GB/s | Tweights/s |
|---|---:|---:|---:|---:|
| IQ2_XXS (engine kernel) | 8.9 | 37 | 245 | 0.95 |
| IQ1_M (engine kernel) | 11.6 | 48 | 160 | 0.73 |
| IQ2_XS (engine kernel) | 11.1 | 46 | 221 | 0.76 |
| STQ 1.50, our kernel, fp16->fp32 decode | 40.0 | 167 | 40 | 0.21 |
| STQ 1.75, our kernel, fp16->fp32 decode | 43.9-44.1 | 183 | 42 | 0.19 |
| STQ 2.00, our kernel, fp16->fp32 decode | 47.3 | 197 | 45 | 0.18 |
| STQ 2.50, our kernel, fp16->fp32 decode | 61.3 | 255 | 43 | 0.14 |
| STQ 1.75, our kernel, integer-only decode | 128.8 | 537 | 14 | 0.07 |

Our kernel is a first version: 128 threads a block, 96-117 registers, not tuned. The engine's IQ bench reuses one layer's 6 experts, while ours walks 40 layers. Both read from DRAM, since 54 MB is far more than the 2.75 MB L2. A tuned kernel might gain 2x. That would still be 2-2.5x slower than IQ2_XXS per expert, and the CPU lane decides the outcome anyway.

## Projection for the 1214 pack (not measured end to end)
Assume an all-STQ pack at 1.75 bpw: 7.74 MB an expert, 59.4 GB, 10% smaller than today's.
- **VRAM.** 1,397 experts fit instead of 1,216, so about 100 CPU-lane experts a token instead of 108.5 (a guess: the extra experts are the hottest of those left).
- **RAM.** The remaining 6,283 CPU-lane experts (48.6 GB) nearly fit the 48 GB store, so disk waits drop from 6.3 ms to about 0.
- **CPU lane.** About 100 x 1.04 = **104 ms** a token, against 67 today. With the single-thread prep removed and perfect scaling (6.02 / 7 = 0.86 ms), it is still about 86 ms.
- **Token time.** 107 - 67 + 86...104 = 126-144 ms, which is **7.9 to 6.9 tok/s** against 9.34, before any added GPU time. The GPU experts also get slower: about 131 x 183 µs, split over two cards, instead of 131 x 37 µs.
- **Break-even.** A CPU-lane STQ expert would have to cost about 0.6 ms on 7 threads, roughly 1.7x faster than Basalt's kernel manages here. Basalt measured the kernel as issue-bound with no memory stall left, and this CPU lacks the AVX-512 and VNNI that its faster paths use.

## Quality: why there is no PPL / KLD / 6-prompt run
- The 1214 we have is AtomicChat's IQ2_XXS mix. Converting those weights to STQ would put STQ's rounding on top of the i-quant's, so it could only score worse than the pack it came from. The comparison would say nothing about STQ.
- A real STQ 1214 needs four things:
  - DeepSeek's original 1214 routed experts for our 192 per layer. As far as we can tell they are FP4 in the release, since Strata's own conversion tools read them as MXFP4. That is roughly 140 GB for 192 x 40 experts, which we do not have.
  - A calibration capture: per-expert Hessians from a forward pass.
  - LDLQ rounding.
  - A Viterbi search over about 1.06 billion 16x16 tiles (7,680 experts x 3 matrices x 46,080 tiles). At Sushi's own Metal rate of about 15 µs per tile, that is roughly 4.5 hours of an M5 Max GPU.
- The encoder that does this is Sushi's, in Zig and Apple Metal, and we have no Apple GPU. Basalt has no encoder for STQ. A CUDA port of the search to Pascal would be a project of its own. Given the speed result above it would not change the verdict, so we did not start one.
- So the published Basalt KLD numbers above stand as theirs, not ours.

## Conclusion
STQ-Trellis is a good fit for the box it was built for: a fast GPU holding most experts, with tensor cores, fp16x2 and a modern CPU doing a small share of the work. Our box is the opposite. The 2018 8-core CPU computes almost half of every token's experts and is already the bottleneck, and the RAM store already serves 97% of those experts warm. A smaller format can only save the last 6 ms of disk waits. A trellis decode costs about 2x per expert on this CPU (and 2-5x on the 1080 Ti with our kernel). On this box STQ would make DeepSeek slower: projected 6.9-7.9 tok/s against the measured 9.34. **No-go here.** We did not build or run an STQ pack, so there is no end-to-end number. The no-go rests on the microbenchmarks above and the projection from the engine's own counters.

What would change it: a CPU with AVX-512/VNNI, or a box where most experts sit in VRAM. In both cases the trellis decode stops being the per-token cost and the bytes saved start to count.

## Not here
- No model bytes. The cloned Basalt and Sushi trees are not included (they are on GitHub at the commits above).
- The strata-dsv41 branch `stq-pascal-20261216` (bench, two commits, not pushed anywhere). One commit records the `__ldg()` port that was already built (the same diff as [../deepseek-v41-flash-20261214/engine-patch/](../deepseek-v41-flash-20261214/engine-patch/)); the other is [src/0001-stq-microbenchmarks.patch](src/0001-stq-microbenchmarks.patch). The production `strata-dsv41` binary was not rebuilt (sha256 still `e87815c3...`).

Paths are the bench's own (`/home/dino/...`). The LAN address in the health-check line is replaced with `<lan-ip>`.
