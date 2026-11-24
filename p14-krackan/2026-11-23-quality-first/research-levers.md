# Quality-first levers: P14s Gen 6 (Krackan, 860M gfx1152, 64 GB) — research 2026-11-23

Labels: **[M]** = measured by a source, on named hardware. **[C]** = claimed / inferred / not measured on our chip.
Nothing here was run on the P14; the one hard rule: every [M] below is on a different GPU unless stated.

## APPLY THESE (checklist)

1. **Rebuild llama.cpp from master >= b12600 (today b12651).** Merged since Oct 1: RDNA3/4 FA prefill rewrite (#31323), RDNA3/4 split-K tuning (#30280, #30146), narrow-N matmul (#31990), cm1 int8 MMQ tuning (#32395), iGPU checkpoint read fix (#30049), CM1 FA P-reuse (#31197). Re-run the baseline before trusting old numbers.
   `cmake -B build -DGGML_VULKAN=ON -DGGML_NATIVE=ON -DGGML_OPENMP=ON -DCMAKE_BUILD_TYPE=Release && cmake --build build -j`  (keep OpenMP ON; your 24% finding).
2. **Always `-fa on`** (Vulkan FA is coopmat1 on RADV/RDNA3.5; no flag needed to pick the shader). Check the startup line shows `matrix cores: KHR_coopmat` and `int dot: 1`; if not, Mesa is too old.
3. **KV cache: start at `-ctk q8_0 -ctv q8_0`; f16 only if memory is free.** Q4_0 KV is used by others on Vulkan ([#32773](https://github.com/ggml-org/llama.cpp/issues/32773), `-ctk q4_0 -ctv q4_0 -fa on`) but its quality cost is [C]; test with perplexity before putting it in a quality-first cell. Quantized K+V needs `-fa on`.
4. **Thinking control for the cell** (flags exist on master, see section 3):
   `--jinja --reasoning on --reasoning-format deepseek --reasoning-budget 4096 --reasoning-budget-message "Enough thinking. Write the final answer now."`
   Per request: `"chat_template_kwargs":{"enable_thinking":false}` or `"reasoning_effort":"none"` to turn it off. WARNING open bug [#32836](https://github.com/ggml-org/llama.cpp/issues/32836): budget re-arms on every new think block (Inkling 2 can think forever); always also send `max_tokens`.
5. **Power: be on AC and in performance, not power-saver.** `powerprofilesctl set performance` (measured +20-35% pp, +36% tg on Strix Point, see section 4). Then `cat /sys/class/drm/card*/device/power_dpm_force_performance_level` and `pp_dpm_sclk` during a run to confirm clocks; leave at `auto` unless clocks sag, then test `echo high | sudo tee .../power_dpm_force_performance_level` [C].
6. **GTT for models bigger than the 16 GB carve-out:** default GTT is ~50% RAM (32 GB). For a 40-55 GB model: add `ttm.pages_limit=13107200` (50 GB; 4 KiB pages) via `/etc/modprobe.d/ttm.conf` or kernel cmdline, reboot. `amdgpu.gttsize` is deprecated ([kernel docs](https://docs.kernel.org/next/gpu/amdgpu/module-parameters.html)). Ideally shrink the BIOS UMA carve-out and raise GTT instead ([AMD ROCm RDNA3.5 doc](https://rocm.docs.amd.com/en/docs-7.14.1/reference/system-optimization/rdna3-5.html)); but leave ~10 GB for the OS.
7. **iGPU memory loading: `--no-mmap`** if load/TTFT is slow or first prefill is slow; llama.cpp itself disables mmap by default on iGPUs without mmap support (#31957: Strix Halo pp 672 default vs 600 with `-lm mmap` [M]). Don't force `-lm mmap`.
8. **Linux 7.4 PerfOpt (IOMMU bypass for iGPU DMA) is the one kernel lever with real LLM numbers**: +18-23% max, Strix Point/Krackan tested [M, Phoronix]. Not in 7.3.4. Until a 7.4 kernel exists on Tumbleweed: nothing to do; stopgap `amd_iommu=off` was +1-2% on Strix Point [M, one blog] and disables the NPU/hurts isolation — skip. When 7.4 lands, A/B with `amdgpu.iommu_perfopt=0`.
9. **Looped models (Inkling 2 Mini):** #32694 (arch) and #32704 (scale fix) are merged: rebuild, re-download NVFP4/UD quants only if you used an NVFP4 file (IQ4_NL / ggml quants unaffected, ppl 7.69 before/after). If Vulkan OOMs on compute buffer, `-ub 48` was the reported workaround. Do not expect MTP or DSpark to help (section 2).
10. **MTP for Qwen3.6/3.8:** keep `--spec-type draft-mtp --spec-draft-n-max 2`. Adaptive depth ([#27210](https://github.com/ggml-org/llama.cpp/pull/27210), still OPEN, `draft-mtp-adaptive`, floor 3) is not for n-max<7; skip on this box.
11. **NPU: not a benchmark cell for quality-first.** Linux works now but Qwen3.8-27B decodes at ~2-2.7 tok/s on a Kraken Point NPU [M] (section 5). Cell value: none (< 8 tok/s).
12. **Don't bother:** hugepages, CPU EPP/governor beyond `performance` profile, RADV_PERFTEST tricks, ROCm: no primary evidence of effect on RDNA3.5 Vulkan decode (sections 1 and 4). Bandwidth-bound decode on DDR5-5600 (~90 GB/s theoretical) is the cap: tok/s ~ bandwidth / active-bytes-per-token, so MoE with small active params is how to hit >=8 tok/s on a big model.

---

## 1. llama.cpp Vulkan, Oct-Nov 2026 (merged PRs; list via `gh pr list --search "vulkan merged:>=2026-10-01"`)

Latest build seen: b12651 (2026-11-23) per [releases](https://github.com/ggml-org/llama.cpp/releases).

**Relevant to RDNA3.5 iGPU (coopmat1 + int8 dot path, wave32):**
- [#31323](https://github.com/ggml-org/llama.cpp/pull/31323) (merged 11-14) "optimize prompt processing FA for RDNA3 and RDNA4": 32-row tiles on Strix Halo, Q in registers, new "flipped" FA shader for head size <=256 "significantly higher performance especially on Strix Halo". Plots only; no numbers in body. [M on gfx1151 / R9700, not gfx1152]. Kill switches: `GGML_VK_DISABLE_FA_FLIP=1`, force `GGML_VK_FORCE_FA_FLIP=1`.
- [#30280](https://github.com/ggml-org/llama.cpp/pull/30280) (11-05) large-tile split-K for RDNA3/4: +10-25% on specific 2560x10240 shapes at N=512 [M, 7900 XTX / 9070 XT]; pp only.
- [#30146](https://github.com/ggml-org/llama.cpp/pull/30146) (11-02) small-N split-K: ub 13-32 pp +12-20% (W7800, Qwen3.8-27B Q8_0); ub>=64 and TG unchanged [M]. Body says "RDNA3 APUs pass the device gate but remain unmeasured". Matters for MTP verify batches (N=3-4) [C].
- [#31990](https://github.com/ggml-org/llama.cpp/pull/31990) (11-14) narrow-N (N<=32) tile configs coopmat1/2; tuned on NVIDIA; kill switch `GGML_VK_DISABLE_NARROW_MUL_MAT`. Effect on RDNA3.5 [C/unknown].
- [#32395](https://github.com/ggml-org/llama.cpp/pull/32395) (11-18) int8 cm1 MMQ shader tuning for RDNA3/4; magic-bias now enabled on RDNA3 (wave32). Goal AMDVLK=RADV; "without slowing ACO".
- [#31197](https://github.com/ggml-org/llama.cpp/pull/31197) (11-17) CM1 FA P row-major + fragment reuse: -10% FA time geomean, -14..-22% for head 256 / MLA [M, W7800 RADV, Mesa 26.0.8]; wave32 "unmeasured".
- [#30049](https://github.com/ggml-org/llama.cpp/pull/30049) (10-07) "fix AMD iGPU slow checkpoint read": uncached host memory read via GPU copy; first-prompt TTFT 600-1024 ms -> 95-286 ms on 8060S [M]. Relevant to prompt-cache/checkpoints on an iGPU.
- [#31957](https://github.com/ggml-org/llama.cpp/pull/31957) (11-10) iGPU lazy-mode fallback only when mmap off. Default `--load-mode auto` already turns mmap off on such devices.
- [#31658](https://github.com/ggml-org/llama.cpp/pull/31658) (11-06) ReBAR detection, avoids BAR allocations if unavailable (no-op for APU).
- [#30665](https://github.com/ggml-org/llama.cpp/pull/30665) + [#30487](https://github.com/ggml-org/llama.cpp/pull/30487): scratch buffer for FA dequant-KV made visible to ggml; K+V f16 dequant scratch size check. Meaning: **with quantized KV, FA may dequantize K/V to f16 into a scratch buffer** (extra memory at long ctx; falls back to the quantized path if too big).
- [#28528](https://github.com/ggml-org/llama.cpp/pull/28528) stream-k: enabled only for coopmat2 (NVIDIA); irrelevant. Env `GGML_VK_FORCE_STREAM_K` exists.
- Others merged: GATED_DELTA_NET chunked ([#30207](https://github.com/ggml-org/llama.cpp/pull/30207), helps Qwen3.5/3.8 hybrids [C]), RMS_NORM subgroup reductions (#29882), RMS_NORM_MUL_ROPE loop (#31149), concat shader for Qwen (#30591), bf16 ops (#32202, #29069), TOP_K_MASK. Open: FA compact bias for Inkling 2 Mini ([#32898](https://github.com/ggml-org/llama.cpp/pull/32898)), coopmat2 GDN work (NVIDIA only).
- Driver bugs: #32466 "unroll FA coopmat1 array due to driver bug on AMD Windows", #32415 flip FA disabled on AMD Windows. Windows proprietary only; RADV unaffected.

**Flash attention on Vulkan:** supported on RADV via coopmat1 (`KHR_coopmat`) plus scalar fallback; the old "falls back to CPU on AMD" ([discussion #12629](https://github.com/ggml-org/llama.cpp/discussions/12629)) is stale. Gate: coopmat 16x16x16 (#30351 relaxes tile shape for Intel). `-fa on` explicit is safest (`auto` exists).
**KV quant on Vulkan:** FA shaders take f16/q8_0/q4_0/q4_1/q5_0/q5_1/iq4_nl K/V types [C: from code history; not re-verified line by line]. Speed cost: Vulkan dequantizes to f16 scratch (above) or reads quantized; no Krackan numbers [unmeasured]. Quality: q8_0 effectively lossless in prior art, q4_0 measurable [C]. KV rotation PR #31073 merged (rotation constants on GPU) = llama.cpp now has attention-rotation for quantized KV [C: from title only]; check `llama-perplexity -ctk q4_0 -ctv q4_0` yourself.
**Coopmat / int dot on gfx1152:** no gfx1152-specific Vulkan issue found. Issue [#25620](https://github.com/ggml-org/llama.cpp/issues/25620) (860M, closed 10-19) is HIP-only (gfx11-generic MMVQ NaN). RADV logs on RDNA3 iGPUs show `int dot: 1 | matrix cores: KHR_coopmat` [M, other posts]. Mesa 26.2 notes list no gfx1152 item; 26.2 only added GFX1156 plumbing ([Phoronix](https://phoronix.com/news/Mesa-26.2-Released)) [M]. Kill switches for A/B: `GGML_VK_DISABLE_COOPMAT`, `GGML_VK_DISABLE_INTEGER_DOT_PRODUCT`, `GGML_VK_DISABLE_MMVQ`/`GGML_VK_FORCE_MMVQ`, `GGML_VK_DISABLE_FUSION`, `GGML_VK_PERF_LOGGER=1` (per-op time).
**Env worth knowing:** `GGML_VK_VISIBLE_DEVICES`, `GGML_VK_PREFER_HOST_MEMORY` (weights in GTT instead of carve-out; try when a model must live in GTT), `GGML_VK_DISABLE_HOST_VISIBLE_VIDMEM`, `GGML_VK_MAX_NODES_PER_SUBMIT`, `GGML_VK_ALLOW_SYSMEM_FALLBACK`. None have iGPU-measured effects in what I found [C].
**Reference numbers (not ours):** [discussion #10879](https://github.com/ggml-org/llama.cpp/discussions/10879) scoreboard rows "Ryzen AI 300 Series" pp512 479 / tg128 22.4 (model/date unspecified) [M, unlabeled]. Framework 13 Strix Point (890M, RADV): Qwen3-8B Q4_K_M pp512 322 / tg 13.4; gpt-oss-20B MXFP4 pp 390 / tg 23.4 on performance profile ([blog](https://msf.github.io/blogpost/local-llm-performance-framework13.html)) [M]; same blog: draft-model spec decode 12.9 -> up to 23.5 tok/s [M, best case].
**Build flags:** docs ([build.md Vulkan](https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md#vulkan)) say only `-DGGML_VULKAN=ON`. Additional: keep OpenMP; `-DGGML_NATIVE=ON`; `-DGGML_CCACHE=OFF` unneeded. Needs glslc + Vulkan headers + `spirv-headers` (#31416). No documented iGPU-specific flag.

## 2. PR #32704 and looped-model support

- [#32704](https://github.com/ggml-org/llama.cpp/pull/32704) "model : inkling2_loop re-share the loop slots after the scale pass": **MERGED 2026-11-21 11:10Z** (commit 690b87d). Bug: loop slots copied before optional `.scale` tensors attached, so passes 2-3 over core layers blk.6-17 ran NVFP4 experts without per-expert scales. Fix: `post_arch_tensors` hook. Unsloth NVFP4 ppl 130.43 -> 7.65; UD-IQ1_S 168.5 -> 8.53; ggml-org IQ4_NL unchanged at 7.69 [M, PR text]. Base model PR [#32694](https://github.com/ggml-org/llama.cpp/pull/32694) merged 11-20.
- Merged around it: inkling chat parser (#32381, #32833), `ignore_merges` tokenizer fix (#32799).
- **MTP / spec decoding for looped models: nothing merged.** Open: [#32218](https://github.com/ggml-org/llama.cpp/pull/32218) Inkling 2 DSpark support (depends on base model; master rejects drafter GGUF per downstream notes [C]); [#32773](https://github.com/ggml-org/llama.cpp/issues/32773) measurement: DSpark first made decode *slower* than no speculation on a 16 GB RX 9070 XT at long ctx because the f16 draft KV overflowed VRAM; fixed with q4 draft KV + adaptive pausing -> 80 vs 47.6 tok/s (+68%) on code [M, RDNA4 dGPU, unmerged patch]. This matches your net-loss result on the iGPU; on a bandwidth-starved iGPU the drafter's extra KV/compute competes with the target. No MTP head for Inkling in llama.cpp found. `draft-mtp` for Qwen NextN heads is open per-model (#27836, #30592).
- Looped-model memory work (open): [#32777](https://github.com/ggml-org/llama.cpp/pull/32777) `--fit` prioritizes looped core layers (visited 3x) in device memory; [#32768](https://github.com/ggml-org/llama.cpp/issues/32768) optional cross-pass KV sharing `loop_share_cache` (would halve global KV; not implemented); #32744 MoE cache stores shared expert weights 3x; #32785 KV locality vs layer placement; #32883 / #32752 query/mask chunking (prefill memory). Vulkan: #32898 FA compact bias (open) — pull it if Inkling is a cell, long-ctx FA otherwise uses a big mask.
- Looped decode cost: layers 6-17 run 3x per token, so active bytes/token are roughly 1.5-2x a non-looped model of equal size [C: arithmetic from #32777 description]; budget tok/s accordingly.
- Open Inkling bugs worth knowing: #32778 (prompt >96 tokens gives all-`?`), #32830 (garbled output on hybrid offload), #32707 (very slow prefill on 5090) — check they are fixed in your build before benchmarking.

## 3. Reasoning controls (llama-server, master docs [tools/server/README.md](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md))

Server flags (env var in parens):
- `-rea, --reasoning [on|off|auto]` (`LLAMA_ARG_REASONING`), default auto = detect from template. Needs `--jinja`.
- `--reasoning-format FORMAT` (`LLAMA_ARG_THINK`): `none` (raw text, thoughts stay in content), `deepseek` (thoughts -> `reasoning_content`), `deepseek-legacy` (both); default `auto`.
- `--reasoning-effort LEVEL` (`LLAMA_ARG_REASONING_EFFORT`): passed to the chat template; `default` keeps the template's.
- `--reasoning-budget N` (`LLAMA_ARG_THINK_BUDGET`): -1 unlimited (default), 0 = end thinking immediately, N>0 token cap.
- `--reasoning-budget-message MSG` (`LLAMA_ARG_THINK_BUDGET_MESSAGE`): text injected before the end-of-thinking tag when the budget runs out.
- `--reasoning-preserve / --no-reasoning-preserve`: keep old reasoning in history (default enabled).
- `--chat-template-kwargs '{"enable_thinking":false}'` (`LLAMA_ARG_CHAT_TEMPLATE_KWARGS`): server-wide template vars.
Per request (`/v1/chat/completions`): `chat_template_kwargs` (e.g. `{"enable_thinking": false}`), `reasoning_effort` (`none` disables thinking; else forwarded to the template), `reasoning_format`, and **`reasoning_control: true`** which arms live control: `POST /v1/chat/completions/control` with `{"id": <completion id>, "action": "reasoning_end"}` (only action) ends thinking mid-stream; returns `{"success": bool, "message"?}`; `model` required in router mode.
**There is no documented per-request token budget field** (no `thinking_budget_tokens`). Per-request budgeting = client counts streamed tokens and calls the control endpoint [C: inferred from docs]. Open PRs for richer budgets, none merged: #27592 (fractional budget), #25961, #28189 (reserve wrap-up tokens), #27578 (soft wrap-up hint), #21141 (two-phase termination).
Known bug: [#32836](https://github.com/ggml-org/llama.cpp/issues/32836) (open) budget re-arms per think block; workaround patch `remaining = 0` on re-arm in `common/reasoning-budget.cpp`.
For a quality cell: keep thinking ON with a generous budget (4-8k) + explicit `max_tokens`, record thought tokens separately; budget 0 / enable_thinking false is the speed cell.

## 4. System levers

| Lever | Evidence |
|---|---|
| Power profile performance vs power-saver | **[M]** Framework 13 Strix Point, llama.cpp Vulkan RADV: Qwen3-8B pp 146->322, tg 9.87->13.41; gpt-oss-20B pp 234->390, tg 17.4->23.4. Author attributes part to memory-controller clock ([source](https://msf.github.io/blogpost/local-llm-performance-framework13.html)). Biggest lever found. Use AC + `powerprofilesctl set performance`. |
| `power_dpm_force_performance_level=high` | [C] Strix Halo guides recommend it ([knowledge base](https://whylucian.github.io/softab/KNOWLEDGE_BASE.html)); no numbers; on APUs shared power budget (STAPM/PPT) matters more than DPM level. Test with `pp_dpm_sclk`/`pp_dpm_mclk` sampling. |
| `pp_power_profile_mode` (COMPUTE, `rocm-smi --setprofile 4`) | [C] suggested for sustained compute on Strix Halo; **no measured llama.cpp effect found**; Vulkan loads may not benefit. A/B only. |
| CPU governor / EPP | [M, estimated] `tuned accelerator-performance` +3-5% pp, marginal tg (same blog, labeled estimate). Decode is GPU/memory-bound; EPP matters mostly for the CPU-offload/MoE-on-CPU cases. |
| IOMMU bypass (PerfOpt, Linux 7.4) | **[M]** [Phoronix](https://www.phoronix.com/review/amd-perfopt): up to 18-23% in Lemonade/llama.cpp (Vulkan and ROCm) on Strix Halo/Strix Point/Krackan; prior-gen 7840U 4-12% ([prior-gen](https://www.phoronix.com/review/amd-perfopt-prior-gen/3)). Auto-enabled in 7.4 (`amdgpu.iommu_perfopt=0` to disable). Phoronix notes larger gains with a *smaller* memory carve-out. Our kernel is 7.3.4: not present. |
| GTT size | Capacity lever, not speed. `ttm.pages_limit` (4 KiB pages) + `ttm.page_pool_size`; `amdgpu.gttsize` deprecated. Default ~50% RAM. Vulkan/RADV can use all of GTT; ROCm may see less. `amd-ttm --set <GB>` helper exists ([AMD doc](https://rocm.docs.amd.com/en/docs-7.14.1/reference/system-optimization/rdna3-5.html)). |
| UMA carve-out size | AMD doc says keep BIOS reservation small and raise GTT [C]; Phoronix saw bigger PerfOpt gains with smaller carve-out [M]. Your 16 GB carve-out is a Lenovo BIOS choice; test 4-8 GB if available [unmeasured]. |
| RADV_PERFTEST etc. | No primary evidence of an effect on llama.cpp for gfx1152. Coopmat is default-on for GFX11 on RADV (26.x); the old `RADV_PERFTEST=coop_matrix` hack is not needed [C]. `RADV_DEBUG=` is for diagnosing, not speed. |
| Hugepages / THP | [C] no measured llama.cpp-on-iGPU data found; GPU buffers are TTM-managed so THP has little reach. Skip. |
| mmap vs no-mmap | **[M]** #31957: iGPU load default (no mmap) 672 vs 600 pp with mmap; load-time gain. `--no-mmap` is the default behavior on such devices. |
| amd_iommu=off | [M, estimated] +1-2% (blog); breaks NPU (FLM doc says IOMMU must stay on). Skip. |
| Thermal | Same blog: tg variance higher in performance mode, possible throttling [M]; log `sensors` during the long cell. |

## 5. XDNA2 NPU on Linux (as of 2026-11-23)

- Driver: `amdxdna` mainline in kernel 7.0+ (or `amdxdna-dkms` on 6.18/6.19); firmware >= 1.1.0.0; linux-firmware >= 20260221 ([Lemonade FLM Linux doc](https://lemonade-server.ai/flm_npu_linux.html)) [M/doc]. Don't boot `amd_iommu=off`. memlock unlimited. We run kernel 7.3.4, so the driver is present; firmware must be checked: `cat /sys/bus/pci/drivers/amdxdna/*/fw_version`.
- Stack: [FastFlowLM](https://github.com/FastFlowLM/FastFlowLM) (now under ROCm org, v1.0.13 on 11-23 added a HIP-EP iGPU path; Linux support since 03-2026; orchestration MIT, NPU kernels binary-licensed, free incl. commercial) served via Lemonade 10.x. Documented distros: Ubuntu 24.04/25.10/26.04, Debian 13, Arch; **openSUSE not listed** (source build `cmake --preset linux-default`) [doc]. Krackan Point = "Kraken Point/Strix Point" 300-series: supported [doc]. XDNA1 not supported.
- Models: FLM list covers Llama, Qwen3.x, Gemma, gpt-oss, DeepSeek-distill, Phi, LFM, Nemotron Bolt, etc. Context claimed to 256k for small models; Qwen3.8-27B benchmark capped at 16k.
- **Measured speed** ([FLM Qwen3.8 results](https://fastflowlm.com/docs/benchmarks/qwen3.8_results/), v1.0.7, Ryzen AI 5 340 Kraken Point, 64 GB): Qwen3.8-27B decode 2.0-2.7 tok/s, prefill ~105-113 tok/s [M, vendor]. Secondary claim: Llama-3.2-3B ~28 tok/s at <2 W [C, DEV.to guide]. Strix Halo hybrid (NPU prefill + iGPU decode) numbers like 50 tok/s for gpt-oss-120B are [C] and not applicable to Krackan (narrower memory bus).
- llama.cpp has no XDNA backend ([#21725](https://github.com/ggml-org/llama.cpp/issues/21725) open feature request).
- Verdict: Linux-capable now, but decode is bandwidth-capped like the iGPU and ~10x slower on large dense models; it wins only on power. Not a quality-first cell. Optional side cell: a <=4B model for efficiency comparison. Per-family pages for gpt-oss/Nemotron Bolt not read (rate/403); check [benchmarks index](https://fastflowlm.com/docs/benchmarks/) if a small-MoE NPU cell is wanted.

## Gaps / caveats
- No primary data on gfx1152 Vulkan for any Oct-Nov PR; all gains above are on gfx1100/1151/1201/NVIDIA. Re-benchmark A/B per PR using the kill-switch env vars.
- Phoronix PerfOpt pages: images only via fetch; text claims quoted, per-model numbers not extracted.
- Quant-KV quality on Vulkan: no primary measurement found.
- Searched but not found: Mesa 26.2/26.3 gfx1152 RADV commits, RADV env-var effects, hugepage effects, per-request thinking-budget field.
