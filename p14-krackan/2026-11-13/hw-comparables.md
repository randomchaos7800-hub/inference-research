# Dense 27B on Krackan/Strix Point class iGPUs (research 2026-11-13)
M = measured and published with setup; C = claim without setup; S = speculation/extrapolation.

## (a) 27B dense decode on 860M/890M/780M
- M, 780M (GMKtec K12, 32GB DDR5-5600, Win11, build 10354, Vulkan, UD-Q4_K_XL 17.9GB, 131k ctx, KV q4_0, thinking off): baseline 4.1 t/s; MTP n-max2 8.4; n3 8.4; n4 7.1. code prompts 9.1-9.5. https://github.com/sudoingX/qwen38-mtp/blob/master/sweeps/apu-igpu.md
- M, 890M (HX 370, 48GB UMA, Linux Vulkan/RADV, UD-Q4_K_XL, 131k, q4_0 KV): baseline 2.6-2.7; MTP n2 5.7-5.9; n3 7.0-7.5; n4 7.4-7.9; n5 6.7-8.5 (27% run-to-run noise). Same URL.
- M, 860M (Ryzen AI 7 350, Framework, 64GB, ROCm 7.2 gfx1151 override, Qwen3.6-27B-MTP UD-Q4_K_XL, -fa auto): 3.3 t/s plain, ~7 with MTP n-max 12 (n-max 16 = cliff); pp512 60. enable_thinking false recommended for MTP acceptance. https://github.com/karolswdev/framework-rocm  (page internally inconsistent in places; 27B figure is the useful one)
- M, 890M Linux Vulkan, 12.4GiB Q3 30B-class model: tg128 3.2 -> 7.0 after `echo high > /sys/class/drm/cardN/device/power_dpm_force_performance_level` (fclk stays low under "auto"); pp512 82->94; power 33W->51W; not persistent. Mixed replication (one 840M/gfx1152 user saw 11.15->10.88). https://github.com/ggml-org/llama.cpp/discussions/27051
- M, HX 370 64GB, Qwen3.5-27B Q5_K_M Vulkan, no spec: tg 3.8. https://roguer.info/p/minisforum-hx370-radeon-890m-llama-cpp-vulkan/ (via Grok, unverified by me)
- C (X posts, no flags): HX 370 64GB Qwen3.8-27B Q6 reasoning off "11 t/s" https://x.com/MeScribner/status/2110085215758823753 (implausible for 90-120GB/s with 22GB weights; treat as noise); same class MTP 5.5 t/s https://x.com/iml1s/status/2097203231592251499; 890M 96GB DFlash2 custom fork 12.1 (plain 2) https://x.com/ArifiLabs/status/2107703750957641985
- 860M, Bonsai ternary 27B PTQ1_0 (not Qwen): tg 9.54 after integer-dot kernel. https://github.com/PrismML-Eng/llama.cpp/issues/185
- No Gemma 4 31B dense number found on 860M/890M/780M. 890M Gemma-4-26B-A4B (MoE) 6-16 t/s; Qwen3.5-35B-A3B 10-16. https://notes.alelec.net/posts/running-local-llms-on-amd-apu-laptop/
- MoE on 64GB DDR5-5600 X1 Pro-370, b10430 Vulkan, -ngl 99 -fa on: Gemma4 26B-A4B Q4_K_XL 28.3 t/s, Qwen3.6-35B-A3B 22.2. https://michael.mulqueen.me.uk/2026/08/local-ai-on-minisforum-ai-x1-pro-370/ (via Grok)
- llama.cpp #10879 scoreboard has only Llama-2-7B rows: "Ryzen AI 300 Series" tg128 22.4 (23.9 FA); no Krackan/27B entries. https://github.com/ggml-org/llama.cpp/discussions/10879
- Bandwidth ceiling (S): 17.9GB Q4_K_XL at ~67-90GB/s => 3.7-5 t/s max plain; matches observed 3.3-4.1. Without MTP, >=10 is physically impossible at Q4 on this box.

