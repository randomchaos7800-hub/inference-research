# New models since 2026-10-15 that could beat Qwen3.6-35B-A3B on a 64 GB / ~90 GB/s AMD iGPU

Window: 2026-10-15 through 2026-11-23. Hardware screen used throughout: decode is roughly bandwidth / (active params × bytes/weight). At ~90 GB/s and Q4 (~0.5 byte/weight), ~3–4B active is ~45–60 tok/s theoretical, ~10B active is ~18 tok/s, ~16B active is ~11 tok/s and borderline, ~27B+ dense is ~6–7 tok/s and misses 8 tok/s. All weights must also reside in RAM (expert streaming from disk does not hold 8 tok/s). A 32 GB laptop is treated as ~28 GB usable after OS and browser. Strix Halo, Apple, and discrete-GPU tok/s are not iGPU results.

Tags: PRIMARY MEASUREMENT, VENDOR CLAIM, SECONDARY, UNVERIFIED. Inkling 2 Mini and Qwen3.8 are not deep-dived; they appear only where a source uses them as a baseline.

## Which new or updated models pass the 64 GB and ≥8 tok/s screen?

### Takeaway
Kolibri 1.1 (Aleph Alpha, 23 Nov 2026, 75B total / 3.44B active, Apache-2.0) is the only in-window open model with a published head-to-head against Qwen3.6-35B-A3B, active params that clear 8 tok/s on paper, and an official GGUF that fits 64 GB. It does not fit a 32 GB laptop except at IQ1/IQ2, where the vendor quality table does not report those exact quants. No 860M, 780M, or 890M tok/s number exists for it. Everything else that is clearly stronger on agent benches (GLM-5.3-Flash, Hy4 Flash, ERNIE 5.5 Flash, DeepSeek V4.1 Flash, Kimi K3.1 Pro, MiniMax M3.1) fails the RAM screen, the bandwidth screen, or both.

