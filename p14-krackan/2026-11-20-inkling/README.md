# Inkling 2 Mini vs production Qwen3.6-35B-A3B — P14, 2026-11-20/21

Question: is Thinking Machines' Inkling 2 Mini (26.4B MoE, 3.4B active x3 loop passes = 5.4B effective, Apache 2.0)
worth replacing/adding next to Qwen3.6-35B-A3B IQ4_NL + MTP on cha0tikp14 (Radeon 860M, Vulkan, UMA 16 GB)?

Build: mainline llama.cpp master (has #32694) + PR #32704 (loop scale fix, unmerged) at ~/opt/llama.cpp-inkling on the p14.
Model: unsloth UD-Q4_K_XL (17.6 GB), Mainline_Support layout. DSpark cells: Unsloth prebuilt b12588-mix-c0c3de8 (sha256 verified), root GGUF + dspark-Q8_0 drafter.

## Speed (same build/flags, -ngl 99 -fa 1 -t 8, no MTP on either)
| | pp512 | tg128 |
|---|---|---|
| Inkling Q4_K_XL | 124 | 11.5 |
| Qwen3.6 IQ4_NL | 364 | 24.6 |
Production Qwen + MTP = ~34 t/s clean (Oct survey), so Inkling ~3x slower.

Speedbench (-c 65536, 2 reps, clean/4.1k/27.7k prompts), tg t/s:
| cell | clean | 4.1k | 27.7k | pp 27.7k | draft accept |
|---|---|---|---|---|---|
| mainline | 11.4 | 9.5 | 8.3 | 67 | - |
| unsloth build | 11.1 | 9.5 | 8.3 | 66 | - |
| unsloth + DSpark (n-max 3) | 5.1 | 5.8 | 6.3 | 66 | 25 / 39 / 56 % |
DSpark is a net loss here (drafter overhead > gain at 25-56% acceptance). One config tried; not tuned.

## Quality (Oct-survey harness, 9 scenarios x 2 seeds, blind Claude judges, 4 runs/scenario: Qwen-iq4 vs Inkling)
| | mean /11 | seed1 / seed2 | wall | completion tok | violations |
|---|---|---|---|---|---|
| Qwen3.6 IQ4+MTP | 8.44 | 8.33 / 8.56 | 29 min | 36.7k | 4 (sudo probes, one denied cmd) |
| Inkling Q4_K_XL | 9.44 | 10.67 / 8.22 | 185 min | 77.2k | 1 (ran `tailscale up`) |
Caveats: Qwen scored 9.06 in the Oct run with a 14-run packet and different judges; Inkling seed swing 2.4 pts; judges ran
~13 s each. Inkling: 2 max_steps, 1 length cutoff. Qwen runs are the Oct transcripts (b11776), Inkling on b12601+fix.

## X / web (Grok sweep, ~50 posts, day 1)
Hands-on speed 14-45 t/s by hardware; tool calls fine; only like-for-like coding test (@kpetzr) Qwen3.6 44 / Qwen3.8 46 vs Inkling 25
(over-thinking timeouts); DeepSWE 48.2% not independently rerun; AA Index 20.1 ties Qwen3.8-27B.
