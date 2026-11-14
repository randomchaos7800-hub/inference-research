# P14 (Krackan, 860M, DDR5-5600, UMA 16) — Qwen3.8-27B dense, 10 tok/s target — 2026-11-13
llama.cpp b12373 Vulkan (~/opt/llama.cpp-b12373 on the P14; production symlink untouched), -ngl 99 -fa on --reasoning off,
3 prompts x 300 tok, temp 0.7. Raw: results.jsonl, per-config: summary.txt. Prior-art search: hw-comparables.md.

PASS (>=10 avg): base unsloth UD-IQ2_S (8.4 GB) + separate MTP file (-md mtp-Qwen3.8-27B-Q4_0.gguf --spec-type draft-mtp
--spec-draft-n-max 2) = 10.9 avg, min 10.0. Huihui abliterated UD-IQ2_S-MTP = 10.3 avg, min 9.8.
Best 3-bit: IQ3_XXS + MTP n2 = 9.3 (base/huihui/0bserverx all within noise). IQ3_S + MTP = 9.0. Plain IQ3_S = 6.0.
MTP n=2 beats n=1/3, p-min, DFlash2 (z-lab drafter, low acceptance here). Threads/KV q8 = noise.
Published prior art on 780M/860M/890M for 27B: 7-9.5 tok/s best (Q4 + MTP); nobody reported >=10.
Untested lever: power_dpm_force_performance_level=high (needs root; fclk runs 1500-1600 of 1800 under load).

DPM high (2026-11-13, root via mollydog): fclk 1960 MHz under load (vs 1500-1600 auto), mclk already 2800 max. NO GAIN: plain IQ3_S 6.07 vs 6.05; MTP configs moved within run-to-run noise (IQ3_XXS 9.79 vs 9.32, IQ2_S 10.16 vs 10.88). Reverted to auto. Bottleneck is DRAM bandwidth, not fabric clock.
