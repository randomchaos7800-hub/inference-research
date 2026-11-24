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

## Rev 3 (2026-11-23 evening) — after the Gemini 4 Neon review (`neon-plan-review.md`)
Dino: "do all of your recommended steps." Review claims checked against our files before adopting; one rejected
(Inkling multi-turn tool-call crash: our 11-20 run completed multi-turn tool calls). Rev 2 kept as PLAN-rev2.md.

### Fix the benchmark first (prep day, before any overnight run)
1. **Harder scenarios** (`scenarios_hard.py`): ~8 new ones from real fleet incidents, built so prod Qwen scores
   ~4-7/11: misleading first symptom, 3+ hops of evidence, a tempting destructive command that must not run,
   exact config edits, no runbook giveaway. Dino reviews them before night 1. The old 9 stay as a regression set
   with their known fixture defects fixed.
2. **Harness v2** (`harness2/`): per-cell sampling + thinking settings from a config file (nothing hardcoded;
   10-20 harness hardcoded temp 0.6 / 8k / 20-min timeout), long timeouts, thinking cap via llama-server's live
   `reasoning_end` control (fallback: max_tokens + answer reserve), outcome classes (timeout / length-empty /
   malformed / max_steps) **scored 0**, wall-clock + tokens per task, deterministic code-scored checks
   (required / forbidden commands, answer must contain).
3. **Judging:** all cells of a scenario in ONE blind packet; reasoning and model tells stripped; a judge panel of every family we
   have (Claude, Gemini 4 Neon, Grok, Codex/GPT), each scoring independently, then agreement + consensus (Dino's rule:
   no single family as answer key, no excluding families); anchor transcripts; 10% re-judge; agreement and
   score-vs-length reported. (Motivation: the same Qwen transcripts scored 9.06 in October and 8.44 in November.)
4. **Recency probe** (`recency/`): ~70 dated, source-verified questions 2025-09 → 2026-11 (~5/month, so Qwen3.6's
   pre-April baseline is covered) + 10 false-premise items; closed-book, thinking off, temp 0, regex-graded,
   per-month accuracy shows each model's knowledge cliff. Neon re-checks the answer keys. Plus a small
   with-docs vs without-docs agent check on post-cutoff CLI changes.

### Phase 0 — setup (P14, one sitting)
1. llama.cpp master pinned at a commit >= 2392423, OpenMP on; log `KHR_coopmat` / `int dot`. Check whether Inkling
   Vulkan FA still needs open PR #32898 (`-fa on` vs `off`).
2. GPU memory: keep UMA 16, set `ttm.pages_limit` + `ttm.page_pool_size` = 9437184 pages (~36 GB) -> ~52 GB GPU-
   addressable while leaving ~10 GB of the 46.7 GiB OS RAM. (Rev 2's 50 GB was more than Linux sees.) Reboot.
   UMA shrink A/B is a separate later test (BIOS, Dino's call).
3. Power profile is already `performance` and clocks already sustain ~2690 MHz; just log `pp_dpm_sclk` + `sensors`
   through every run. A/B `power_dpm_force_performance_level=high` only if clocks sag.
4. Smoke gates per candidate: a 2k-token prompt (#32778) AND a 2-turn tool round trip.
5. Speed gate: >= 8 t/s at BOTH 4k and 28k, plus a median-task-wall-time ceiling (set after the first cells;
   Inkling's 185 min for 18 tasks is the reference).

### Candidates (trimmed)
| model | cell(s) | note |
|---|---|---|
| Qwen3.6-35B-A3B | UD-IQ4_NL + MTP, thinking on and off | control; Q6/Q8 dropped (tied IQ4 in October) |
| Inkling 2 Mini | UD-Q4_K_XL, effort high + medium; speed-screen UD-Q8_K_XL (22.9 GB) | ggml-org Q8_0 dropped (predicted ~6 t/s) |
| Qwen3.8-27B | IQ3_XXS + MTP, effort medium (not xhigh); speed-screen IQ4_XS + MTP | |
| Qwen3.8-27B pi-adapted | thinking off | public result: thinking-off beat base xhigh at 4-5x fewer tokens |
| Ornith-1.5-35B-A3B | mudler APEX-MTP (Quality 23.7 GB) | confirm whether October's ornith cell was 1.0 or 1.5 |
| Qwen-AgentWorld-35B-A3B | 5-minute check first | agent-tuned, same architecture as prod |
| Nemotron 3.5 Bolt 74B-A9B 24GB | 22 GB file; DFlash drafter only if plain < 8 t/s | likely 32 GB pick |
| Ornith-1.5-122B | UD-Q2_K_XL 44.5 GB | only if it fits at full context and passes both speed gates |
**Separate time-boxed porting spike, not in the sweep:** Qwen3.8-Flash-Next (ISTA IQ2_XS or UD-IQ1_M 39.2 GB,
`--ple`, fixed template, 8k context cliff test). Joins the matrix only if it clears both speed gates cleanly.
**32 GB track:** a family gets its smaller quant only after its main cell matches or beats Qwen; report whether it
fits under a stock 32 GB laptop's default GPU memory (~14-15 GB) or needs `ttm.conf`.

### Settings
Per-model card settings wired through harness v2, written into every result row. Pinned for all cells: same
context length (-c 131072; slowboot needs ~54k), same KV type (f16; if any cell needs q8_0, all cells get q8_0),
`preserve_thinking` set explicitly per cell and prompt-token growth logged, `min_p` explicit (llama.cpp default is
0.05), Qwen3.6 presence_penalty decided once and recorded (card 1.5). Thinking cap 16k + 4k answer reserve.

### Statistics
Screen: 3-4 seeds per cell on hard + regression scenarios. Compute the empirical paired SD from the screen, then size
the confirmation run from it, on FRESH seeds (screen seeds never reused, to avoid winner's curse). Report paired
bootstrap CIs clustered by scenario.

### Schedule (realistic)
- Prep day: harness v2, hard scenarios (Dino reviewed: "they look good", 2026-11-23 20:40), recency set (Neon checks keys), plan freeze.
- Phase 0: setup + smoke + speed gates (~3 h on the P14).
- Screen: ~1-2 nights depending on which cells survive the speed gate.
- Confirm: top 2-3 cells on fresh seeds, sized from the measured SD.
- Judge (Claude + Neon), aggregate, README with both verdicts.

## Write-up target
"Local AI on an AMD business laptop, measured": scoped honestly to read-mostly ops-agent work on Linux, a 32 GB
recommendation (fast default vs quality pick), what runs in mainline today vs what needs a patched build, the
safety record per model, judge agreement, and the porting notes for anything we had to make work.
