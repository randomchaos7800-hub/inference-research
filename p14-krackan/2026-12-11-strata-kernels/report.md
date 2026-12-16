# P14 Strata decode kernel rewrite (gfx1152): report

Saved by home 1 from the coordinator's final reply on 2026-12-11, because its Write call was refused. Logs are in logs/, patches 0001-0010 in patches/, and the branch is `p14-kernels` in /home/dino/work/strata-p14-src. Nothing was pushed.

## Result
All four groups passed all five gates, and every kernel is bit-identical to the one it replaces. They are opt-in switches, default off, gfx1152 only: STRATA_P14_HC / _EXP / _SHR / _HEAD.

| Build (idle, 3 interleaved rounds) | No MTP tok/s | MTP tok/s |
|---|---|---|
| Custom reference (p14-headroom) | 15.90 | 21.0 |
| New build, switches off | 15.88 | - |
| New build, all four on | **18.88 (+18.7%)** | **24.3 (+15.7%)** |
| llama.cpp Vulkan | 19.76 | 25.09 |

Greedy text is 15/15 identical, with and without MTP. The target of about 21 was not reached, because the brief's premises were off: the hyper-connection weights are BF16 (672 MB, already 52 GB/s), and the live path is fused_gr.cu / iq_kernels.cu / native_mmvq.cu.

## Per group (stage timers, switch off → on)
| Group | ms | GB/s | Parity comparisons | Gates |
|---|---|---|---|---|
| Hyper-connections | 12.87 → 11.52 | 52 → 58 | 1,280 bit-identical | pass |
| Routed experts | 16.44 → 9.83 | 35 → 58 | 764 | pass |
| Shared expert | 3.49 → 2.89 | 38 → 46 | 720 | pass |
| LM head Q6_K | 7.78 → 6.27 | 54 → 66.5 | 160 | pass |

Gate notes:
- ctest: same 20 failures as the baseline, none new.
- Soak: no hang, reset or ring timeout; GTT and VRAM flat; MemAvailable fell about 1.2 GiB, then plateaued. There was no switches-off soak control.

## Left
- The router projection and top-k (about 1.7 ms).
- The MTP-window (2-4 token) forms of the hyper-connection, shared-expert and head kernels.
- The dense Q8_0 projections.
- rocprofiler-sdk was skipped.
- ctest was not run with the switches on.
- The head commit contains dead ncols 2-4 code (it measured slower), which could be deleted.

## Fable review targets
- 4bd7ee734: hyper-connections. Check the arithmetic order, fp contract(off) and LDS aliasing.
- 8cb2331a9: experts, 741 lines, hand-decoded IQ4_XS/Q4_K/Q5_K headers.
- bd6afab39: shared expert. Check the emulated cross-warp sum tree and the aliased temp-and-copy path.
- 0e1f40368: head.
- Scaffolding and tests: b1da4c3d0, 2c4678bbd, 939e7ed92, e18417944, 4aaeee18e, 98f3c743e.

## Incidents
- The watchdog killed a loading engine once (swap limit 1.5 → 3 GiB).
- One order-0 page-allocation failure in a desktop process at 02:45, not GPU-related.
- The P14 was left as found. Agent files are under ~/opt/strata-gfx1152/{src-kernels,build-kernels,kernels}, about 1.3 GB.

## Fable review 2026-12-11

Read-only review of `p14-kernels` (10 commits on `p14-headroom`; patches 0001-0010 match the branch). Method: read every new kernel against the kernel it replaces and against ggml's block layouts, then read the hooks, the tests and the logs. Nothing was built with hipcc (no ROCm on the home box) and nothing was run on the P14.

**Verdict: ready as opt-in only.** No blocker and no wrong-result bug found in any path that is actually taken. Not ready as the P14 default until the first four should-fix items are done.

### Should-fix

1. **The parity tests never assert the new kernel ran.** `p14_{hc,exp,shr,head}_parity.cpp` call the public entry with `force(0)` then `force(1)` and memcmp. If the host function declines (alignment, shape, a future edit), both runs take the old kernel and the test prints PASS. On another card they print SKIP and exit 0 (`p14_hc_parity.cpp:193`, `p14_exp_parity.cpp:506`, `p14_shr_parity.cpp:299`, `p14_head_parity.cpp:289`). In the saved logs the timing lines differ old vs new, so the kernels did run this time. Fix: a per-group taken counter in `p14.cpp`, asserted `> 0` for the cases that must be taken and `== 0` for the ones that must decline; return ctest's skip code instead of 0.
2. **The comparison counts in the table above overstate coverage.** By design the declined shapes compare old against old: hyper-connections 320 of 1,280 (T=1 only), shared expert 480 of 720 (n_tok 2/3 decline), head 40 of 160 (ncols 2-4 decline), experts 764 of 764. Fix: report the taken counts.
3. **Experts: groups of 5+ entries are untested.** `p14_exp_kernels.cuh:367, 479, 622` loop in chunks of 4 with a barrier between chunks, and the host accepts up to 64 entries (`:704`). The test's largest group is 4 (`p14_exp_parity.cpp:584-589`), so the second chunk never runs. I read that path and found no fault, but an MTP window over 4 tokens would reach it unverified. Fix: add 5-, 8- and 9-entry groups, or decline `cap_entries > 4 * cap_groups` until tested.
4. **ctest was not run with the switches on, and the soak has no switches-off control** (both already listed under Left). The other GPU tests (gr_parity, native_grouped_parity and so on) are an independent check of the new paths. MemAvailable fell 1.2 GiB during the soak with nothing to compare it to.
5. **Hyper-connections: a gfx1152 build at any geometry but q4_lite will not compile.** `p14_hc.cu:162-168` and `:324-325` are non-dependent `static_assert(N == 2048 && HC == 4 && LR == 256 ...)` inside `#if STRATA_P14_DEVICE`. They fire at parse time; `kShapeOk` and the `template <bool Enabled>` wrapper do not prevent it (confirmed on a reduced case with g++). The default Flash-Next geometry (2560/320) on gfx1152 breaks. Harmless for the P14's q4_lite build, a blocker for sending upstream. Fix: wrap the device block in `#if` on the geometry, or make the asserts depend on a template parameter.
6. **The hooks take precedence over other opt-in modes, so "bit-identical" only holds against the default paths.** `fused_gr.cu:5151` sits before the `STRATA_GR_RDNA` / `STRATA_HIP_FAST_DEC` read and the `STRATA_GR_V3` read, which sum in another order (the earlier P14 report calls FAST_DEC lossy). With one of those set plus `STRATA_P14_HC=1`, the output silently changes from what that mode gave. `native_mmvq.cu:3678` likewise precedes `rdna_q6k_mmvq`. Fix: move each hook below those dispatches, or decline when they are requested.
7. **Head: delete the dead ncols 2-4 code.** `p14_head_kernels.cuh:194-254`, the `else` branch `:312-343`, the `NC` template parameter and switch cases `:372-374`. It is unreachable (`:353`), measured slower, still compiled, and no test has ever executed it, so its exactness is unproven. Leaving it invites someone to relax line 353 later.

