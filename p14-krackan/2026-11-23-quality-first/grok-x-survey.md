I'll search X since early November and check Hugging Face and GitHub primary pages for Krackan/Strix-class iGPU inference, then separate measured speeds from claims.The plan is a quality-first sweep for the P14 and a 32 GB laptop. I’ll pull five separate threads—new models, Inkling, Qwen3.8, Vulkan/NPU, and thinking budgets—and check each claim against primary pages.Notes folder is ready. Starting the five research threads in parallel.

I'll start by reading the research instructions, then gather

I'll start

I'll start

 by

 primary

 reading

 by

 sources

 the

 reading

 research

 on

 the

 skill

 research

 instructions

 thinking

,

I'll start

 skill

 on

 then

 by reading

 sweep

 vs

 instructions

 the

 recent

 research

 off

 model

 instructions

,

 releases

,

 for

 against

 then verify

 then verify

 small

 the

 In

 

I'll start by reading the

 Q

kling

 local

 research

64

 

 skill

wen3

 GB

 instructions

2

 models

.

 Mini

,

 /

's

8

.

 then

 ~

 model

 gather

 releases

 primary

90

 facts

 sources

 GB

,

 and

 on

/

 G

 November

s

 

 i

GU

 the

GPU

2026

 constraints

F sizes

 llama

 live

.cpp

,

 Vulkan

 llama

.

/

.cpp

RADV

 llama

 MTP

 changes and

.cpp

 XDNA2

 PR

 N

 support

PU status

,

 status

.

.

 and iGPU speed reports from primary sources.

The notes need sourced answers on the model, PR 32704, and iGPU-class speed. I’ll pull the primary pages and recent posts in parallel.

The notes need primary dates, model cards, GGUF sizes, and llama.cpp MTP status. I'll search the

The

 Q

 notes

wen release

 need

 pages

 model-

 and

card defaults, same

 recent

-model on/

 reports

off measurements,

 in

 and cases where

 parallel

 thinking hurts small

.

 agents. I’ll pull those sources in parallel.

The notes need primary sources, so I’m searching recent releases and iGPU measurements in parallel rather than relying on older model knowledge.

Official cards exist for a dense 27B and a huge MoE, not a 35B-A3B. Next I’ll read the model cards, GGUF listings, and llama.cpp MTP notes, and look for iGPU measurements.

The first pass found November Vulkan FA work and Linux XDNA2 docs. Next I’ll pull the primary PRs, Mesa notes, and the flags people actually measure.

The first pass found a same-model coding split and several model-card defaults. Next I’ll open the primary cards and the pages that actually report deltas.

November releases are crowded. Next I’ll pull primary cards for the models that can actually fit ~90 GB/s, and separate those from Halo and Apple numbers.

PR 32704 is merged on master. I’ll write the notes with that status, the GGUF split, and the iGPU-class speed evidence separated from Halo and discrete numbers.

Primary cards confirm a dense 27B and a datacenter MoE, not a 35B-A3B. I’ll write the sourced notes, including the bandwidth estimate and the iGPU measurements that do and do not transfer.

The same-model agent split is in the pi-adapter card, and the model cards disagree on whether thinking can actually be turned off. I’ll write that up with the token-cost numbers and the gaps labeled.

The 860M is gfx1152, not gfx1150/gfx1151. I’m writing the sourced notes with that split, and with Halo and discrete numbers kept separate.

Kolibri 1.1 is the only in-window model with a head-to-head against Qwen3.6-35B-A3B and a quant that can fit 64 GB. I’m writing that up with the fit/speed failures called out separately.

Notes are in `research_notes/Krackan quality first sweep/inkling.md`.

PR **32704 is merged**. It landed on `ggml-org/llama.cpp` master on 2026-11-21 at 11:10:39Z as `690b87d88151dbd775bb6eff5581663688785928`. The looped architecture itself is the earlier PR 32694 (`29b52d3`, merged 2026-11-20). The scale bug drops per-expert NVFP4 scales on loop passes 2 and 3. Unsloth files go from perplexity ~130–168 to ~8.5. ggml-org IQ4_NL is unchanged at 7.69.

Inkling 2 Mini is Thinking Machines Lab’s Apache-2.0 looped MoE from 20 November 2026: 26.4B stored, 3.4B active, ~5.4B effective, layers 6–17 run three times, 8 of 128 experts, 1M context, text and image in. Weights: https://huggingface.co/thinkingmachines/Inkling-2-Mini.

