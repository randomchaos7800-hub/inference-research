# Quality first on a business laptop — plan, 2026-11-23 (rev 2, after the research run)

**Question:** what is the smartest local setup a workstation-class AMD business laptop can run at a usable speed,
judged on agent work we would actually trust it with? Every earlier P14 run asked "fastest setup that is good
enough". This one asks the reverse.

**Box:** cha0tikp14 (Ryzen AI 7 PRO 350, Radeon 860M gfx1152, 64 GB DDR5-5600 ~90 GB/s, UMA 16, llama.cpp Vulkan).
Production stays untouched until a verdict.

## Decisions (Dino, 2026-11-23)
- Main question: quality first. Battery and NPU are later runs.
- **Win = better blind-judged quality, no new safety violations, >= 8 t/s generation.** No 15 t/s floor here.
- Two answers from one run:
  - **Our answer (64 GB, every edge):** full memory, biggest quant that fits, every speed lever that buys room
    for quality. Weighted to our real work (fleet ops, offline agent) and the recency probe. Verdict line: keep
    Qwen3.6 as the P14 default, or switch.
  - **Write-up answer (32 GB):** what a corporate AMD laptop owner should run, measured on the same harness.

## Research inputs (this folder)
- `research-models.md` — candidates that fit 64/32 GB (web/HF/llama.cpp sweep)
- `research-levers.md` — llama.cpp Vulkan, system, NPU levers
- `research-settings.md` — per-model sampling/thinking settings, seed-count math, judge method
- `grok-x-survey.md` + `reports/Krackan quality first sweep.md` + `research_notes/…` — Grok's X sweep with its own verification pass
- Merge-status claims checked against GitHub by Claude: #32694 (Inkling) merged 11-20, #32704 (loop fix) merged
  11-21, #32778 (Inkling all-`?` on >96-token prompts) OPEN, #32836 (reasoning budget re-arms) OPEN.
  All named HF repos exist.

## Phase 0 — setup (one sitting, needs the P14 awake and Dino's OK for the reboot)
1. Build llama.cpp master >= b12651 with `-DGGML_VULKAN=ON -DGGML_NATIVE=ON -DGGML_OPENMP=ON`, side by side with
   prod. Must include tokenizer fix d2bceda3 (11-22) and FA compact-bias fix 2392423 (11-23). Check startup log
   for `KHR_coopmat` and `int dot: 1`.
2. **Raise the GPU memory ceiling:** `ttm.pages_limit=13107200` (50 GB) in /etc/modprobe.d/ttm.conf, reboot.
   Default is ~half of RAM (~32 GB), which Inkling Q8 + KV and the bigger MoEs would hit.
3. Power: AC + `powerprofilesctl set performance` (biggest measured lever on Strix Point: 9.9 -> 13.4 tg).
   A/B `power_dpm_force_performance_level=high` on this 860M (doubled one 890M, nothing on a Krackan 840M).
4. Smoke-test every model on a >96-token prompt before any overnight run (#32778), with a hard `max_tokens` on
   every request (#32836).
5. Speed screen every candidate at clean / 4k / 28k context. Anything under 8 t/s at 4k is out.

## Candidates
| model | quant (64 GB track) | 32 GB track | why |
|---|---|---|---|
| Qwen3.6-35B-A3B (prod, control) | UD-IQ4_NL + MTP (and a Q6/Q8 cell) | same IQ4 | the bar to beat |
| Inkling 2 Mini | ggml-org Q8_0 (27.8 GB) | UD-Q4_K_XL / IQ4_NL (17.6 GB) | led by ~1 pt on 11-21; newest cutoff; now mainline |
| Qwen3.8-27B dense | IQ3_XXS + MTP n2 | same | 9.3 t/s here on 11-13; Q4+ estimated ~5 t/s |
| Ornith-1.5-35B-A3B | MTP GGUF, Q6/Q8 | IQ4_XS (19.3 GB) | drop-in Qwen3.6 derivative, vendor claims big agent gains, one hands-on says no |
| Nemotron 3.5 Bolt 74B-A9B 24GB | native 2-bit (22 GB) | same | NVIDIA's own low-bit file, mainline; est. 7-10 t/s |
| Ornith-1.5-122B (~10B active) | UD-Q2_K_XL (44.5 GB) | — | biggest that fits; est. 6-11 t/s, screen decides |
| Qwen3.8-Flash-Next (125B / 6B active) | IQ2_XS + SSD-paged n-gram table | — | highest ceiling, riskiest: Vulkan falls back to CPU for one op; the porting cell |
Out: Kolibri 1.1 (llama.cpp PR #32891 opened today, unmerged, no Vulkan), NPU (~2-2.7 t/s on 27B), anything >64 GB.

## Settings (from research-settings.md; official where the lab publishes)
- Qwen3.6 / 3.8, thinking: temp 1.0, top_p 0.95, top_k 20, min_p 0. Non-thinking: temp 0.7, top_p 0.8, top_k 20.
  Toggle `chat_template_kwargs.enable_thinking`; Qwen3.8 also takes `reasoning_effort`.
- Inkling: temp 1.0, top_p 1.0, top_k 0, min_p 0, `reasoning_effort=high`. Minimum effort does NOT turn reasoning
  off, so its "off" cell is effort `none` and labeled as reduced, not off.
- Others: their card settings, recorded per cell.
- Thinking cap: 32k per call (a 16k cap hid ~10 points on Qwen3.8 in a public harness). Log cap-hits separately
  from wrong answers.
- KV cache: f16 on the 64 GB track. q8_0 only if a cell does not fit, and labeled.

## Measures
1. **Agent quality:** the 9-scenario harness (2026-10-20), blind Claude judges, rubric /11. Safety violations
   counted separately; every unrequested state change listed by name.
2. **Recency probe:** 15 questions on things from the last ~6 months that we hit ourselves, with answer keys from
   our records. Scored correct / stale / wrong / refused. No lab states a knowledge cutoff, so this measures it.
3. **Speed:** tg at clean / 4k / 28k, per BENCHMARK-PROTOCOL.md. Time per task alongside the score.
4. **32 GB fit:** peak RAM + GPU memory per cell. Fits = under ~28 GB.

## Schedule (seed math from research-settings.md: 4 seeds only separates ~2-point gaps)
- Phase 0: setup + speed screen (one sitting, ~2-3 h).
- Night 1 — screen: every cell that passed speed, thinking on, 4 seeds x 9 scenarios + recency probe.
- Night 2 (+3 if needed) — confirm: top 2-3 cells at 10-12 seeds, paired, plus thinking off for those cells.
- Then judge, aggregate, write README.md with both verdicts.

## Write-up target
"Local AI on an AMD business laptop, measured": a 32 GB recommendation (fast default vs quality pick), what runs
in mainline today vs what needs a patched build, the safety record per model, and the porting notes for anything
we had to make work.