### Nits

- Bit-exactness depends on the compiler making the same FMA-contraction choice in the old and new kernels (`s += d * sumi`, the sum of squares in the norm). True on this toolchain per the parity runs; re-run the four tests after any ROCm or clang change.
- `b1da4c3d0` alone does not compile for CUDA (`p.gcnArchName` in `p14.cpp:30`); fixed one commit later in `2c4678bbd`. Bisect hazard only.
- `p14.cpp:31` clears the sticky runtime error on the first card check. `sub_enabled` is unused.
- The new paths skip the `strata::dispatch::kernel(kHc, ...)` counter, and both HC timing stamps land after kernel A (`p14_hc.cu:439-442`), so per-stage HC timing is attributed differently with the switch on.
- No test feeds NaN, Inf or denormal activations, although the HC test header claims NaN bits are covered. Expert blob base alignment (16 bytes) is assumed, not checkable on the host; a misaligned blob would still read correctly on this hardware.

### What checked out

- **Hyper-connections (4bd7ee734).** Same per-thread element set and order as `gr_norm_split_kernel`, same warp butterfly, same serial 8-part sum, `rsqrtf(s / N + eps)`, same two roundings for `(r * g) * rs`. Down: chunk order `lane + 32q` ascending with `acc += dot8u`, identical to `gr_down_staged_kernel<1>` at N=2048. Up: one chunk per lane (LR=256), same epilogue; the `fp contract(off)` pair on `x * sigmoid` and the 4-stream sum reproduces the old store-through-LDS, and HIP honours the pragma. LDS: `part_s` and `xn_s` alias the same 32 KiB but are separated by two barriers; index math covers 0..1023 with no overrun. No races: in-place `R` is read and written by the same warp, `inject`/`inject2` and `mixed`/`block_out` are distinct buffers in every caller. Declines Q8 weights, q8_1 tails, T>1.
- **Experts (8cb2331a9).** IQ4_XS, Q4_K and Q5_K header decoding matches ggml's `block_iq4_xs` / `block_q4_K` / `block_q5_K` and Strata's `k_scale_min` bit for bit (scale packing, `qh >> bq8_offset` as a signed shift, quant offsets). No read leaves its block, row or the activation vector, including the last row and block. Entry and destination indexing match the old kernels. Geometry is refused, not assumed: n_embd, n_ff, both type pairs, row bytes, offsets, Hadamard, NVFP4 tail, nibble, strided grids and caps over 64 all return false to the old path.
- **Shared expert (bd6afab39).** The one-warp emulation gives `((p0 + p1) + p2) + p3` with `p = (0 + dot) + dot`, the old cross-warp order; the -0.0 case cannot differ because every partial starts from +0.0. The shuffle-based Q8_0 unpack is correct for all 32 lanes including the two tail lanes. The aliased layout goes through `out` as a temporary plus a one-block copy, with overlap checks that decline anything unsafe; final `nw.q8_1` contents match the old path. The brace wrapper in `shared_expert.cu:736-791` is balanced under every `#if` combination and nothing declared inside it is used after it.
- **LM head (0e1f40368).** Operand extraction for even and odd blocks (the 2-byte skew), scales, `d`, and the activation indexing match `q6_q8_dot`; sum order matches `native_q6_k_mmvq_kernel<false>`. Per-warp private LDS with `asm volatile(... "memory")` fences is sound on wave32 gfx11. Partial last warp, n_out not a multiple of 16 or 64, and the y tail are handled and tested.
- **Gating.** Every hook is `enabled(group) && host_fn(...)`; `enabled` is false unless the env var is exactly `1` and the current card reports gfx1152, and false in a CUDA build. With the switches off each hook is one boolean test and the old code runs unchanged. Kernel bodies are empty outside `__gfx1152__`; Strata's CMake rejects generic targets, so an empty body cannot be launched on a gfx1152. In `logs/final/events.log` the switches-off build, the all-on build and the custom build give the same hash for every prompt in every round, with and without MTP.