DSpark in llama.cpp is still open (PR 32218). Unsloth’s own build runs a 0.4 GB draft head. No n-gram result turned up. Ollama’s library entry is the 20 GB Mac/MLX build. LM Studio lists an 18 GB `inkling2_loop` GGUF with reasoning effort defaulting to high.

No 860M or 890M tok/s figure showed up. The only iGPU-class numbers are poorly specified 780M reports around 11–17 tok/s. Strix Halo mainline Q4 is about 24 tok/s and does not transfer. On ~28 GB usable, `UD-Q4_K_XL` (17.63 GB) is the quality pick. On 64 GB, `UD-Q8_K_XL` (22.87 GB) is the one that still leaves KV room. Sampling from Unsloth and Vals is temperature 1.0, top_p 1.0, top_k 0, min_p 0. Versus Qwen3.8-27B the lab’s table is mixed (AA Index 20.1 tied). There is no real local comparison with Qwen3.6-35B-A3B.

Notes are in `research_notes/Krackan quality first sweep/qwen38.md`.

Qwen released two official Qwen3.8 open weights in August 2026, and neither is a 35B-A3B. **Qwen3.8-27B** (Apache-2.0, 2026-08-14) is a dense vision-language model with 262,144 context and one MTP layer (`mtp_num_hidden_layers: 1`, architecture `qwen3_5`). **Qwen3.8-2.4T-A95B** (2026-08-12) is a text-only MoE, 2.4T total / 95B active, under the non-Apache Qwen3.8-Max license. **Qwen3.8-Flash-Next** is a separate sparse preview (125B with 6B active, plus a 51B n-gram table). Official **Qwen3.8-35B-A3B** was not found.

Unsloth and bartowski GGUFs exist; Qwen does not publish one. On ~28 GB usable, Q6_K (~24 GB) and below fit as weights; Q8_0 (~29 GB) does not. On 64 GB, Q8_0 fits with a long KV cache; BF16 (~55 GB) does not. llama.cpp uses the same flag as Qwen3.6: `--spec-type draft-mtp` (not `--spec-type mtp`), in builds from August through at least b12498 on 2026-11-20. Flash-Next MTP was still a different, broken path as of 2026-09-20. The template still raises if a system message is not first; community fixes were updated as late as 2026-11-19.

No public **860M** tok/s row exists. The only detailed iGPU llama.cpp point is an unverified 780M Q3_K_M run with MTP off at **5.8 tok/s**. An 890M **2.7 tok/s** mention has no quant or flags. Halo, discrete, and Apple numbers are not transferable.

Vendor tables show the 27B well ahead of **Qwen3.6-27B** on SWE-bench Pro (61.7 vs 53.5) and DeepSWE (42.2 vs 13.3). There is no public comparison to **Qwen3.6-35B-A3B** or Inkling. BenchLeader’s blended index has the 27B slightly below Qwen3.6-27B-thinking and weakest in agents and tools.

Bandwidth estimate at 90 GB/s, not a measurement: Q4_K_M is about **5.3 tok/s**, IQ3_XXS about **7.2–7.5**, Q2_K about **8.5**. Q4 and above miss 8 tok/s on the weight read alone. MTP can beat that only by accepting extra tokens per read, and no public iGPU log shows that.

Notes are in `research_notes/Krackan quality first sweep/vulkan-npu.md`. Every claim is tagged and linked.

The Radeon 860M is **gfx1152** (PCI `1002:1114`, 8 CUs), not gfx1150 (890M) or gfx1151 (8060S). The November Vulkan change that names RDNA3 is **#31323** (merged 2026-11-14): coopmat1 Flash Attention prefill, tested only on Strix Halo and an R9700, with plots and no numeric table. **#32415** and **#32466** are Windows AMD driver crash workarounds. No November llama.cpp Vulkan speedup was measured on an 860M, 890M, or 780M.

`power_dpm_force_performance_level=high` roughly doubled the token generation on one 890M and did nothing useful on a Krackan 840M. `profile_peak` ran hotter for no gain. `RADV_PERFTEST=nogttspill` is discrete-VRAM advice. Mesa **26.3.0** (2026-11-09) fixes a discrete PCIe command-buffer check (up to 13% llama.cpp decode), not an iGPU shader path. A larger UMA carve-out still speeds up the Vulkan decode on a measured 890M even though GTT maps system RAM.

