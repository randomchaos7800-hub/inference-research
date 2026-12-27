# GTX 1080 Ti on nvdriver — a $400 used PC, an open-source driver, 2026-12-02 → 12-08

**Question:** can a 2017 GTX 1080 Ti (Pascal, 11 GB) do useful local inference on
[nvdriver](https://github.com/nvdriver/nvdriver), the community open-source Rust kernel driver, and how
close does it get to NVIDIA's own driver on the same card?

**Answer (short):** yes, once the memory clock is raised. At the clocks the card boots with, token
generation is unusable (7B: 5 tok/s). With the GDDR5X memory clock at its full 5508 MHz the same
llama.cpp binary does 51 tok/s on a 7B and 27–30 on a 14B, and a 35B MoE (Qwen4-35B-A3B, part on CPU)
runs at 36–39 tok/s. In the one same-evening comparison we have against NVIDIA's 580.178.04 driver,
nvdriver was 1–7% ahead on generation (2–3.5% on a 12-06 rerun) and 1–2% behind on prefill, while drawing more power. Lifting NVIDIA's memory to its rated clock evened them up but crashed NVIDIA's driver on this card (details below). NVIDIA's
driver is still clearly better at idle power (10 W vs 25 W), and it is the reference everything here
is measured against.

**Update 12-07, a different inference engine:** on the same card, driver and model file,
[Strata](https://github.com/Niko1221/Strata) v0.2.28 instead of llama.cpp decodes at 54–58 tok/s (70–77 with MTP),
prefills 1.7–3.5x faster, and at 128k filled still generates 39–51 tok/s against 20.5. On our real-world
agent replay test it scored the same as llama.cpp (9.72 vs 9.61 out of 11) and finished the work 1.9x faster.
Details: [qwen4/strata-quality-20261207/](qwen4/strata-quality-20261207/).

**Update 12-07/08, two cards:** with a second 1080 Ti (PCIe 3.0 x8/x8), llama.cpp runs Qwen4-35B-A3B at 55-57 tok/s (37 on one card) and Strata with MTP reaches 84, with a 128K-token prompt read in 94 s; a dense Qwen3.8-27B reaches 47-58 tok/s with tensor parallel, MTP and Q4_0. Blind agent quality: two-card Strata 10.06/11 (9.72 on one card); 27B Q4_0 9.00 vs UD-Q4_K_XL 9.06. Details: [twocard-27b-speed-20261207/](twocard-27b-speed-20261207/) and [qwen4/quality-twocard-27b-20261208/](qwen4/quality-twocard-27b-20261208/).

**Update 12-09/10, a third engine and LocalMaxxing Verified runs:** [Chinook](https://github.com/danexpo/chinook) v0.9.1 to v0.9.4 and main ran clean on the two cards (no Xid, no wedge, no HTTP 500), and 36 runs were uploaded to LocalMaxxing with its fixed prompts. Same GGUF, same cards: on Qwen4-35B-A3B UD-IQ4_NL Strata is about 1.8x faster than Chinook (93.6 / 84.4 against 52.7 / 46.7 tok/s; Chinook's MTP sidecar moved it +2% / +6%); on the GSQ-RCO Q2_K_XL file Chinook is 1.4-1.7x faster than llama.cpp at decode (95.8 / 78.4 against 56.5 / 55.8) and llama.cpp prefills faster; on gemma-4-26B-A4B llama.cpp is faster (65.4 against 46.8 / 44.8), and LocalMaxxing's server flagged those two llama.cpp runs as above its decode ceiling for the card. Details, method and every run link: [chinook-localmaxxing-20261210/](chinook-localmaxxing-20261210/).

**Update 12-11, a smaller quant and two-card determinism:** ISTA-DASLab's GSQ-RCO IQ3_XXS of Qwen4-35B-A3B runs on all three engines after we added native kernels to Strata and Chinook; Chinook on two cards reaches 127 / 114 tok/s with it, but its KL divergence from Q8_0 is 2.7-3.5x that of UD-IQ4_NL, so production stays on UD-IQ4_NL. A 20-task practical A/B tied 59/60 each (too easy to separate them). Strata PR #8738 added 25-28% prefill on that file on our cards. Details: [iq3xxs-20261211/](iq3xxs-20261211/). Same night: why our two-card Strata expert-parallel mode gave different answers to the same prompt, and the fix now in Strata PR #9420 (45 of 45 identical, no speed loss); a debug build of ours wedged the GPUs and the bench was rebooted: [strata-ep2-determinism-20261211/](strata-ep2-determinism-20261211/). Unsloth LoRA fine-tuning works on the 1080 Ti with a CUDA 12.6 PyTorch: [unsloth-pascal-20261211/](unsloth-pascal-20261211/).

**Update 12-13 to 12-15, a third-party two-card engine:** Hypo30285's sFNX engines run unmodified on nvdriver, including their BAR1 peer-to-peer transport. Qwen4-35B-A3B (their Uncensored fine-tune) 102-116 tok/s on two cards; Inkling-2-Mini 150 tok/s with their drafter, reproduced token for token on a clean rebuild. Details and caveats: [sfnx-20261213/](sfnx-20261213/).

**Update 12-14/15, DeepSeek V4.1 Flash (476B) on two 1080 Tis:** ISTA-DASLab's expert-pruned 2-bit DeepSeek runs: about 4 tok/s on llama.cpp, 7.3 tok/s warm on Strata's DeepSeek engine at 48 GB of RAM and 7.8-8.3 at 64 GB, after a Pascal fix in the engine (struct-held pointers compile to loads that skip L1 on sm_61; not a driver problem). **Two corrections:** the "DSpark 6.92 > 6.03" we posted compared a warm cache with a colder one (warm vs warm, DSpark is slower here), and the 7.15 tok/s we posted for the 1017 Coder came from a test build we could not reproduce (our rebuilds: 5.4-5.7). Details: [deepseek-v41-flash-20261214/](deepseek-v41-flash-20261214/). The 12-15 queue at 48 GB also ran Qwen3-Coder-Next 80B-A3B at 33.4 tok/s (llama.cpp, `--no-mmap`) and confirmed Chinook's fix for our two-card out-of-memory: [bench-queue-20261215/](bench-queue-20261215/).

**Update 12-15, 64 GB of RAM:** a used RAM kit took the bench from 48 to 64 GB. At XMP 3200 the mixed sticks corrupted data on the first boot (one journal block on disk; scrub found nothing else); it runs at DDR4-2933 after a 20-minute stress test. Coder-Next lost 4% (33.4 -> 32.1); DeepSeek gained (7.32 -> 7.81/8.27); mmap became usable for the 48.7 GB model. Details: [ram-64gb-20261215/](ram-64gb-20261215/).

**Update 12-16, a smaller DeepSeek drafter:** MicaQuant's DSpark-MRE (IQ2_XXS, 4.1 GB, half the official drafter's size) loads and runs in Strata's DeepSeek engine, but on our cards no drafter is still fastest: medians of three interleaved warm runs, no drafter 9.34 tok/s, official DSpark 7.00, MRE 7.46 (64% of drafts accepted vs 68%). Engine defaults, not MicaQuant's tuned settings. Details: [dspark-mre-20261216/](dspark-mre-20261216/).

**Update 12-16, Basalt's STQ-Trellis experts: no-go here.** Basalt's per-expert trellis format (1.50-4.00 bpw) would cut DeepSeek's expert bytes, but on this box the CPU computes about 108 experts a token and is already the bottleneck. Basalt's own AVX2 kernel needs 1.04 ms an expert on the i7-9700K, against 0.50-0.60 ms for the pack's i-quants, and our sm_61 GPU kernel 183 µs against 37 µs. Projected 6.9-7.9 tok/s against 9.34 today, so no STQ pack was built. Microbenchmarks, attribution (Basalt, Sushi, ExLlamaV3; all MIT) and the projection: [stq-trellis-pascal-20261216/](stq-trellis-pascal-20261216/).

**Update 12-16, outside PRs on our `gp102-on-332` fork, tested on both cards.** #9 (forkymcforkface, Tesla P4 cold POST in the signed gate) is clean on GP102 and changes only the P4. #6 (her2604d, SEC2 reset) fails bring-up 3 of 3 on both 1080 Tis in two versions, and the rework left SEC2 reset blocked (`+0x3c4` 0x77 -> 0x67) until a reboot. Host gates, cycle tables, diagnostics and our own mistakes: [fork-pr-tests-20261216/](fork-pr-tests-20261216/).

**Update 12-17.** #6's next rework (`1681a46c`) passes 3 of 3 cycles on both cards, and the #6 + #7 + #5 stack 2 of 2, with no reboot. Our 12-16 explanation was wrong: `+0x3c4` reads 0x67 after every nvidia_rs unload, healthy or not. Details in the same folder.

**Update 12-17, nvdriver #1820 (GP102 memory clock readback):** her2604d's PR makes upstream master read the 1080 Ti's live memory clock from the PLL registers. At idle both cards now report 405 MHz instead of the 1251 MHz placeholder, in hwmon and nvidia-smi, matching the PLL words read with no driver bound. P0 is untested because master can't run CUDA on these cards. Separately, every master unload quarantined both cards (on the base too), and our production driver then needed a reboot to come back: [pr1820-gp102-mclk-20261217/](pr1820-gp102-mclk-20261217/).

**Update 12-18, daily Qwen4 speed receipt:** production Qwen4-35B-A3B in Strata (128K, int8 KV, MTP) measured against the live service with 14 mixed requests (short chat, 400-token story, coding, 3,967-token prompt): **median 61.95 tok/s decode (min 57.9, max 65.0)**, 878.8 tok/s prefill on the 4K prompt, server's own timings, exact config and binary sha256 recorded. The 12-17 quick check's 68-69.7 tok/s on a single story was not reproduced; see [qwen4-daily-receipt-20261218/](qwen4-daily-receipt-20261218/).

**Update 12-27, Project Maya v1.2.44 on the same two 1080 Tis, now in a Threadripper 1920X.** NemoChonk 95B Maya-S: **63.4 and 59.1 tok/s** on two cards, 46.5 on one. Our old v1.2.33 build gave 45 on the same machine, so the gain is the newer Maya. v1.2.44 needs a one-line fix to compile for Pascal. Receipt: [project-maya-20261227/](project-maya-20261227/).

**Update 12-20, Project Maya v1.2.33 (`dce6cdc8`) on the same two 1080 Tis.** Qwen4 and Mistral 5 Nano engines by Peasant Smith / Project Maya. Qwen4 UD-IQ4_NL decode **56.8 then 57.0 tok/s** with drafting turned off by the engine (it changed a greedy answer), prefill about **100 tok/s** at 2K and 8K, against Strata here at median **61.95** day to day (65–74 in the cascade note, 84 with MTP on 12-07) and about **800–880** prefill. Mistral 5 Nano Maya-S (IQ2_M) used both cards with drafting on: decode **43.9** (40.1–48.1) then **53.6** (50.5–66.4), prefill **152–163**, against our Strata hand port at **41.5** decode / **227** prefill on MXFP4 and official Strata 0.2.35 at **15.2–28.4** on one card. DeepSeek was skipped: Maya-XS needs **121 GB** resident. No Xid. `MAYA_UPDATE_CHECK=0` (the GitHub release check is the only phone-home, and it is off). Qwen4 down **09:45:48–10:15:34** (health back 10:15:52). Receipt: [project-maya-20261220/](project-maya-20261220/).

**Update 12-19, the official Strata 0.2.35 NemoChonk release vs our 12-17 hand port:** Niko's (coldniko) Strata 0.2.35 ships the `strata-nemochonk` CUDA 12 engine that officially supports GTX 10 cards, plus Compact (38.15 GB) and Ultra (50.70 GB) packs and an MTP drafter; our port was not merged (PR #10138 is still open), so this is the official code, not ours. It runs on our nvdriver cards (driver 580.178.04, floor 575.51) with right answers, but on **one** card: the planner's two-card start exits 6 on 2x 11 GB. Empty-context decode **15.25 tok/s Compact / 15.20 Ultra** by default (our port 41.50), **28.40 / 26.96** with the engine's `--cpu-experts 7` (the app does not pass it); prefill 68 to 73 tok/s vs 226; a 32K cold fill takes 7 min 55 s vs 2 min 18 s, decode at 32K 28.1 vs 33.05. The MTP drafter is off by default on Pascal and costs 10 to 14% when loaded; greedy output is token-identical with it on or off. Ultra follows llama.cpp closely (43/43 on the DSA needle), Compact diverges within a few tokens; every answer and the 32K needle are correct. Qwen4 down about 91 min in four windows. Receipts: [strata-0235-nemochonk-20261219/](strata-0235-nemochonk-20261219/).

**Update 12-19, Cascade-3 30B-A3B (our Q4_K_M GGUF, llama.cpp) vs Qwen4 on our real tasks:** **keep Qwen4; Cascade-3 is clearly worse and slower.** Offline-agent replay (9 scenarios x 2 seeds, blind Sonnet judges, run twice, native tool calls, Qwen4's yesterday runs re-judged in the same packets): Cascade-3 6.42 /11 vs Qwen4 10.14, a gap 3.5x the seed swing; 5 of its 18 runs ended without an answer (step cap, token cap, one malformed tool call giving HTTP 500). 20-task A/B 17/20 thinking and 15/20 without (Qwen4 20/20 and 19/20); hard 12-task set 10/12 and 6/12 (Qwen4 12/12 and 11/12). Book tasks (105K and 114K tokens): 0/11 twice at the usual 6,000-token cap and again at 16,000 because it is still thinking, 5/11 and 7/11 with thinking off. llama.cpp `79513e8` on two 1080 Tis (`-ncmoe 12 -ts 64/36`, 131,072 context): decode 56.0 / 52.7 / 46.7 tok/s at short / 32K / 100K, prefill 575 and 434 tok/s at 32K and 100K (Qwen4 in Strata: 65-74 decode, 790-800 prefill). Native context is 1,048,576; 262K and 524K load (more experts in RAM), 1M did not. Fairness: plain Q4_K_M vs Unsloth's tuned UD-IQ4_NL, llama.cpp vs Strata, single runs, greedy/0.6 sampling rather than NVIDIA's recommended 1.0. Production Qwen4 was down 3 h 02 min. Receipt: [cascade3-quality-20261218/](cascade3-quality-20261218/).

**Update 12-18, Mistral 5 Nano vs Qwen4 on our real tasks (both in Strata, 128K context):** **no measurable quality gain, at half the decode speed.** Offline-agent replay (9 scenarios x 2 seeds, blind Sonnet judges, run twice): Mistral 9.67 /11 vs Qwen4 9.94 (a tie; Mistral had to use a text tool protocol, and Qwen4 on the same protocol scores 7.97). 20-task A/B and a new hard 12-task set tied (19-20/20 and 11-12/12 for both). Two 106-117K-token book tasks plus a 130,560-token needle (207 tok/s prefill, 30 tok/s decode): Mistral 21/22 and the needle passed, Qwen4 19/22 (it declined to repeat three planted codes on one book). LocalMaxxing: 2 Verified speed runs (34.8 / 35.6 tok/s, Qwen4 73.6 / 68.5 on the same prompts) and 2 quality shards uploaded, GSM8K 97.0% and ARC-Challenge 96.0% (Qwen4 on the same shards 96.0% and 98.0%). A 106K prompt takes 8 min to read vs 2.2 min, and the same 18 agent runs took 76.8 min vs 16.1. Verdict: keep Qwen4 as the default; Mistral is a second-family cross-check. Qwen4 down 4 h 42 min. [mistral5-nano-quality-20261218/](mistral5-nano-quality-20261218/)

**Update 12-17 night, Mistral 5 Nano in Strata (Pascal sm_61 port):** upstream Strata PR #10138 adds a native `strata-nemochonk` engine for sm_75+; we ported it to Pascal sm_61 (FP32-SIMT prefill, checked cuBLAS, Tekken space-before-punct fix, `/completion` + `cache_prompt` support, clean CUDA 12.9 scratch build with 0 warnings and 0 register spills). 21/21 unit tests pass, live `/tokenize` matches llama.cpp 9/9 exact, and 5/5 non-saturated teacher-forced top-10 checks (including DSA sparse attention at 2,502 tokens) match top-1. On Nauta's kit (3 arms x 3 interleaved rounds, 9/9 ok): **41.5 to 41.9 tok/s** decode at empty context (+81% to +83% over llama.cpp's 22.9; 37.0 on the first cold-to-warm sample before LRU warming, 47.0 to 47.2 cached at depth 3000) and 227.3 tok/s prefill (-12% vs 259). On a **32K cold-cache needle fill** (32,256 tokens, zero prior warmup): **pass** (`amber-falcon-1863`), **234.2 tok/s prefill** (+20% over llama.cpp's 194.7) and **33.05 tok/s decode** (+77% over 18.71, 83.0% VRAM hit) because Strata tiles the DSA indexer scratch (`0.24 GiB/GPU`) and keeps 32.8% of every MoE layer in VRAM. Patch, parity receipts, and logs: [mistral5-nano-strata-20261217/](mistral5-nano-strata-20261217/).

**Update 12-17 evening, Mistral 5 Nano context length:** its native limit is 1,048,576 tokens, and **all of it allocates on the two cards** (f16 KV cache, all experts in RAM, `-ub 512`, 19.1 tok/s at empty context). The KV cache is small (10 KiB/token at f16: 8 MQA attention layers, the rest linear attention). The wall is the sparse-attention indexer's compute buffer, which grows with context x micro-batch. Real-text needle fills passed at 8K, 32K, 128K and 256K. 256K took 38 minutes to prefill (113.8 tok/s average) and decoded at 13.3 tok/s after. A 1M fill projects to about 7.3 hours and was not run. Details: [mistral5-nano-context-20261217/](mistral5-nano-context-20261217/).

**Update 12-17, Mistral 5 Nano (NemoChonk Nano 95B-A7B Preview), release day:** runs on the two cards with llama.cpp PR #35028 (ngxson; master has no support yet) and AtomicChat's MXFP4_MOE GGUF (53.4 GB; Mistral's MXFP4 experts kept as-is). Nine of its 28 expert layers fit on the GPUs (`-ncmoe 27 -ts 30,10`); the rest sit in system RAM. **22.9 tok/s decode, 259 tok/s prefill** at 3000 tokens, medians of 3 interleaved rounds with Nauta's kit, spread 1.7% or less, 9/9 loads ok, one OOM probe on the way. That is slower than Coder-Next 80B (28-33) and Qwen4 (55-57 llama.cpp, 84-94 Strata), and faster than DeepSeek V4.1 Flash (9.34). Four sanity prompts were answered correctly, and the coding answer passed 8/8 asserts. That is a smoke test, not a quality score. Strata has no support yet. Details, licence and logs: [mistral5-nano-20261217/](mistral5-nano-20261217/).

**Update 12-16, `-ub` sweep with Nauta's kit:** llama.cpp `-ub` 256/512/1024/2048 with `-ncmoe` on Qwen4-35B-A3B and Qwen3-Coder-Next 80B, 3 interleaved rounds, measured with Nauta's `nauta_kit.py`. Generation does not move (within ±1.5% of `-ub 512`, noise 0.4-3.7%); prefill gains +31% / +43% at 1024 and +57% / +85% at 2048. All 28 loads fit; nothing spilled, so Nauta's spill case is untested here. Details: [ub-sweep-20261216/](ub-sweep-20261216/).

**Driver notes 12-13 to 12-15:** stock-selected GP102 graphics firmware from nvdriver #1475 (no change on the 1080 Ti), a driver candidate that tested equal to production and was not installed, GP102 NVENC on both encoders ([driver-notes-20261213-14/](driver-notes-20261213-14/)); a cold-boot register read for #545 (the cards come up un-POSTed), a PMU DMEM dump for #1186, and the 1080 Ti running with every graphics firmware piece from NVIDIA's own R580 driver instead of linux-firmware ([driver-notes-20261215/](driver-notes-20261215/)). The first two steps toward Pascal support in the Windows driver, nvdriver-windows PRs #88 and #89, including the finding that NVIDIA's Windows 582.78 and Linux 580.178.04 Pascal firmware images are byte-identical: [nvdriver-windows-pascal-20261215/](nvdriver-windows-pascal-20261215/).

nvdriver is a hobbyist project. This directory is a record of one card on one box, not a claim about
the driver in general, and nothing here is a criticism of NVIDIA's driver: Pascal support in it is
mature, and the 580 branch plus its CUDA userspace is what makes any of this run at all (nvdriver
replaces the kernel module only; `libcuda` and the rest are NVIDIA's 580.178.04 userspace).

## Setup

- **Box:** used gaming PC bought 2026-12-02 for $400. EVGA GeForce GTX 1080 Ti (GP102, `10de:1b06`,
  11 GB GDDR5X, VBIOS 86.02.39.00.90), Intel i7-9700K, ASUS Prime Z390-A, 16 GB DDR4-3200 (48 GB from the week of 12-07, 64 GB at DDR4-2933 from 12-15 evening; the folders say which they ran on).
  See [HARDWARE.md](../HARDWARE.md).
- **OS:** openSUSE Tumbleweed, kernel 7.3.6-2-default. GPU is headless.
- **Driver under test:** nvdriver `nvidia_rs.ko`, development branches for GP102 (the module build
  changes from run to run; directory names carry the commit where one was recorded). CUDA programs
  are started through nvdriver's `rmapi_namespace_launcher.py`, which is why every log begins with a
  list of `[planned]` mount steps.
- **Reference:** NVIDIA's `nvidia.ko` 580.178.04 on the same card, same userspace, swapped in by
  unloading one module and loading the other.
- **llama.cpp:** `ghcr.io/ggml-org/llama.cpp:light-cuda`, build `08dc1cea9 (12921)`, CUDA 12.8, for
  the `llama bench` runs (`-p 512 -n 128 -r 3 -ngl 99`). The Qwen4 server runs use a local source
  build with CUDA 12.9.
- **Models:** Qwen2.5-0.5B / 7B / 14B Instruct Q4_K_M; Qwen4-35B-A3B UD-IQ4_NL (unsloth, 21.6 GB).

## 1. The memory clock is the whole story for token generation

`llama bench`, tok/s, mean ± sd of 3 repetitions as printed. All rows: [llama-bench/results.tsv](llama-bench/results.tsv)
(generated by [extract.py](llama-bench/extract.py) from the raw files).

**Qwen2.5-7B Q4_K_M**

| nvdriver state | pp512 | tg128 | raw |
|---|---|---|---|
| boot clocks (core 607 MHz, memory 405 MHz) | 317.8 | 5.11 | [run3/baseline-qwen7b.txt](llama-bench/run3/baseline-qwen7b.txt) |
| core clock raised, memory still 405 MHz | 458.0 | 5.23 | [run3/boosted-qwen7b.txt](llama-bench/run3/boosted-qwen7b.txt) |
| memory clock 5508 MHz, 3 runs | 1029.6–1029.9 | 50.99 / 51.47 / 51.49 | [run11/7b-p0-run1..3.txt](llama-bench/run11/) |

Raising the core clock alone moved prefill +44% and generation +2%. Generation at this size is
bound by memory bandwidth: device-to-device copy went from 30.2 GB/s
([run11/bw-param0.txt](llama-bench/run11/bw-param0.txt)) to 425.0 GB/s
([run11/bw-param3.txt](llama-bench/run11/bw-param3.txt)), and tg128 went up 10x with it. Single runs
on other builds that day landed at 51.68–52.01 (run7, run9-codex, run10-neon, run3/claude-verify-7b).

**Qwen2.5-14B Q4_K_M**

| nvdriver state | pp512 | tg128 | raw |
|---|---|---|---|
| memory 405 MHz | 219.8–230.2 | 2.61–2.69 | [run3/boosted-qwen14b.txt](llama-bench/run3/boosted-qwen14b.txt), [run11/14b-p8-baseline.txt](llama-bench/run11/14b-p8-baseline.txt), run9-codex/B2 |
| memory 5508 MHz, core 1582 MHz, 3 runs (12-03) | 492.9–493.1 | 27.28 / 27.36 / 27.48 | [run11/14b-p0-run1..3.txt](llama-bench/run11/) |
| same, other builds that day (15 more runs) | 490.7–498.6 | 27.34–27.74 | run3, run9-codex, run10-neon, run15 |
| 12-04 build with the higher core-clock mode (1936–1961 MHz in that evening's Qwen4 logs; not sampled in these files), 6 back-to-back runs | 535.6–538.3 | 29.79–29.98 | [gp102-1080ti-4c4688d6/test3-5min-r1..r6-14b.log](llama-bench/gp102-1080ti-4c4688d6/) |
| same, later builds (5 single runs) | 535.4–542.9 | 29.88–30.04 | gp102-1080ti-4c4688d6/test3, test7c; regress/ |

## 2. What failed on the way

- **The 14B hung intermittently at the raised memory clock on 12-03.** Six `llama bench` invocations
  produced no result and were killed by the timeout (`rc=124`/`rc=143`):
  [run3/claude-verify-14b.txt](llama-bench/run3/claude-verify-14b.txt) and five in
  [run9-codex/](llama-bench/run9-codex/) (A2, C, D, E, reload-1). They are listed in results.tsv as
  `no result`. The same day's passing runs are in the table above; the later builds did not hang in
  the runs kept here. `run9-codex/A-14b-p0.txt` passed but the full log is 39 MB of driver trap
  messages, so only its result rows are kept ([excerpt](llama-bench/run9-codex/A-14b-p0.EXCERPT.txt)).
- **`run10-neon/14b-p0-run3.txt` is incomplete**: prefill row only, no tg row.
- **Pushing the memory past the card's own P0 point was not worth it.** [run12/](llama-bench/run12/)
  is a one-variable-at-a-time sweep of memory clock and timing registers, each step with a
  bandwidth test, a 120 s VRAM pattern test and (for the first few) a 7B bench:

  | step | DtoD GB/s (cold) | 120 s VRAM test | 7B tg128 |
  |---|---|---|---|
  | card's own P0, 5508 MHz (files named `stock-*`) | 423.5 | 0 errors | 51.14 / 51.61 / 51.64 |
  | 5616 MHz (+2%) | 433.4 | 0 errors | 51.72 |
  | 5724 MHz (+4%) | 440.1 | 0 errors | 52.18 |
  | 5778 MHz (+5%) | 445.8 | **23 bit errors** | — |
  | 5832 MHz (+6%) | 451.2 | **80,401 bit errors** | — |
  | refresh-interval steps at 5508 MHz | 427.6–431.1 | 0 errors | 52.02–52.46 |
  | 12 other timing steps | 423.5–426.4 | 0 errors | — |

  Best clean result: +2% on generation. The sweep was stopped and nothing from it is in use.
  **In run12, "stock" means nvdriver at the card's unmodified P0 timings, not NVIDIA's driver.**
  One step (`B3c_rdrcd17`) has an empty bandwidth file.
- **Qwen4 fit sweep:** 27 server launches failed to load with `cudaMalloc failed: out of memory`
  and 2 with a rejected flag. They are in [qwen4/summary.tsv](qwen4/summary.tsv) as `no-timing`.
  That is how the minimum CPU share per context size was found (next section).
- **cuDNN fp16 convolution misses the test tolerance** (section 6).

## 3. Qwen4-35B-A3B on 11 GB

The model file is 21.6 GB, so it only runs with part of it on the CPU. Flags: `-ngl 99 -fa on
-ctk q8_0 -ctv q8_0 --n-cpu-moe K` (expert weights of the first K layers stay in system RAM).
Smallest K that loaded with q8 KV in [qwen4/q4logs/](qwen4/q4logs/): 24 at 32k context, 28 at 131k, 33 at 262k.
290 timed requests across the sweep (threads, batch size, mmap/mlock, MTP draft settings) are in
[qwen4/summary.tsv](qwen4/summary.tsv); scripts in [qwen4/scripts/](qwen4/scripts/).

### nvdriver vs NVIDIA 580.178.04, same evening (12-04, 21:05–21:10)

Three configurations, each 3 short requests (11-token prompt) and 3 long (4401-token prompt), same
binary, same flags, back to back. Source: [rs_all.out](qwen4/q4logs/rs_all.out),
[stock_all.out](qwen4/q4logs/stock_all.out), server logs `t_rs_*.log` / `t_stock_*.log`.

| config | driver | gen tok/s, short | gen tok/s, after 4.4k prompt | prefill tok/s @4.4k |
|---|---|---|---|---|
| A: 32k ctx, K=24 | nvdriver | 38.71 / 38.73 / 38.71 | 36.28 / 36.41 / 36.56 | 505–508 |
| | NVIDIA | 36.00 / 36.02 / 36.12 | 34.28 / 34.36 / 34.37 | 516–517 |
| B: 131k ctx, K=28 | nvdriver | 36.41 / 36.46 / 36.27 | 34.79 / 34.19 / 34.90 | 459–460 |
| | NVIDIA | 35.31 / 35.43 / 35.43 | 33.87 / 33.94 / 33.95 | 463 |
| C: 32k ctx, K=30, MTP draft (n-max 2) | nvdriver | 40.33 / 40.29 / 40.32 | 44.03 / 44.27 / 44.41 | 426–427 |
| | NVIDIA | 39.41 / 39.11 / 39.15 | 42.83 / 42.91 / 43.09 | 430–431 |

Why nvdriver is ahead on generation here: it holds the memory at 5508 MHz for the whole run, where
NVIDIA's driver ran this load at about 5050 MHz average (`smi_stock_*.log`, summary lines in `stock_all.out`) and drew less power
doing it (about 145 W average against a 167–188 W median). That is a power-management choice by
NVIDIA's driver, not a defect. This table is "each driver at its defaults for
this card", not a ceiling for either; the 12-06 section below covers lifting NVIDIA's memory clock.

### Rerun, and lifting NVIDIA's memory clamp (12-06 night, 12-07 morning)

Same binary, flags and clients as above, nvdriver at `gp102-1080ti` `c2054d72`. NVIDIA's driver sat at
5005 MHz in P2 for every sample (`smi_stock_*.log`). Source: [memclk-20261206/](qwen4/memclk-20261206/)
(`memclk-1206/run.log`), scripts alongside.

| config | driver | gen tok/s, short | gen tok/s, after 4.4k prompt |
|---|---|---|---|
| A: 32k ctx, K=24 | nvdriver | 36.69 / 38.55 / 38.77 | 35.68 / 36.43 / 36.87 |
| | NVIDIA | 37.24 / 37.38 / 37.42 | 35.56 / 35.73 / 35.75 |
| B: 131k ctx, K=28 | nvdriver | 35.65 / 36.14 / 36.18 | 34.13 / 34.62 / 34.42 |
| | NVIDIA | 35.10 / 35.10 / 35.18 | 33.56 / 33.69 / 33.74 |
| C: 32k ctx, K=30, MTP draft | nvdriver | 39.68 / 39.98 / 40.09 | 43.62 / 43.74 / 44.10 |
| | NVIDIA | 39.35 / 39.19 / 39.04 | 42.83 / 42.81 / 43.10 |

On this night the generation lead was 2 to 3.5%, smaller than on 12-04.

Then we lifted NVIDIA's clamp with an NVML memory clock offset (`nvmlDeviceSetClockOffsets`, P2,
memory; [nvoffset.py](qwen4/memclk-20261206/nvoffset.py)). On this card the effective clock rises by
half the offset: +500 gave 5258 MHz, +750 gave 5386 MHz, +1000 gave 5508 MHz (the rated clock).

- **+500 and +750:** held through a test request, no errors.
- **+1000 (5508 MHz):** one request ran at 37.79 tok/s (config A, short; nvdriver's first-run figure
  above is 36.69 and its steady runs about 38.6), then NVIDIA's driver logged **Xid 62** and the card
  needed a reboot. This happened both times we tried it (12-06 22:00, where the full run continued
  at 10 tok/s after the Xid, and 12-07 04:19, where the script stopped at the first Xid). Logs:
  `memclk-1206/` (lifted_*) and `memclk-1207-step/`.

So at the same memory clock the two drivers look about even, but on this card NVIDIA's driver did not
hold the rated memory clock under CUDA. One card, one VBIOS; other boards may behave differently.

Two longer checks on 12-05 (a later module build), same model at 32k:
- six 2000-token generations per driver: nvdriver 37.38–37.62, NVIDIA 35.65–35.87
  ([fan-vs-stock-20261205/](thermal-power/fan-vs-stock-20261205/) `*-server.log`);
- one 4096-token generation per driver: nvdriver 35.70, NVIDIA 36.09
  ([power-util-20261205/](thermal-power/power-util-20261205/)). One run each; here NVIDIA was ahead.

### Deep context (12-05, nvdriver, 131k config)

Needle-in-a-haystack: three facts planted at 10% / 50% / 90% of a filler document, three questions.
Script and captured output: [qwen4/haystack/](qwen4/haystack/).

| prompt tokens | prefill | generation | answers |
|---|---|---|---|
| 35,195 | 357.7 tok/s (98 s) | 29.0 tok/s | 3/3 |
| 119,405 | 232.0 tok/s (515 s) | 21.0 tok/s | 3/3 |

So: about 36 tok/s with an empty context, 21 with 119k tokens in it, and filling that context takes
8.6 minutes. One run per size. The server log for this session was not kept; the receipt is the
script's stdout as captured in the terminal session.

## 4. Power and temperature against NVIDIA's driver (12-05)

Same llama-server load on both drivers, sampled once a second. Summaries:
[fan-vs-stock REPORT.md](thermal-power/fan-vs-stock-20261205/REPORT.md),
[power-util summary.txt](thermal-power/power-util-20261205/summary.txt); CSVs beside them.

| | nvdriver | NVIDIA 580.178.04 |
|---|---|---|
| idle power (3 min) | 25.0 W, core 607 MHz | 9.75 W median, core 139 MHz |
| load power (3 min mean) | 186 W | 149 W |
| memory clock under load | 5508 MHz | 5005 MHz (median) |
| load temperature (mean / max) | 63.6 / 67 °C | 59.2 / 63 °C |
| fan at 60 °C on the way up | 12% | 18% |

NVIDIA's driver idles 15 W lower, runs the same job cooler, and reports memory utilization, which
nvdriver reported as 0% throughout. Power figures are what each driver reports for the card, not a
wall meter.

## 5. Context start-up time (12-05)

`cuInit` → `cuCtxCreate` → `cuCtxDestroy` in one process, timed around each call
([ctx-create/ctxtime2.c](ctx-create/ctxtime2.c); per-run logs in `stock/`, `ours/`, `fix1/`, `fix2/`).
`cuCtxCreate`, median of the runs kept:

| | n | median ms | min–max |
|---|---|---|---|
| NVIDIA 580.178.04 | 24 | 32.0 | 29.6–40.1 |
| nvdriver before | 20 | 36.8 | 35.3–87.9 |
| nvdriver, first fix | 20 | 28.5 | 27.7–80.7 |
| nvdriver, second fix | 20 | 26.5 | 25.8–34.3 |

## 6. cuDNN (torch 2.6.0+cu126, cuDNN 9.5.1)

[cudnn/cudnn_test.py](cudnn/cudnn_test.py) compares GPU results against CPU. On the 12-04 build
([test3-cudnn.log](cudnn/test3-cudnn.log)): conv fp32, conv with algorithm search,
transpose/depthwise/batchnorm/pool and LSTM all pass; a small CNN trains at 514 img/s.
**One failure: conv2d forward+backward in fp16, relative error 4.42e-02 against a 2e-02 tolerance.**
[test3-fp16-detail.log](cudnn/test3-fp16-detail.log) puts the forward pass at 2.98e-04 and the error
in the input gradient (1.43e-02). The same test has not yet been run on NVIDIA's driver, so we do
not know whether this is the driver or simply fp16 precision against a tight tolerance. It stays
listed as a failure until that run exists. An earlier build with the memory at 405 MHz gave the same
pass/fail pattern at 52 img/s ([gp102-on-332-400ea577-cudnn.log](cudnn/gp102-on-332-400ea577-cudnn.log)).

## 7. Case airflow (12-06)

Same card moved from the original case to a larger one. 60 s idle, 300 s of 8192² matmul, 120 s
cooldown, sampled every 10 s ([thermal-power/airflow/](thermal-power/airflow/)).

| run | idle °C | load peak °C | GPU fan max | card power (mean) | matmuls in 300 s |
|---|---|---|---|---|---|
| before, old case | 41 | 72 | 36% | 257 W | 2440 |
| after, new case, case fans on BIOS curve | 31 | 72 | 35% | 256 W | 2460 |
| after, new case, case fans at max | 47 (started warm) | 74 | 37% | 259 W | 2440 |

The new case lowered idle by 10 °C and did nothing for the load peak: the card's own fan curve
settles at about 72 °C either way. The fans-at-max run started straight after the previous one
without a cool-down, so its idle figure is not comparable.

## Caveats

- **One card, one board, one kernel.** Other Pascal cards and other 1080 Ti boards may behave
  differently.
- **Most numbers are `-r 3` single invocations or three invocations.** Section 3's comparison is
  3 requests per cell, run once, in one order (nvdriver first, then NVIDIA). That is below this
  repo's own [protocol](../BENCHMARK-PROTOCOL.md) (interleave, ≥5 runs, 12 for anything published);
  treat differences of a few percent as indicative.
- **Driver builds differ between sections.** The module was being changed daily. Compare within a
  table, not across dates.
- **The 14B comparison against NVIDIA's driver is missing.** A figure of about 29.5 tok/s for the
  14B on NVIDIA's driver appears in our working notes, but no raw log of that run was kept, so it is
  not claimed here. The only NVIDIA-driver throughput receipts in this directory are the Qwen4 runs.
- **Not measured:** a wall-power meter, multi-session throughput (run, but output not kept), a
  second card, anything with a display attached.
- **Not here by choice:** the driver-development logs (kernel logs, register traces, patches). This
  repo holds the inference receipts; the driver work lives with the nvdriver project.

## Files

- `llama-bench/` — `llama bench` outputs and per-run clock/temperature samples (`*.hwmon.log`), by
  session directory as they sit on the bench; `results.tsv` + `extract.py`.
- `qwen4/` — `q4logs/` (86 llama-server logs, console summaries `rs_all.out` / `stock_all.out`,
  `smi_stock_*.log`), `scripts/`, `summary.tsv` + `summarize.py`, `haystack/`.
- `thermal-power/` — `fan-vs-stock-20261205/`, `power-util-20261205/`, `airflow/`.
- `ctx-create/` — timing source and 84 per-run logs.
- `twocard-27b-speed-20261207/` — two-card Qwen4 and Qwen3.8-27B speed results.
- `chinook-localmaxxing-20261210/` — Chinook v0.9.1 to main reports, LocalMaxxing Verified runs (36 uploads, posted bodies, links), method, per-run summaries.
- `cudnn/` — test scripts and three logs.
- `iq3xxs-20261211/` — Qwen4 GSQ-RCO IQ3_XXS: speed on three engines, KL divergence, 20-task A/B, Strata PR #8738 test, our native-kernel patches.
- `strata-ep2-determinism-20261211/` — Strata two-card expert-parallel determinism and prefill (overnight report, harnesses, queue logs).
- `unsloth-pascal-20261211/` — Unsloth LoRA on the 1080 Ti (report).
- `sfnx-20261213/` — Hypo30285's sFNX engines (Qwen4 and Inkling-2-Mini) on two cards.
- `deepseek-v41-flash-20261214/` — DeepSeek V4.1 Flash 1017 Coder and 1214 pruned: llama.cpp and Strata runs, the Pascal cached-load diagnosis, the engine patch, the DSpark and 7.15 corrections.
- `bench-queue-20261215/` — 48 GB queue: Qwen3-Coder-Next 80B on llama.cpp, Chinook #48.
- `ram-64gb-20261215/` — the 48 -> 64 GB upgrade: the bad XMP boot, stress test, Coder-Next before/after.
- `driver-notes-20261213-14/`, `driver-notes-20261215/` — #1475 firmware test, candidate A/B, NVENC, cold-boot read, PMU DMEM dump, R580 graphics firmware.
- `nvdriver-windows-pascal-20261215/` — nvdriver-windows steps 1 and 2 (VFIO A/B, firmware source).
- `ub-sweep-20261216/` — llama.cpp `-ub` sweep with `-ncmoe` (Nauta's kit): result JSONs, every server log, harness.
- `qwen4-daily-receipt-20261218/` — daily Qwen4 speed on Strata: 14 mixed requests against the live service, server timings, exact config, GPU temps, raw JSONL.
- `mistral5-nano-quality-20261218/` — Mistral 5 Nano vs production Qwen4 in Strata at 128K: 20-task A/B, hard 12-task set, 9-scenario offline-agent replay with two blind judge passes, two ~110K-token book tasks, 130K needle, LocalMaxxing speed and eval uploads; raw outputs, transcripts, judge packets, harness.
- `cascade3-quality-20261218/` — Cascade-3 30B-A3B (our Q4_K_M GGUF, llama.cpp CUDA build) vs production Qwen4: 20-task A/B, hard 12-task set, 9-scenario offline-agent replay with two blind judge passes (Qwen4's runs re-judged, not rerun), two ~110K-token book tasks (thinking on/off), speed at short/32K/100K, placement tuning and context-fit probes, demo video; raw outputs, transcripts, judge packets, harness.
- `muse-glimmer15-gguf-20261219/` — Muse-Glimmer-1.5-30B (Meta, Apache-2.0) own BF16 + plain `Q4_K_M` + custom `v2-Q8attn-IQ4NL` GGUFs vs Meta `INT4-Q4_K` and Unsloth `UD-Q4_K_XL` official GGUFs: 40-chunk wikitext-2 test KLD vs BF16 (0.0231 / 0.0304 vs 0.0570 / 0.0571), tensor type maps, sha256s, build/conversion logs.
- `muse-glimmer15-quality-20261219/` — Muse-Glimmer-1.5-30B (`v2-Q8attn-IQ4NL`, llama.cpp `-sm tensor`, 2x GTX 1080 Ti) vs production Qwen4: 9-scenario offline-agent replay with two blind `gpt-5.6-luna` judge passes + independent blind adjudication (9.81 vs 9.94 /11, tie), 20-task A/B (19/20 `xhigh`, 20/20 `low`), hard 12-task set (12/12, 11/12), two ~105K-114K book tasks (21/22), speed sweep (27.4/25.9/24.4 tok/s decode, 421/363/289 prefill), 131K-524K context probes, temps, downtime log; Qwen4 down 2 h 20 min.
- `project-maya-20261227/` — Project Maya v1.2.44 and v1.2.33 on 2x GTX 1080 Ti in the Threadripper: NemoChonk Maya-S, one and two cards, drafting on and off, Pascal build fix, temps.
- `project-maya-20261220/` — Project Maya v1.2.33 (`dce6cdc8`) on 2x GTX 1080 Ti: Qwen4 UD-IQ4_NL 57 tok/s with drafting off and ~100 tok/s prefill, NemoChonk Maya-S 43.9 then 53.6 tok/s with drafting on, DeepSeek skipped (121 GB resident), network audit (`MAYA_UPDATE_CHECK=0`), sha256s, temps, Xid check, production down 09:45:48–10:15:34. Qwen4 and Mistral 5 Nano engines by Peasant Smith / Project Maya.
- `strata-0235-nemochonk-20261219/` — official Strata 0.2.35 NemoChonk-Nano-95B-A7B (Compact/Ultra/MTP drafter packs, CUDA 12 engine) on 1 GTX 1080 Ti vs our 12-17 hand port: decode/prefill/TTFT/32K tables, `--cpu-experts` sweep, drafter on/off, greedy parity, VRAM and temperatures, pack and engine sha256, harness, raw JSON.
- `mistral5-nano-strata-20261217/` — Mistral 5 Nano (NemoChonk Nano 95B-A7B) Pascal sm_61 port on Strata PR #10138: patch diff, unit test and parity receipts vs llama.cpp, 3x3 interleaved 4K Nauta runs, 32K cold-cache needle fill, server logs, downtime log, harness.
- `mistral5-nano-context-20261217/` — Mistral 5 Nano context ladder to 1M (allocation logs), needle fills to 256K (JSONL + server logs), RAM sampler, harness.
- `mistral5-nano-20261217/` — Mistral 5 Nano (NemoChonk Nano 95B-A7B) on llama.cpp PR #35028: fit probes, 3x3 interleaved runs (Nauta's kit), sanity prompts, checksums, every server log, harness.
- `restack-545-20261219/` — 2026-12-19 GP102 PR stack restack (`#545`/`#476`/`#483`/`#530`/`#1655` onto `master` `16895dc2c`, folding in `@hardi-ux` GP107 PMU bootstrap): OLD (`49a62e90`) vs NEW A/B hardware battery on 2x GTX 1080 Ti, thermal curve PNG + CSVs, run logs, pre-existing post-workload `rmmod` wedge logs.
- `pr2049-mmu-fault-20261219/` — 2026-12-19 bare-metal test of [nvdriver#2049](https://github.com/nvdriver/nvdriver/pull/2049) (`e89ecfd46`, `@AILIFE4798`, Pascal MMU fault capture + Xid 31 RC + disabling unserviced replayable-fault channel bits) on `restack2/G` (`af1cdd078`), 2x GTX 1080 Ti: normal CUDA matmul + P2P (`1.54 GB/s` byte-exact) PASS, explicit `0xdead0000` PTX store on card 1 returns `CUDA_ERROR_ILLEGAL_ADDRESS` (`700`) in `0.439 s` with exact `Xid 31` (`ExDetail 0xdead0000`, `notified=8`), multi-GPU isolation holds, mid-flight `SIGKILL` of `managed 192 200` at `180 s` (harness timeout too short for `~277 s` run) captures a second real `Xid 31` (`0x7fd63e000000`), post-fault `Xid 48` + IRQ quarantine persist until reboot (GR reset separate); Qwen4 down 8 min 36 s.

Paths and the hostname (`cha0tikbench`) are left as they were on the box.