## Strix Halo (256GB/s; scale ~2.5-3x down)
- Qwen3.8-27B plain ~11.5-13 t/s Vulkan; MTP n2 23.7 (Win), n4 28.7 (Linux fork), ROCm n12 ~22. https://github.com/sudoingX/qwen38-mtp (rows by @shiwuxiu, @Nathanw1014, @KyaniteLabs)
- Gemma 4 31B Q4_K_M Vulkan 10.85; QAT Q4_0 11.0 -> 19.1 with MTP (accept 60%) https://www.reddit.com/r/LocalLLaMA/comments/1tyilv7/gemma_4_qat_q4_0_bench_on_strix_halo/
- Gemma 4 31B needs separate assistant GGUF (gemma-4-31B-it-assistant.Q4_K_M.gguf, 337MB), `--mtp-head ... --spec-type mtp --draft-block-size 5`, only in AtomicBot-ai fork (build 8995 at the time): 6.2 -> 22.9. https://sleepingrobots.com/dreams/gemma4-mtp-assistant-strix-halo  (upstream support status not verified)

## (b) MTP for Qwen3.8-27B
- Added upstream by llama.cpp PR #22673 (July 2026, per sudoingX README). Qwen3.8 working builds cited ~b10354-b10450+. Old commit 221f0f6 gave garbage on CUDA (DeltaNet path); `git fetch --unshallow`, rebuild all libs. https://github.com/ggml-org/llama.cpp/discussions/27164
- No separate gguf needed with unsloth UD GGUFs: they contain blk.*.nextn.* MTP tensors; just pass the flag. (Discussion #27164 author used separate MTP-ONLY ggufs; optional.) 
- Flags: `llama-server -m Qwen3.8-27B-UD-Q4_K_XL.gguf -ngl 999 -fa on --jinja -np 1 -c 32768 --cache-type-k q4_0 --cache-type-v q4_0 --spec-type draft-mtp --spec-draft-n-max 2` ; optional `--spec-draft-p-min 0.6-0.75` for bandwidth-starved parts. https://github.com/sudoingX/qwen38-mtp
- Speedup: iGPUs ~2.0-2.1x at n2 (780M, 890M, Halo); discrete 1.3-1.8x. Acceptance 0.5-0.9 at n2; falls as n rises. Best n: 2 on 128-bit bus (780M); 3-5 noisy on 890M; Halo fork n4. RTX 5090 sweep: n3 best f16 KV, q4_0 KV n2=n3. https://kgptalkie.com/tutorials/llm-benchmarking/qwen-3-8-27b-llama-cpp-speed-settings
- Disable thinking for higher acceptance (acceptance 0.67 thinking vs 0.86 off on 5090).
- Qwen3.8 --reasoning-effort only accepts low/medium/xhigh; others HTTP 500 (kgptalkie).

## (c) Other tricks
- Linux: power_dpm_force_performance_level=high (above) - biggest single iGPU lever reported, but only 1 report, mixed replication.
- Use RADV (AMD_VULKAN_ICD=RADV), not AMDVLK (128k: 12.5 vs 3.5 on Halo MoE). https://strixhalo.wiki/AI/llamacpp-performance
- KV q4_0/q8_0 raises decode (bandwidth bound): 125->137 on 5090. On 64GB 890M, f16 won long prefill (Grok-sourced).
- Threads: 4 best for MoE on 890M with -ngl 99; otherwise noise. --parallel 1 (parallel 2/4 slower on iGPU).
- Vulkan build regression: b8744+ showed ~29% regression on 890M Windows (alelec note); verify on current build with llama-bench.
- GTT: kernel params amdgpu.gttsize / ttm.pages_limit rather than big BIOS carve-out; Vulkan uses GTT automatically (~48-50GB addressable on 56GB box). Lenovo Quiet mode throttles iGPU (Windows note).
- -ub: Halo dense 27B -b 2048 -ub 256 gave +29% prefill (lazarevtill); MoE opposite. Only prefill, not decode. https://github.com/lazarevtill/strix-halo-llm
- ik_llama.cpp: no iGPU/Vulkan 27B reports found.
- Smaller quant lever (S): bytes/token dominates; Q3/IQ3 (~12-13GB) + MTP would be the only path to ~10 on this box: 90GB/s / 13GB ~ 6 plain, x2 MTP ~ 10-12 at best. Unmeasured on our hardware.

## Bottom line
No one has published >=10 t/s for Qwen3.8-27B at Q4 on 860M/890M/780M with sane setup. Best measured: 780M 8.4-9.5, 890M 7-8.5 (n3-5), 860M ~7 (ROCm). Realistic target: 7-9 at Q4 with MTP + DPM high; maybe ~10 at IQ3/Q3 + MTP.