Linux XDNA2 LLMs are not Windows-only (FastFlowLM and Lemonade, Krackan listed), but they need firmware ≥ 1.1, kernel 7.0+ `amdxdna`, and a matching XRT. A Ryzen AI 7 350 report from 2026-11-15 enumerates the NPU (`1022:17f0`, firmware `17f0_10/npu_7.sbin`) and then fails in userspace. No tokens/s figure was found for the PRO 350.

Notes are in `research_notes/Krackan quality first sweep/new-models.md`.

**Kolibri 1.1** (Aleph Alpha, 23 Nov 2026) is the only in-window model with a head-to-head against Qwen3.6-35B-A3B that also clears the bandwidth screen and has a GGUF that fits 64 GB. It is 75.1B total / 3.44B active, sparse-attention MoE, Apache-2.0, native 262K context. Official GGUFs: Q4_K_M is 45.5 GB, Q3_K_M is 36 GB. llama.cpp master does not load it; the card points at open PR [#32891](https://github.com/ggml-org/llama.cpp/pull/32891).

Aleph’s own table (vendor, not independent): overall 73.2 vs Qwen3.6-35B-A3B at 67.3. τ-bench 67.1 vs 63.9, SWE-bench Verified 70.4 vs 70.2, BFCL v4 62.7 vs 67.1 (Qwen wins). No 780M, 860M, or 890M tok/s exists. A 64 GB M5 Pro run (57–76 tok/s, 41 GB at 64K) is Apple-only. IQ1/IQ2 files (16.6–18.9 GB) are the only ones that fit a 32 GB laptop, and those quants are not in the quality table.

Everything else that looks stronger fails the screen: GLM-5.3-Flash, Hy4 Flash, ERNIE 5.5 Flash, DeepSeek V4.1, Kimi K3.1 Pro, and MiniMax M3.1 are too big and/or too wide to hit 8 tok/s. Nemotron 3.5 Lightning fits 32 GB and loses that same Aleph table. Edge0-145B is CUDA-only, not llama.cpp. No 860M measurement turned up at all.

Notes are in `research_notes/Krackan quality first sweep/thinking.md`.

Thinking-on is a large agent-quality gain for stock Qwen3.8-27B and a small, expensive gain on short coding. There is still no clean on/off agent result for Qwen3.6-35B-A3B or Inkling 2 Mini.

- **Qwen3.8 agent (pi harness, harness-hub, corrected 2026-11-19):** base model at `xhigh` with a 32k per-call cap scored **74.5% vs 39.2%** thinking-off on SWE-bench Pro hard 51, and **54.2% vs 41.0%** on a Terminal-Bench slice. Median bill is about **17k–49k generated tokens** per task. A **16k cap hid ~10 points** (the retracted 64.7%). One attempt, authors of the adapter.
- **Qwen3.8 and Qwen3.6 coding (TokenWatt, 2026-11-20, not agent):** after one retry, **73.1% → 78.9%** and **78.3% → 82.3%**. Qwen3.8’s first-try score fell, and **41 of 247 attempts hit 32k tokens with no code**. Median attempt **11,863 vs 389** tokens (3.8) and **5,368** with thinking on (3.6).
- **Cards:** Qwen3.8 defaults to `xhigh`, `preserve_thinking` on, temperature **1.0** thinking / **0.7** off. Qwen3.6 is binary `enable_thinking`, no `reasoning_effort`, preserved thinking **off** unless enabled, temperature **1.0** (or **0.6** for precise coding). Inkling defaults to effort `high` (0.9) and the vendor says minimum effort does **not** turn reasoning off; it also warns of debug loops.
- **At 8–20 tok/s** those token counts are minutes per short thinking attempt and on the order of an hour per hard Qwen3.8 `xhigh` task. A 2k cap plus `low` is the only packaged alternative that has been run on SWE-bench issues, and that comparison is a whole harness, not a pure budget sweep.

The five notes are in. A few claims would change the overnight run if they are wrong, so I am checking those primary pages before writing the report.

After this check finishes, I will move directly to coordinating the report writer.

I'll start by reading the research instructions and the five notes, then check each load-bearing claim against the live page.The notes are in. Next I’ll open the primary GitHub and Hugging Face pages the claims depend on and record what those pages actually say.PRs 32704, 32694, and 31323 match the notes. Kolibri and the thinking table are live; I’m checking the comparison cells, GGUF sizes, and the other named models.The verification file is still unwritten. I'll read the researcher format, then record only what the live pages already showed.The format is fixed. I'll pull the saved page dumps and the note claims so the write-up quotes only text that is actually on those pages.A few Kolibri cells and model-existence claims were still loose. I'll pull those from the saved page and the live cards before writing the correction.The live pages are in. I'll write the verification note with a status on each claim and only the sentences those pages actually contain.The verification record is in `research_notes/Krackan quality first sweep/verification.md`. The five source notes were not edited.

**CONFIRMED**
- PR 32704 is merged (2026-11-21T11:10:39Z, `690b87d88151dbd775bb6eff5581663688785928`). PR 32694 is merged (2026-11-20T22:01:08Z, `29b52d398b294509746ec0a3f28948a3107c0213`).
- Inkling 2 Mini is `thinkingmachines/Inkling-2-Mini`, released November 20, 2026, Apache 2.0, 26.4B / 3.4B active, 24-layer looped MoE.
- Kolibri 1.1 is 75,128,393,984 total / 3,439,874,304 active, Apache 2.0, released 23 November 2026. The Qwen3.6-35B-A3B cells are on the card (Overall 73.2 vs 67.3, SWE-Bench Verified 70.4 vs 70.2, TerminalBench 35.6 vs “–”). τ-bench average 67.1 vs 63.9 and the GPU-hour figures 0.208 / 0.816 / 0.244 are on the Aleph blog.
- PR 31323 is merged; the body says it was tested on Strix Halo and an R9700.
- Thinking on/off: SWE-bench Pro hard 51 is 39.2% vs 74.5%; Terminal-Bench 2.1 on the 83-task slice is 41.0% vs 54.2%.
- 890M: auto tg128 3.21–3.32, high 7.01 ± 0.02. 840M (Ryzen AI 340, RADV KRACKAN1): auto tg128 11.15 ± 0.07, high 10.88 ± 0.06.

**CONTRADICTED**
- `new-models.md` says PR 32891 “was not opened.” It was opened 2026-11-23T14:48:48Z and is still open, not merged, `mergeable_state: dirty`.
- `Qwen/Qwen3.8-35B-A3B` is a 404. The note that no official 35B-A3B exists matches that.

**PARTIAL**
- FastFlowLM lists “300-series | Kraken Point, Strix Point | Supported.” It does not say Krackan or Ryzen AI 7 350.
- Kolibri GGUF gigabyte sizes are not in the raw GGUF README, so that list was not re-quoted.
- Qwen3.8-27B API `createdAt` is 2026-08-05; the note’s 14 Aug news-list date was not re-opened. MTP is `mtp_num_hidden_layers: 1`, license `apache-2.0`. Official MoEs that do exist are `Qwen3.8-2.4T-A95B` and `Qwen3.8-Flash-Next`.

I'll start by reading the report-writer instructions and the research notes so the synthesis follows the required format.The notes disagree in a few places, so I’m checking the report folder and applying the verification corrections before writing.Verification overrides the notes on Kolibri’s PR, the missing Qwen MoE, Inkling’s merge, and the iGPU power numbers. I’ll write the report from those corrections.The report is at `reports/Krackan quality first sweep.md`.

Tonight’s quality pick is **Inkling 2 Mini on llama.cpp master** (Q8_0 on 64 GB if `tg128` stays at or above 8 tok/s, otherwise UD-Q4_K_XL / IQ4_NL; the 32 GB pick is that Q4-class file). PR 32704 merged on 2026-11-21, so plain decode does not need a side build. DSpark is still unmerged. **Kolibri 1.1 is out:** PR 32891 was opened 2026-11-23, is still open, and is `mergeable_state: dirty`, and it does not name Vulkan. There is no official Qwen3.8-35B-A3B. The only 9.3 tok/s Qwen3.8-27B figure is this box’s internal 2026-11-13 IQ3_XXS+MTP log. Public bandwidth math puts Q4 near 5 tok/s, and that math is an estimate. Strix Halo numbers do not apply.

Run **Inkling 2 Mini on llama.cpp master** tonight. The full sourced write-up, with evidence grades and URLs, is in `reports/Krackan quality first sweep.md`.

**64 GB pick:** ggml-org **Q8_0** (27.8 GB), plain decode, temperature 1.0, top_p 1.0, top_k 0, `reasoning_effort=high`, with a hard output cap. If the first `tg128` is under 8 tok/s, drop to **UD-Q4_K_XL** (17.63 GB) or ggml-org **IQ4_NL** (17.6 GB). Keep Qwen3.6-35B-A3B + MTP as the control. **32 GB pick:** that same Q4-class Inkling file. Q8_0 does not fit once the OS and loop KV are counted.

**Inkling no longer needs the PR #32704 side build.** That loop-scale fix merged on 2026-11-21 as `690b87d`. The architecture PR #32694 merged the day before. Tonight’s binary should also include the tokenizer fix (`d2bceda3`, 22 Nov) and the flash-attention compact-bias fix (`2392423`, 23 Nov), or flash attention can be “on” while the activation tensors still explode. DSpark (PR #32218) is still open, so leave speculative decoding off. There is **no 860M tok/s**. The only same-class measurement is @Ubunta on an **890M** at a bus the author calls ~120 GB/s: Inkling **9–10.5 tok/s**, an unnamed ~17 GB Qwen **8–14 tok/s** (primary measurement, faster memory than this DDR5-5600 box). A proportional cut to ~90 GB/s is an estimate and can land under 8. Strix Halo figures around 24 tok/s do not transfer. Sampling above is what Unsloth and the card publish. The lab’s table versus Qwen3.8-27B is mixed (AA Index 20.1 tied). There is no head-to-head against Qwen3.6-35B-A3B. Minimum reasoning effort does **not** turn reasoning off, and the vendor warns of debug loops.

**Kolibri 1.1 is out for tonight.** Aleph Alpha, 23 Nov, 75.1B total / 3.44B active, Apache-2.0. Their own table beats Qwen3.6-35B-A3B overall (73.2 vs 67.3) and is mixed on agent rows (BFCL v4 62.7 vs 67.1, Qwen wins). That is a vendor claim, hours old, not an independent eval. llama.cpp PR #32891 was opened today, is unmerged, and is `mergeable_state: dirty`. It names CPU, CUDA, and Metal, not Vulkan. No 780M/860M/890M tok/s exists. The 57–76 tok/s log is an M5 Pro.

**Qwen3.8-35B-A3B does not exist** (the Hub id 404s). Qwen3.8-27B is the August dense model (`mtp_num_hidden_layers: 1`). MTP on llama.cpp is `--spec-type draft-mtp`, not `--spec-type mtp`. The 2.4T-A95B and Flash-Next MoEs do not fit. Public weight-only math at 90 GB/s puts Q4_K_M near **5.3 tok/s** and IQ3_XXS near **7.5**. That math is an estimate. The **9.3 tok/s** figure is this box’s internal 2026-11-13 IQ3_XXS + MTP log, not a public iGPU result. Keep that cell if you want a dense model that has already cleared 8 tok/s here. Do not treat Q4/Q5/Q6/Q8 as an 8 tok/s setup, and do not treat full-weight vendor scores as IQ3 scores. Vendor tables compare the 27B to Qwen3.6-**27B**, not to the 35B-A3B. Aleph’s separate overall has the 27B at 77.2 versus the 35B-A3B at 67.3.

**No November Vulkan change was measured on an 860M** (gfx1152, 8 CU). PR #31323 (coopmat1 Flash Attention prefill, merged 14 Nov) was tested on Strix Halo and an R9700, with plots and no tok/s table. Mesa 26.3.0’s llama.cpp note is a discrete PCIe bug, up to 13% decode, and does not apply to an iGPU. `power_dpm_force_performance_level=high` roughly doubled tg128 on one **890M** (3.21–3.32 → 7.01) and did nothing useful on a Krackan **840M** (11.15 → 10.88). Neither is this 860M. `RADV_PERFTEST=nogttspill` is discrete-VRAM advice. A larger UMA carve-out still sped Vulkan decode on one measured 890M even though GTT maps system RAM, so “carve-out does not matter” is contradicted on that machine and untested on this one. Linux XDNA2 is not Windows-only: FastFlowLM says “300-series | Kraken Point, Strix Point | Supported,” which does not name the Ryzen AI 7 350. A 15 Nov Ryzen AI 7 350 report enumerates the NPU and then dies on an XRT plugin mismatch. No tok/s. Do not put the quality run on the NPU.

**Thinking-on is a large agent gain on Qwen3.8-27B and a token bill this laptop will feel.** On the pi-adapter harness (one attempt, corrected 19 Nov): SWE-bench Pro hard 51 is **39.2% off vs 74.5% at `xhigh`**, and a Terminal-Bench 2.1 slice is **41.0% vs 54.2%**. A 16k cap hid about 10 points versus 32k. Median bills are on the order of 17k–49k generated tokens per task, which at ~10 tok/s is tens of minutes to over an hour. On short coding (TokenWatt, 20 Nov) the same switch is small, and Qwen3.8’s first try got worse. There is still **no** clean on/off agent result for Qwen3.6-35B-A3B or for Inkling. Cap-hits should be logged separately from wrong answers.