### Cited Findings
- November 2026 open-weight text models on the Jiufeng release index that are even candidates: Kolibri is not on that index (it shipped the same day, 23 Nov); the index does list Edge0-145B (23 Nov), DaisyRose-27B (20 Nov), Hy4 flash (16 Nov), ERNIE 5.5 Flash Preview (11 Nov), Ripple-65B Preview (5 Nov), Lion-ER-35B-A3B (4 Nov), Arete-27B (8 Nov), Axion 1.0 (21 Nov), LongCat-2.5 1.6T (15 Nov), and Nemotron-Labs-Sigma (21 Nov). — [Jiufeng November 2026 releases](https://blog.jiufeng.ai/releases/2026-11)
- Qwen3.7 has no public weights (Max/Plus/Flash are API-only; Max dated 20 May 2026). Qwen4 Max (16 Nov 2026) is a closed API. Neither can run locally. — [MorphLLM Qwen 3.7](https://www.morphllm.com/qwen-3-7); [SF·SIX Qwen lineup, checked 2026-11-23](https://sfsi.exchange/developers/qwen)
- GLM-5.3-Flash is 320–321B total / 18B active. Unsloth GGUF sizes start at UD-IQ1_S 93.1 GB and UD-Q2_K_XL 109 GB. Smallest published quant does not fit 64 GB. — [unsloth/GLM-5.3-Flash-GGUF](https://huggingface.co/unsloth/GLM-5.3-Flash-GGUF)
- Hy4 flash weights (17–18 Nov 2026) are ~220B total with ~12B active (launch post said 224B / 12B). Reported GGUF sizes are IQ2 135 GB, Q3_K 155 GB, Q4_K_M 168 GB. Does not fit 64 GB. 12B active at Q4 is ~6.7 tok/s theoretical even if it fit. — [RouterPlus, 18 Nov 2026](https://routerplus.com/news/hy4-flash-open-weights-tencent-hy-license); [TheHype, 18 Nov 2026](https://thehype.news/hy4-flash-open-weights/)
- ERNIE 5.5 Flash Preview (11 Nov 2026) is 280B total / 14B active, 1M context. Post-trained weights were promised by 25 Nov and were not up on 12 Nov. 14B active at Q4 is ~7.8 tok/s theoretical, and 280B does not fit 64 GB at a usable quant (~70 GB even at ~2 bit). — [Baidu ERNIE post](https://x.com/Baidu_ERNIE/status/2120425542688379314); [ModelFit, 12 Nov 2026](https://modelfit.io/blog/ernie-5-5-flash-preview-api-only-weights-soon)
- DeepSeek-V4.1-Flash is listed at 552B–763B total with files on the order of 510 GB, and DeepSeek V3.2 is 671B / 37B active (Dec 2025, pre-window). MiniMax-M3 / M3.1-Flash are ~427–428B. Kimi K3 is ~2.78T. MiMo-V2.6-Pro is 1.02T / 42B active (Sep 2026). None fit 64 GB. — [Guide to AI, 2 Nov 2026](https://guidetoartificialintelligence.com/en/learn/which-open-weight-model-compared/); [Hong Kong AI Podcast, 17 Nov 2026](https://hongkongaipodcast.com/blog/chinese-ai-models-november-2026); [DataLearnerAI V3.2 / GLM-4.7 / M2.1 table](https://www.datalearner.com/benchmark-compare/qwen3-coder-next/deepseek-v3-2/glm-4-7/minimax-m2-1-preview)
- Hy4 (not Flash), VRAMGlass row dated 20 Nov 2026: 770B total / 49B active, 4-bit size 470 GB. Fails. — [VRAMGlass model table](https://vramglass.com/model)
- Edge0-145B (weights 11–12 Nov 2026): 145B total / 10.12B active, Q3_K weights 40.81 GiB, NVFP4 47.79 GiB. Active-param math clears 8 tok/s (~18 tok/s at ~0.4 byte). The weight file plus OS does not fit 32 GB. On 64 GB it is tight once KV and the 51.2B memory-mapped n-gram table are counted, and the runtime is not llama.cpp. — [edge0.ai model page](https://edge0.ai/models/edge0-145b); [Edge0 GitHub model doc](https://github.com/Edge0-AI/Edge0/blob/main/docs/models/edge0-145b.md)
- Nemotron 3.5 Lightning is 30B / 3B active (released 11 Aug 2026, BF16 card touched 13 Nov 2026). A community APEX “mini” GGUF is 13.66 GiB. It fits 32 GB and clears the bandwidth screen. On Aleph Alpha’s own shared table it scores below Qwen3.6-35B-A3B (see quality section). — [NVIDIA BF16 card](https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16); [Myric APEX GGUF](https://huggingface.co/Myric/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-APEX-GGUF)
- Qwen3.6-27B is a pre-window dense 27B (released 22 Apr 2026). Bartowski refreshed the GGUF on 17 Nov 2026 to add MTP tensors. Q4_K_M is 18 GB, so it fits 32 GB and 64 GB, but 27B dense at Q4 is ~6.5 tok/s theoretical and misses 8 tok/s unless MTP is measured to multiply decode. No such iGPU measurement was found. — [bartowski/Qwen_Qwen3.6-27B-GGUF](https://huggingface.co/bartowski/Qwen_Qwen3.6-27B-GGUF)

### Inferences
- Pass, 64 GB, quality case still open: Kolibri 1.1 at Q3_K_M (36 GB) through Q4_K_M (45.5 GB). Q5_K_M (53.4 GB) leaves little room for OS plus a long KV cache. Q6_K (61.8 GB) and Q8_0 (80 GB) fail 64 GB.
- Pass, 32 GB, quality likely worse and not tabulated for those exact files: Kolibri IQ1_M 16.6 GB and IQ2_XXS 18.9 GB. IQ2_XS 21.3 GB is only viable with a short context.
- Pass the hardware screen, fail or unproven on “beats Qwen3.6”: Nemotron 3.5 Lightning; Gemma 4 26B-A4B (pre-window); gpt-oss-20b (pre-window).
- Fail the screen: Hy4 Flash, Hy4, GLM-5.3-Flash, GLM-4.7 (358B / 32B active), ERNIE 5.5 Flash, DeepSeek V3.2 and V4.x Flash, MiniMax M2/M2.1/M3/M3.1, Kimi K2/K3/K3.1 Pro, MiMo-V2.6-Pro, LongCat-2.5, Qwen3.6-27B and Qwen3.8-27B dense, Gemma 4 31B dense.
- Edge0-145B / 120B are a separate bucket: bandwidth-ok on active params, memory-tight, not a llama.cpp Vulkan model.

### Gaps
- No primary card was opened for Axion 1.0, Lion-ER-35B-A3B, DaisyRose-27B, Arete-27B, Drex Max v1, Ripple-65B, Granite Switch 4.1, or Nemotron-Labs-Sigma. Several of those names imply a 27–65B dense model, which would miss 8 tok/s, but that is not confirmed here.
- No in-window local-fit release was found for Ling / Ring / inclusionAI, StepFun, InternLM, Yi, Phi, Cohere, Llama 4 small, Arcee, Magistral, or a new small Devstral. Absence is from the November index plus targeted searches, not from an exhaustive HF crawl.
- Official GLM-4.7-Flash (as opposed to community “30B-A3B” GGUF names) was not confirmed on a Z.ai card.

## What are the exact specs of the models that matter?

### Takeaway
Kolibri 1.1 is a 75.13B / 3.44B MoE (2 dense layers + 48 MoE layers, 384 routed experts, 6 active + 1 shared) with sparse attention, native 262,144 context and a 1,048,576 extension, German and English, tool calling, and reasoning effort. Edge0-145B is a latent MoE rebuilt from Qwen3.8-Flash-Next (48 layers, 512 experts, 10 routed + 1 shared, 10.12B active, 256K, MTP draft). Nemotron 3.5 Lightning is a Mamba-2 hybrid MoE with MTP, 30B / 3B, 1M context, but it is an August model.

### Cited Findings
- Kolibri 1.1, Aleph Alpha Research, release date 23 Nov 2026. Total parameters 75,128,393,984. Active per token 3,439,874,304. Architecture: transformer, 2 dense layers then 48 MoE layers, 384 routed experts, 6 selected per token, 1 shared expert, 4:1 sliding-window to sparse attention. Context 262,144 native, up to 1,048,576. Reasoning mode and tool calling: yes. Languages: German and English. Knowledge cutoff 18 Jun 2026. Unquantized footprint stated as ~77.6 GB. License Apache 2.0. — [Aleph-Alpha/Kolibri-1.1](https://huggingface.co/Aleph-Alpha/Kolibri-1.1); [launch blog](https://aleph-alpha.com/en/blog/kolibri-1-1/)
- Sparse attention, as described on the blog: each token attends to the 2,048 most relevant tokens plus the 128 most recent; layers share KV. VENDOR CLAIM of up to 14× decode throughput vs Kolibri 1.0 at 1M context was measured on 4× B300 with vLLM, not on an iGPU. — [Kolibri 1.1 blog](https://aleph-alpha.com/en/blog/kolibri-1-1/)
- Kolibri 1 (the base, 3 Oct 2026, still relevant because llama.cpp merged that arch in-window): 78,103,074,560 total, 3,457,573,120 active, 50 layers, 384 routed + 1 shared, sliding window 513 interleaved 4:1 with full attention. Context advertised 1,048,576, recommend ≤262,144. FP8 footprint ~78 GB. Apache 2.0. — [Aleph-Alpha/Kolibri-1](https://huggingface.co/Aleph-Alpha/Kolibri-1); [llama.cpp b11709 notes](https://github.com/ggml-org/llama.cpp/releases/tag/b11709)
- Edge0-145B: 145B total, 10.12B active, 48 layers (36 linear-attention, one indexed-attention layer every 4), 512 routed experts, top-10 + 1 shared, latent width 1792, expert pool 84.6B, PLE 51.2B fp8 n-gram table memory-mapped, MTP draft 1.26B. Context 256K with int8 KV and a 32K resident window. Sibling Edge0-120B: 120B total / 8.64B active, Q3_K 27.98 GiB, NVFP4 32.96 GiB. Base model Qwen3.8-Flash-Next. Engine is edge0-infer (Strata fork), Linux/Windows, NVIDIA GPU, CUDA 13. — [edge0.ai](https://edge0.ai/models/edge0-145b); [GitHub doc](https://github.com/Edge0-AI/Edge0/blob/main/docs/models/edge0-145b.md); [HF Q3_K repo](https://huggingface.co/Edge0/Edge0-145B-q3k)
- Nemotron 3.5 Lightning: 30B total / 3B active, MoE hybrid Mamba-2 + attention, MTP, context up to 1M (256K named for a single H100). Release date on the card 11 Aug 2026 / “Hugging Face — 08/11/2026”. License OpenMDW 1.1. Card languages: English plus coding, Spanish, French, German, Italian, Japanese. Myric’s GGUF read of the architecture: `nemotron_h_moe`, 52 layers of which 6 are full attention, 128 routed experts + shared, and that quantizer counts 31.6B rather than 30B. — [NVIDIA card](https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16); [Myric APEX GGUF](https://huggingface.co/Myric/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-APEX-GGUF)
- Qwen3.6-35B-A3B remains the April 2026 baseline (open weights, Apache-2.0, 262K, ~3B active, ~36B total). No new Qwen3.6 size shipped in this window. Qwen3.6-27B is dense ~27.8B, architecture `qwen35` on the Bartowski card, Apache-2.0, MTP tensors added in the 17 Nov GGUF. — [QwenLM/Qwen3.6 README](https://github.com/QwenLM/Qwen3.6/blob/main/README.md); [bartowski Qwen3.6-27B GGUF](https://huggingface.co/bartowski/Qwen_Qwen3.6-27B-GGUF)
- Gemma 4 26B-A4B, used by Aleph as a same-class baseline: VRAMGlass lists 25.2B total / 3.8B active, 4-bit 16.9 GB, released 2 Apr 2026, Apache-2.0. Dense Gemma 4 31B is 30.7B / 30.7B, 4-bit 18.3 GB, same date. Pre-window. — [VRAMGlass](https://vramglass.com/model)
- gpt-oss-120b, same Aleph table: 116.8–117B total / 5.1B active, native MXFP4, released 5 Aug 2025. gpt-oss-20b is 20.9B / 3.6B active. Pre-window. — [VRAMGlass](https://vramglass.com/model); [shattered.io comparison, 22 Nov 2026](https://shattered.io/fr/gemma-4-vs-gpt-oss-vs-nemotron-3-5-modeles-ouverts-comparatif-2026/)

### Inferences
- Kolibri’s 3.44B active at Q4 is ~52 tok/s theoretical at 90 GB/s before attention overhead. Sparse attention is the part that could keep long-context decode from falling apart on a 90 GB/s bus; that advantage is argued from the architecture, not measured here.
- Edge0’s 10.12B active at Q3 (~0.4 byte) is ~22 tok/s theoretical if the active experts actually stream from DRAM. The memory-mapped 51.2B PLE table can erase that if it faults from disk.
- A 27B or 31B dense model does not become an 8 tok/s model by fitting in RAM. MTP or a loop can change the constant, but no iGPU measurement of Qwen3.6-27B MTP was found.

### Gaps
- Exact expert count, layer count, and whether MTP is wired for Kolibri 1.1 inside llama.cpp are on the model card for the architecture but the llama.cpp PR diff was not read.
- Edge0 “29 GB peak” and “12 GB VRAM” claims conflict with a 40.81 GiB Q3_K file. Which bytes stay resident was not verified past the vendor doc.
- Nemotron 3.5 Super VL (120B / 12B, OpenMDW) and Bolt 74B-A9B were only seen in secondary roundups. 12B active at Q4 is ~6.7 tok/s and fails the screen if those counts are right. Bolt’s 9B active would pass on paper. Primary cards were not opened.
- Ripple-65B’s active-param count was not found. If it is dense 65B it fails the speed screen badly. llama.cpp v1.0.0 claims a Ripple architecture, which does not make it fit.

## GGUF availability, quant makers, and sizes that fit 32 GB or 64 GB

### Takeaway
Kolibri 1.1 has official Aleph Alpha GGUFs today, not unsloth/bartowski/city96. The 64 GB picks are Q3_K_M (36 GB) and Q4_K_M (45.5 GB). The 32 GB picks are only IQ1_M (16.6 GB) and IQ2_XXS (18.9 GB), and those quants are not in the quality-delta table. No other in-window quality candidate has a GGUF that fits this machine except community Nemotron Lightning files and the Qwen3.6-27B MTP refresh, which misses the speed screen.

### Cited Findings
- Official repo: [Aleph-Alpha/Kolibri-1.1-GGUF](https://huggingface.co/Aleph-Alpha/Kolibri-1.1-GGUF). Architecture tag `kolibri1`. Sizes on the card: IQ1_M 16.6 GB, IQ2_XXS 18.9 GB, IQ2_XS 21.3 GB, Q3_K_M 36 GB, IQ4_XS 40.2 GB, Q4_0 42.6 GB, Q4_K_M 45.5 GB, Q5_K_M 53.4 GB, Q6_K 61.8 GB, Q8_0 80 GB. Apache-2.0. Downloads last month on that card: 7 (it is hours old).
- Aleph employee Alessio Serra: smallest quant “runs our 75B-A3.4B model on a GPU with just 24 GB of VRAM.” That matches IQ1_M / IQ2, not Q4. VENDOR / team claim, not an iGPU run. — [post](https://x.com/alessio__serra/status/2124901861262065719)
- Quant quality, VENDOR CLAIM, weights dequantized back to BF16 and scored in vLLM, explicitly not a llama.cpp runtime measurement. Deltas vs full Kolibri 1.1 overall 73.2: Q8_0 −0.3, Q6_K +0.3, Q5_K_M +0.1, Q4_K_M −0.7, Q4_0 −0.2, IQ4_XS −0.4, Q3_K_M −1.2, GSQ-RCO 2.25 bpw −2.6, 2.00 bpw −4.6, 1.75 bpw −9.0. Agentic-average delta at Q4_K_M is −1.3. Terminal-Bench 2.1 at Q4_K_M is +0.4. SWE-Bench Verified at Q4_K_M is −2.0. — [Kolibri-1.1-GGUF card](https://huggingface.co/Aleph-Alpha/Kolibri-1.1-GGUF)
- GSQ-RCO file sizes are not in the size list above. Do not treat IQ2_XXS as those rows.
- Qwen3.6-27B GGUF, bartowski, updated 17 Nov 2026, llama.cpp b9222 for the quant, MTP tensors noted as added once b9180 supported them. Q4_K_M 18 GB, Q5_K_M 21 GB, Q6_K 23.7 GB, Q3_K_M 14.8 GB, Q2_K 12.1 GB, plus a separate MTP Q4_0 file of 2.01 GB. Original: Qwen/Qwen3.6-27B. — [bartowski card](https://huggingface.co/bartowski/Qwen_Qwen3.6-27B-GGUF)
- GLM-5.3-Flash GGUFs exist (unsloth updated 28 Oct 2026; also AtomicChat, aj9o9). Smallest unsloth file is 93.1 GB. aj9o9 AJ-IQ2_XXS is 87.35 GB. All fail 64 GB. — [unsloth GGUF](https://huggingface.co/unsloth/GLM-5.3-Flash-GGUF); [aj9o9 README](https://huggingface.co/aj9o9/GLM-5.3-Flash-GGUF/blob/main/README.md)
- Hy4-flash GGUF is reported at AngelSlim/Hy4-flash-GGUF, 135–168 GB. SECONDARY. — [TheHype](https://thehype.news/hy4-flash-open-weights/); [RouterPlus](https://routerplus.com/news/hy4-flash-open-weights-tencent-hy-license)
- Edge0 ships its own Q3_K and NVFP4 folders, not a llama.cpp quant zoo: Edge0-145B-q3k 40.81 GiB, Edge0-145B-NVFP4 47.79 GiB, Edge0-120B-q3k 27.98 GiB, Edge0-120B-NVFP4 32.96 GiB. HF org repo example: [Edge0/Edge0-145B-q3k](https://huggingface.co/Edge0/Edge0-145B-q3k). License tag on that repo: `edge0-community-model-1.0`.
- Nemotron 3.5 Lightning community GGUF (Myric APEX): mini 13.66 GiB at 3.56 bpw, compact 16.91 GiB, i-quality 21.53 GiB. Not an NVIDIA official GGUF. Wiktext PPL vs a BF16 reference is on that card (mini +11.7%, i-quality +0.46%). That is perplexity, not agent quality. — [Myric card](https://huggingface.co/Myric/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-APEX-GGUF)
- unsloth, bartowski, and city96 were not found as publishers of Kolibri 1.1 GGUF on 23 Nov. Kolibri 1 (October) has third-party GGUFs such as Hob-forge; those are the 78B model, not 1.1. — [Hob-forge/Kolibri-1-GGUF](https://huggingface.co/Hob-forge/Kolibri-1-GGUF)

### Inferences
- For a 64 GB laptop and a long context, start at Kolibri Q4_K_M (45.5 GB) or IQ4_XS (40.2 GB). A Mac footprint of 41.2–41.4 GB through 64k context (below) is evidence that sparse KV does not explode, but that run did not name its quant.
- For ~28 GB usable, Kolibri only fits if the IQ1/IQ2 files leave several GB for KV. A 32k–262k context on top of a 21 GB file will not. Q3_K_M will not.
- Edge0-120B Q3_K at 27.98 GiB is the only Edge0 file that is even plausible on 32 GB, and only with almost no KV and no OS slack. It still needs their CUDA engine.

### Gaps
- Context-length KV sizes for Kolibri on llama.cpp (32k vs 262k vs 1M) were not measured and are not on the GGUF card. The Mac 64k footprint is one data point, Apple, quant unnamed.
- No bartowski/unsloth/mradermacher file listing was confirmed for Edge0, Hy4 flash, or ERNIE 5.5.
- GSQ-RCO 2.00 bpw is the vendor row that would still sit near Qwen3.6 on their overall score (−4.6 from 73.2 = 68.6 vs Qwen3.6’s 67.3), but its file size was not published in the table that was fetched.

## llama.cpp support: merged, open PR, or unsupported

### Takeaway
Kolibri 1 has been in master since 17 Oct 2026 (PR #30673, release b11709). Kolibri 1.1 does not load on current master. The official GGUF card says to build [ggml-org/llama.cpp#32891](https://github.com/ggml-org/llama.cpp/pull/32891) until it merges. Hy4 flash and SenseNova Loop are open PRs, not merged. ERNIE 5.5 was still a draft on 12 Nov. Kimi-K3.1-Pro, Ripple, and DeepSeek V4.1 Flash are in master and do not fit this machine.

### Cited Findings
- llama.cpp b11709 (17 Oct 2026): “model : add Kolibri-1 (Aleph-Alpha) support (#30673)”. Notes match the 78B / 3.46B model: 50 layers, 384 routed + 1 shared, 4:1 sliding vs full attention. That is Kolibri 1, not 1.1’s sparse attention. — [b11709](https://github.com/ggml-org/llama.cpp/releases/tag/b11709)
- Kolibri 1.1 GGUF card, official command and the blocker: `llama-server --temp 1.0 --top-p 0.99 --top-k 128 -hf Aleph-Alpha/Kolibri-1.1-GGUF:Q4_K_M`. “llama.cpp can't load Kolibri 1.1 until ggml-org/llama.cpp#32891 merges; until then, build llama.cpp from that PR.” The card does not document `--mtp` or `--jinja`. vLLM tool parsing is separate: `--reasoning-parser kolibri1 --tool-call-parser kolibri1 --enable-auto-tool-choice`. — [GGUF card](https://huggingface.co/Aleph-Alpha/Kolibri-1.1-GGUF); [model card](https://huggingface.co/Aleph-Alpha/Kolibri-1.1)
- PRIMARY MEASUREMENT, not an iGPU: Pratik Gandhi, 23 Nov 2026, 64 GB M5 Pro Mac mini, llama.cpp built from Aleph Alpha’s PR. Thinking off. Decode 76.5 tok/s at 512 tokens, 64.0 tok/s at 32k, 57.1 tok/s at 64k. Prefill up to 1,382 tok/s. Memory 41.2–41.4 GB through 64k. Quant file not named. NOT transferable speed. — [post](https://x.com/pratikg/status/2124912717886898377)
- v0.8.0 (28 Oct 2026) release notes list architectures added in that release: LFM3 family, d1-2B, DeepSeek V4.1 Flash (llama/31086), SenseNova U1 (llama/28919), Beam (llama/30670), Kolibri-1 (llama/30673), Flint, Muse Spark, Granite Switch Decision. — [release notes retrieved from the v0.8.0 section of the releases listing](https://github.com/ggml-org/llama.cpp/releases/tag/v0.8.0)
- v1.0.0 (13 Nov 2026) release notes: adds text architectures Kimi-K3.1-Pro, Ripple, and xing4_0; loads external PLE shards; host-memory MoE expert cache; OCP FP8 KV cache; NextN/speculative API promoted into `llama.h`. Blog: https://huggingface.co/blog/ggml-org/llama-cpp-v1. — [v1.0.0 notes via releases/latest](https://github.com/ggml-org/llama.cpp/releases/latest)
- Kimi-K3.1-Pro text PR is #31779. The v1.0.0 notes say the architecture shipped, so it was merged by 13 Nov. The model does not fit a laptop. — [PR #31779](https://github.com/ggml-org/llama.cpp/pull/31779)
- Open, not merged, as of search results dated 23 Nov 2026: Hy4 flash support PR #32517 (opened 18 Nov, updated 23 Nov); SenseNova Loop support PR #32588 (opened 19 Nov, updated 23 Nov). — [llama.cpp PR search](https://github.com/ggml-org/llama.cpp/pulls?q=is%3Apr+moe+cache+OR+expert+cache+sort%3Aupdated-desc)
- ERNIE 5.5 PR #31925 was an unmerged draft on 12 Nov 2026, and master then only had ERNIE 4.5. Status on 23 Nov was not re-checked. — [ModelFit](https://modelfit.io/blog/ernie-5-5-flash-preview-api-only-weights-soon)
- GLM-5.3-Flash: Unsloth says to use their llama.cpp PR, not stock master, as of the doc fetched. PR number was not on the pages retrieved. A 6 Nov H100 write-up used a source build at commit 4b77dee. NOT transferable (4× H100, UD-Q4_K_XL, 73 tok/s single request claimed in the headline, body also says 181 tok/s aggregate at 8 requests). — [Unsloth GLM-5.3-Flash docs](https://unsloth.ai/docs/models/glm-5.3-flash); [Paralon 4× H100 write-up](https://paraloncloud.com/resources/glm-5-3-flash-4x-h100-llama-cpp-benchmark)
- Edge0 is unsupported in llama.cpp. The project documents `edge0-infer` only. — [Edge0 GitHub doc](https://github.com/Edge0-AI/Edge0/blob/main/docs/models/edge0-145b.md)
- Qwen3.6 MTP: Bartowski states MTP layers were added to the 27B GGUF because llama.cpp b9180 gained support. The exact CLI flag (`--mtp` vs speculative/NextN flags) was not confirmed. v1.0.0 promoted the NextN API, which is the plausible mechanism, not a verified flag for this model. — [bartowski card](https://huggingface.co/bartowski/Qwen_Qwen3.6-27B-GGUF); [v1.0.0 notes](https://github.com/ggml-org/llama.cpp/releases/latest)

### Inferences
- Building #32891 is a hard requirement for Kolibri 1.1. Kolibri 1 support in master will not load 1.1.
- Vulkan vs ROCm for that PR was not stated. The GGUF card says CPU, CUDA, and Metal. AMD iGPU Vulkan is untested in every source found. Metal working does not imply the Vulkan backend has the sparse-attention kernels.
- Hy4 flash and SenseNova Loop are not runnable on stock llama.cpp today.

### Gaps
- #32891 was not opened, so merge status after the GGUF card was written, Vulkan kernel coverage, and whether `--jinja` is required are unknown. The card’s own server line omits `--jinja`.
- Whether #31925 merged between 12 Nov and 23 Nov was not re-checked.
- llama.cpp tool-call template for Kolibri 1.1 (Hermes-style vs a named parser) is documented for vLLM only.

## Measured tok/s on 780M, 860M, or 890M-class iGPUs

### Takeaway
No public iGPU measurement was found for Kolibri 1.1, Edge0, Hy4 flash, Nemotron 3.5 Lightning, GLM-5.3-Flash, ERNIE 5.5, or any other new agent model on a 780M, 860M, or 890M. The only in-class numbers in this window are for Qwen (model name incomplete), Inkling 2 Mini, and SenseNova-Loop-9B. There is no 860M number at all. Apple, Strix Halo, and discrete-GPU figures below are labelled so they are not reused as iGPU results.

### Cited Findings
- No 860M / Krackan / Radeon 860 tok/s post turned up in X search from 2026-10-15 to 2026-11-23 for GGUF or llama.cpp.
- PRIMARY MEASUREMENT, same iGPU class, higher bandwidth than ~90 GB/s: @Ubunta, 21 Nov 2026. Minisforum, Ryzen AI 9 HX 370, Radeon 890M, 89 GB RAM, Linux. Both models at ~4-bit, ~17 GB. Ollama could not run the new model on PC. Unsloth llama.cpp fork on ROCm, and mainline llama.cpp plus unmerged PR #32704 on Vulkan. Generation: Qwen 8–14 tok/s, Inkling 9–10.5 tok/s. Author states a ~120 GB/s bus and says ~10 tok/s is the ceiling once the looped layers are counted; Macs and Strix Halo at 17–27 tok/s are called out as 2–5× bandwidth. The post does not name which Qwen. — [post](https://x.com/Ubunta/status/2124095720806662324)
- PRIMARY MEASUREMENT, 780M class: @jayleaton, 20 Nov 2026. ROG Ally X, TensorFold and Omarchy, 4-bit SenseNova-Loop-9B, 8–10 tok/s on the built-in Radeon 780M. No llama.cpp build, context length, or command in the text (a screenshot is attached and was not read). llama.cpp support for “SenseNova Loop” is open PR #32588, so this run may not be mainline llama.cpp. — [post](https://x.com/jayleaton/status/2123772219453268431); [PR #32588](https://github.com/ggml-org/llama.cpp/pull/32588)
- SECONDARY / not a personal run: @ShenfuX, 18 Nov 2026, summarizing a colibri README. Claims Qwen3.6-35B at 9.9 tok/s on a 780M and 30 tok/s on an RTX 3070 8 GB, and says the large-model numbers were not personally tested (未亲测). Also claims GLM-5.2 at 0.05–0.1 tok/s from a cold 25 GB laptop via NVMe streaming. That streaming figure is evidence against counting disk-offloaded MoEs as interactive. — [post](https://x.com/ShenfuX/status/2123134390108819777)
- UNVERIFIED which model: @IkBenEchtZoMooi, 21 Nov 2026, “Getting 10 tok/s with Q8 on a 890M iGPU!” No model, quant file, context, or engine. — [post](https://x.com/IkBenEchtZoMooi/status/2124027489294897358)
- Not a measurement: Grok replies on 23 Nov estimating 15–25 tok/s for Inkling LookAtMyQuant builds on a 780M. Ignore as tok/s evidence.
- Inkling baseline only, SECONDARY quoting a vendor table: @nhantrandev96, 23 Nov 2026, says the Strata/HF speed table lists Radeon 780M (integrated) at 11.1 tok/s for the same 10.47 GB Inkling 2 Mini pack, beside RTX 5090 at 250.3. The HF card itself was not opened (Inkling is out of scope). — [post](https://x.com/nhantrandev96/status/2124766780740841592)
- Laptop, GPU not identified: @shoeandhead, 23 Nov 2026, “on my laptop Qwen3.6-35b-A3B numbers (about 11 T/s with ik_llama).” Not usable as an 860M/890M number. — [post](https://x.com/shoeandhead/status/2124905564073349363)
- NOT transferable, Apple: Qwen3.6-35B-A3B on a 64 GB M5 Max Mac Studio, llama.cpp b12110, gen 109 tok/s, prefill 3274, peak 21 GB; b12375 gen 106. Same author, Qwen3.8-27B 25 tok/s, peak 20 GB. — [YH post](https://x.com/YH31377807/status/2124873102098382933)
- NOT transferable, Apple: NukeTorch tensor engine, M5 Max 48 GB, Qwen3.6-35B-A3B 4-bit, 517.5 tok/s vs llama.cpp build 12359 at 107.5 tok/s on the same machine. — [post](https://x.com/NukeTorchAI/status/2124914161784394161)
- NOT transferable, Apple, memory still useful: Kolibri 1.1 on 64 GB M5 Pro, 41.2–41.4 GB at 64k, 57–76 tok/s. See llama.cpp section. — [Pratik](https://x.com/pratikg/status/2124912717886898377)
- NOT transferable, discrete: Edge0’s own agentic decode 98.3 tok/s and 16k prefill 3,165.7 tok/s on one RTX 5090 D 24 GB, NVFP4. — [edge0.ai](https://edge0.ai/models/edge0-145b)
- NOT transferable, discrete: GLM-5.3-Flash UD-Q4_K_XL on 4× H100. — [Paralon](https://paraloncloud.com/resources/glm-5-3-flash-4x-h100-llama-cpp-benchmark)
- Ignore any Strix Halo / 8060S / Ryzen AI Max tok/s. The 890M post above explicitly separates Halo from the 890M.

### Inferences
- On an 890M at ~120 GB/s, a ~3B-active Q4 Qwen is already only 8–14 tok/s in the one primary post. At ~90 GB/s, scale by 90/120: about 6–10 tok/s if that Qwen was the 35B-A3B. That is the right ballpark for “does our current model already sit on the 8 tok/s line,” and it argues Kolibri will not be dramatically faster than Qwen3.6-35B-A3B per token. It can still be faster per task if it really emits 41% fewer tokens (vendor claim).
- SenseNova-Loop-9B at 8–10 tok/s on a 780M shows a 9B 4-bit model is only barely interactive on this bandwidth. A looped 9B spends the bandwidth budget more than once per token. It is not evidence that a 9B dense model is an agent upgrade over 35B-A3B.
- Kolibri Q4 theoretical ~50 tok/s will not show up on this iGPU. Ubunta’s 3B-class result is the empirical correction: overhead, KV, and partial GPU residency cut theory by several times. A realistic hope is “similar to Qwen3.6-35B-A3B, maybe a bit higher,” not “50 tok/s.” UNVERIFIED until someone benches #32891 on Vulkan.

### Gaps
- No public iGPU measurement found for any model released after 15 Oct 2026 on a 860M.
- Ubunta’s “Qwen” is not pinned to Qwen3.6-35B-A3B vs Qwen3.8-27B vs another size. 8–14 tok/s at ~17 GB is more consistent with the MoE than with a dense 27B, but that is an inference.
- SenseNova-Loop-9B parameter count, loop count, license, and benchmark vs Qwen3.6 were not found. The tweet and the open PR are the whole public trail located here.

## Agentic and tool-use quality versus Qwen3.6-35B-A3B

### Takeaway
The one shared table is Aleph Alpha’s, and it is a vendor eval. On that table Kolibri 1.1’s overall score is 73.2 vs Qwen3.6-35B-A3B at 67.3. Agentic results are mixed: τ-bench average 67.1 vs 63.9, SWE-Bench Verified 70.4 vs 70.2, BFCL v4 62.7 vs 67.1 (Qwen wins), Terminal-Bench 2.1 35.6 vs no Qwen score. Nemotron 3.5 Lightning and Gemma 4 26B-A4B lose to Qwen3.6 on the same table. No independent eval reproducing these gaps was found.

### Cited Findings
- VENDOR CLAIM, Aleph Alpha, same prompts and harness, highest reasoning setting, English and German weighted equally. Overall: Kolibri 1.1 73.2, Qwen3.6-35B-A3B 67.3, Kolibri 1.0 66.6, Gemma 4 26B-A4B IT 65.3, GPT-OSS 120B 64.3, Nemotron 3.5 Lightning 62.0, Mistral Small 4 57.5, Qwen3-Coder-Next 80B-A3B 53.2. Larger models they also ran: Qwen3.8 Flash Next 80.1, GLM-5.3-Flash 80.0, Qwen3.8-27B 77.2. Cost is GPU-hours per 1,000 tasks on 8× B200 with vLLM 0.33, not laptop latency: Kolibri 1.1 0.208, Lightning 0.244, Qwen3.6 0.816. — [blog table](https://aleph-alpha.com/en/blog/kolibri-1-1/); [model card](https://huggingface.co/Aleph-Alpha/Kolibri-1.1)
- VENDOR CLAIM, same table, selected agent and code rows (Kolibri 1.1 vs Qwen3.6-35B-A3B): τ-bench average 67.1 vs 63.9; BFCL v4 overall 62.7 vs 67.1; LiveCodeBench v6 93.0 vs 81.6; SWE-bench Verified 70.4 vs 70.2; Terminal-Bench 2.1 35.6 vs “–” (Qwen unscored); LongBench Pro 65.6 vs 68.3; AA-LCR 71.0 vs 72.7; AIME 2026 95.8 vs 89.2; GPQA Diamond 87.1 vs 82.7. Model-card agentic detail for Kolibri 1.1 alone: Tau2 Telecom 93.0, Retail 70.8, Airline 76.0, Tau3 Banking 28.6, BrowseComp 34.8. — [blog](https://aleph-alpha.com/en/blog/kolibri-1-1/); [model card](https://huggingface.co/Aleph-Alpha/Kolibri-1.1)
- VENDOR CLAIM: Kolibri 1.1 uses 41% fewer output tokens per task than Kolibri 1.0 under their weighting (8,678 vs 14,723 average output tokens). Qwen3.6-35B-A3B is listed at 14,966. They note that without context-window-filling calls the reduction vs Kolibri 1.0 is 30%, not 41%, and that 33% of Qwen3.6’s plotted tokens came from calls that ran until the window filled. — [blog](https://aleph-alpha.com/en/blog/kolibri-1-1/)
- VENDOR CLAIM, Q4_K_M still close to the full model on their overall score (−0.7) and on the agentic average (−1.3). If you subtract that from 73.2 you get ~72.5 overall and an agentic average near 59.7, still above Qwen3.6’s overall 67.3 but the agentic average is not how they define “beats Qwen.” This subtraction is an inference across two of their tables. — [GGUF card](https://huggingface.co/Aleph-Alpha/Kolibri-1.1-GGUF)
- Nemotron 3.5 Lightning on that same vendor table does not beat Qwen3.6: overall 62.0 vs 67.3, τ-bench 53.3 vs 63.9, SWE-bench 58.8 vs 70.2, BFCL 66.3 vs 67.1, Terminal-Bench 2.1 25.5. A separate August vendor claim of 86% PinchBench was not checked against a primary NVIDIA table in this pass. — [Aleph blog](https://aleph-alpha.com/en/blog/kolibri-1-1/); [Datanorth, 12 Aug 2026](https://datanorth.ai/news/nvidia-releases-nemotron-3-5-lightning-and-nemo-switchyard)
- Gemma 4 26B-A4B on the same table: overall 65.3, τ-bench 51.3, SWE-bench 58.6, BFCL 67.0 (essentially tied with Qwen’s 67.1). It does not beat Qwen3.6 as an agent model in this eval. Pre-window (2 Apr 2026).
- GPT-OSS 120B on the same table: overall 64.3, below Qwen3.6. Active 5.1B would clear 8 tok/s, but the MXFP4 file is ~63–65 GB and does not leave a long context on 64 GB. Pre-window.
- Qwen3-Coder-Next 80B-A3B (pre-window, Feb 2026): overall 53.2, but SWE-bench 71.2 vs Qwen3.6’s 70.2 and Terminal-Bench 2.1 37.5 vs Kolibri’s 35.6. Not a general upgrade; a coding-specialist baseline.
- ERNIE 5.5 Flash Preview, VENDOR CLAIM via a news write-up of Baidu’s table: Terminal-Bench 4.0 at 46.5, behind Claude Opus 5.5 at 63.6; first on their AutomationBench (61.9) and SpreadsheetBench V2 (36.4). No comparison to Qwen3.6-35B-A3B was in the sources opened. The model also fails the fit and speed screens. — [AICoder, 11 Nov 2026](https://aicoder.com/news/news-20261111-baidu-ernie-5-5-flash-preview-280b-a14b-1m-context-qianfan-api-weights-by-nov-25)
- Edge0 quality vs Qwen3.6 was not found on a shared public table. Vendor speed numbers are discrete-GPU only. License is not Apache: Edge0 Community Model License 1.0 plus Qwen Community License 1.0 because it is derived from Qwen3.8-Flash-Next. Commercial model-serving and selling a coding assistant need a separate Edge0 license, per secondary summaries of the license. — [4Geeks, 18 Nov 2026](https://4geeks.com/en/blog/ai-tools/what-is-edge0-145b); [SingularityByte](https://singularitybyte.com/models/edge0-145b-latent-moe-consumer-gpu.html)
- ERNIE license conflict, do not paper over it: ModelFit says the English Baidu page claims Apache-2.0 for the preview weights. The Hong Kong AI Podcast table says ERNIE-5.5-Flash-Base uses a custom license that forbids use, distribution, or display in the EU, UK, and South Korea. The base is what is actually on HF today. — [ModelFit](https://modelfit.io/blog/ernie-5-5-flash-preview-api-only-weights-soon); [Hong Kong AI Podcast](https://hongkongaipodcast.com/blog/chinese-ai-models-november-2026)
- Hy4 flash license is the Tencent Hy License, not Apache/MIT. Benchmarks cited in launch coverage are Tencent’s internal WorkIndex. No Qwen3.6 comparison was retrieved. — [Pandaily, 16 Nov 2026](https://pandaily.com/tencent-hunyuan-hy4-flash-224b-12b-active-1m-context-workindex); [RouterPlus](https://routerplus.com/news/hy4-flash-open-weights-tencent-hy-license)
- GLM-4.7 (22 Dec 2025, pre-window) and MiniMax M2.1 (23 Dec 2025) remain large API/open MoEs (DataLearner: GLM-4.7 358B / 32B active, M2.1 ~230B / 10B active in one table and “2300 / 100” in another — those two DataLearner figures disagree). They are not laptop models. SWE-bench Verified on that DataLearner table: M2.1 74.8, GLM-4.7 73.8, DeepSeek V3.2 73.1, Qwen3-Coder-Next 70.6. Not a comparison to Qwen3.6-35B-A3B, and not runnable here. — [DataLearner](https://www.datalearner.com/benchmark-compare/qwen3-coder-next/deepseek-v3-2/glm-4-7/minimax-m2-1-preview)

### Inferences
- If the goal is “higher agent quality than Qwen3.6-35B-A3B at a similar active-param budget,” Kolibri 1.1 is the only in-window model with evidence, and the evidence is the vendor’s. BFCL is a real counterexample, not noise: Qwen3.6 wins that row by 4.4 points.
- Q4_K_M does not throw the vendor win away (−0.7 overall). IQ1/IQ2 might. There is no published delta for IQ1_M or IQ2_XXS, which are the only files that fit 32 GB.
- Nemotron 3.5 Lightning is the model that fits 32 GB cleanly and will decode, and it loses the only head-to-head we have. Do not recommend it as a quality upgrade.
- Qwen3.8-27B scores 77.2 on Aleph’s overall, above Kolibri, and is out of scope for a deep dive. It is also dense and fails 8 tok/s. Mention it only so a “Kolibri beats every local model” claim does not get written.

### Gaps
- No independent (non-Aleph) tau-bench, BFCL, SWE-bench, or Terminal-Bench number for Kolibri 1.1 was found. The model is hours old.
- Pratik’s 20/20 math, 10/10 code, 8/8 harder math, and “every hidden fact up to 64k” are a personal test with thinking disabled, not a named public benchmark. PRIMARY MEASUREMENT of his session, not a lab table. — [post](https://x.com/pratikg/status/2124912717886898377)
- No quality table at all was retrieved for Edge0 vs Qwen3.6, DaisyRose-27B, Lion-ER-35B-A3B, Arete-27B, or SenseNova-Loop-9B.
- Ripple-65B “80.5 on Terminal-Bench 2.1” is a Jiufeng headline only. The model card was not opened, and a dense 65B would miss 8 tok/s anyway. — [Jiufeng](https://blog.jiufeng.ai/releases/2026-11)

## What people are actually running locally in the last ~10 days

### Takeaway
On this iGPU class, the models actually being timed are still Qwen3.6-class MoEs and Inkling 2 Mini. Kolibri 1.1 is the new model people started running on 23 Nov, but the published runs are Apple Silicon via an unmerged PR. Edge0 is being downloaded for NVIDIA CUDA boxes. Hy4 flash GGUFs and GLM-5.3-Flash GGUFs are circulating and do not fit 64 GB.

### Cited Findings
- 23 Nov: Kolibri 1.1 weights and official GGUFs went up. Aleph Alpha post, HF card, and at least one llama.cpp Mac run the same day. Master llama.cpp does not run it yet (PR #32891). — [Aleph post](https://x.com/Aleph__Alpha/status/2124882073320071362); [GGUF card](https://huggingface.co/Aleph-Alpha/Kolibri-1.1-GGUF); [Pratik](https://x.com/pratikg/status/2124912717886898377)
- 20–23 Nov: Inkling 2 Mini is the model with both a vendor 780M row (11.1 tok/s, secondary) and a primary 890M Vulkan/ROCm measurement (9–10.5 tok/s). Out of scope beyond that baseline. HF trending on 22 Nov is dominated by Inkling GGUF repos. — [Ubunta](https://x.com/Ubunta/status/2124095720806662324); [HF llama.cpp filter, 22 Nov](https://huggingface.co/models?apps=llama.cpp)
- 20 Nov: SenseNova-Loop-9B 4-bit timed at 8–10 tok/s on a 780M handheld. Support PR still open on 23 Nov. — [jayleaton](https://x.com/jayleaton/status/2123772219453268431)
- 17–18 Nov: Hy4 flash BF16/FP8/base plus a GGUF pack. People can download it; they cannot put it in 64 GB. llama.cpp PR #32517 still open on 23 Nov.
- 11–16 Nov: Edge0-145B Q3_K and NVFP4 repos are public and being discussed as a single-GPU agent model. Runtime is CUDA 13, not llama.cpp Vulkan. A 40.81 GiB file does not fit 32 GB.
- 17 Nov: bartowski re-shipped Qwen3.6-27B GGUF with MTP. That is a quant update of an April model, not a new architecture, and the dense model misses the speed screen.
- 13 Nov: llama.cpp v1.0.0. Relevant to this machine only as infrastructure (FP8 KV, MoE expert cache, NextN API). The new architectures in that release (Kimi-K3.1-Pro, Ripple) are not laptop-sized on the evidence found.
- Qwen3.6-35B-A3B is still what local-benchmark accounts are posting about on 23 Nov (Apple numbers, and one unnamed laptop at ~11 t/s on ik_llama). It was not replaced this month. — [YH](https://x.com/YH31377807/status/2124873102098382933); [shoeandhead](https://x.com/shoeandhead/status/2124905564073349363)

### Inferences
- The practical next experiment on the P14s is Kolibri 1.1 Q4_K_M or IQ4_XS built from PR #32891, Vulkan, against the existing Qwen3.6-35B-A3B setup. Expect a speed similar to that Qwen, not the Mac’s 57–76 tok/s. Judge it on tool-use, not on tok/s.
- Do not spend a download on Hy4 flash, GLM-5.3-Flash, ERNIE 5.5, DeepSeek V4.1, or Kimi K3.1 for this laptop.
- Edge0 is a watch item only if a Vulkan or ROCm path appears. It is not a llama.cpp candidate today.
- A 32 GB machine does not get a quality upgrade over Qwen3.6-35B-A3B from anything released in this window, on the evidence collected. The files that fit are IQ1/IQ2 Kolibri (quality untabulated, likely down) and Nemotron 3.5 Lightning (vendor table says worse).

### Gaps
- Whether anyone has completed a Vulkan load of PR #32891 on AMD was not found. The only named successful llama.cpp run is Metal on an M5 Pro.
- Community “GLM-4.7-Flash-30B-A3B” GGUFs showed up in HF trending (DavidAU, updated ~4 days before 22 Nov) and in an Ollama VRAM cheat sheet as `glm-4.7-flash`. No official Z.ai card for a 30B-A3B flash was opened, so it was not treated as a real new model.
- Granite Switch 4.1 8B and 30B were added to a quant-size site on 23 Nov. llama.cpp v0.8.0 already mentioned “Granite Switch Decision.” Param counts, license, and agent scores were not confirmed. A 30B dense Granite would miss 8 tok/s; an 8B would not beat Qwen3.6 on any evidence gathered here. — [quantized.uk changelog, 23 Nov 2026](https://quantized.uk/changelog/)
