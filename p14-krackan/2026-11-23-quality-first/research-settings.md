# Settings and methodology research, 2026-11-23

Label key: **[OFF]** = lab/vendor primary source. **[UNS]** = Unsloth docs (vendor of GGUFs, not the model lab). **[3P]** = third party. **[LC]** = llama.cpp GitHub (primary for runtime bugs). Everything below was fetched 2026-11-23 unless marked "from memory".

## 1. Per-model settings table

| | Qwen3.6-35B-A3B | Qwen3.8-27B (dense) | Inkling 2 Mini (26.4B looped MoE, 3.4B active) |
|---|---|---|---|
| Release [OFF] | HF repo created 2026-04-15 ([card](https://huggingface.co/Qwen/Qwen3.6-35B-A3B)) | HF repo created 2026-08-05 ([card](https://huggingface.co/Qwen/Qwen3.8-27B)) | 2026-11-20 ([card](https://huggingface.co/thinkingmachines/Inkling-2-Mini), [news](https://thinkingmachines.ai/news/inkling-2-mini/)) |
| Stated knowledge cutoff | none stated [OFF] | none stated [OFF] | none stated; "limited to info as of its training cutoff" [OFF]; see [training-data doc](https://thinkingmachines.ai/training-data-documentation/) (not read) |
| **Thinking ON** temp / top_p / top_k / min_p | 1.0 / 0.95 / 20 / 0.0 [OFF] (coding-precise variant: temp 0.6) | 1.0 / 0.95 / 20 / 0.0 [OFF] | 1.0 / 1.0 / 0 (off) / 0.0 [UNS], and `generation_config.json` has only temperature 1.0 [OFF]. TML evals at temp 1.0, effort xhigh [UNS] |
| Thinking ON penalties | presence_penalty **1.5** on the HF card; **0.0** on the [Unsloth page](https://unsloth.ai/docs/models/qwen3.6). They disagree. repetition_penalty 1.0 | presence 0.0, repetition 1.0 [OFF] | none recommended [OFF/UNS] |
| **Thinking OFF** sampling | temp 0.7 / top_p 0.80 / top_k 20 / min_p 0.0, presence 1.5, rep 1.0 [OFF] | same: 0.7 / 0.80 / 20 / 0.0, presence 1.5 [OFF] | same single preset (1.0 / 1.0 / 0 / 0.0). No separate non-thinking preset published |
| Max output [OFF] | 32,768 normal; 81,920 for hard math/code. Keep ctx >= 128K "to preserve thinking" | reasoning up to 262,144, final answer up to 131,072 | none given; card says "set limits on output tokens and agent turns" because of reasoning loops |
| Toggle thinking | `chat_template_kwargs {"enable_thinking": false}`. Default on. **No** `/think` `/nothink` | same `enable_thinking:false`; plus `reasoning_effort` xhigh (default) / medium / low | no on/off switch. `reasoning_effort` kwarg: none=0.0, minimal 0.1, low 0.2, medium 0.7, high 0.9 (default), xhigh/max 0.99, or a float 0-0.99. **"none" does not fully disable reasoning** [OFF] |
| llama.cpp toggle form | `--chat-template-kwargs '{"enable_thinking":false}'` [UNS] | `--chat-template-kwargs '{"enable_thinking":false}'` or `'{"reasoning_effort":"medium"}'` [UNS] | `--chat-template-kwargs '{"reasoning_effort":"none"}'` (the template reads the key; Unsloth's Small page shows the same pattern) |
| Preserved thinking | `preserve_thinking:true` kwarg, off by default (Unsloth examples enable it) | on by default; `preserve_thinking:false` to drop old thinking | template re-emits `reasoning_content` on assistant turns |
| Tool-call format | Qwen3-Coder XML: `<tool_call><function=name><parameter=k>v</parameter></function></tool_call>`; vLLM/SGLang parser `qwen3_coder`, reasoning parser `qwen3` [OFF] | same XML format (read in template); parser `qwen3_coder` | JSON: `<\|message_model\|>name<\|content_invoke_tool_json\|>{"name":..,"args":{..}}`; tool results use a `tool` role; no named parser in the card (template-driven) |
| Template / flag notes | Use `--jinja`. [UNS] says GGUF templates were updated: developer role, nested-object tool args, less looping. Pull a recent Unsloth GGUF | same; [UNS] claims better nested-object parsing | Template uses a non-standard `{% generation %}` tag and **raises if tool-call `arguments` is a JSON string** ("must be a parsed object"). Needs `--jinja` and a llama.cpp build that parses args first (verify with a 2-turn tool test) |
| Best-known GGUF | `unsloth/Qwen3.6-35B-A3B-GGUF`; MTP: `--spec-type draft-mtp --spec-draft-n-max 2` [UNS] | Unsloth GGUF (+ MTP) | [`ggml-org/Inkling-2-Mini-GGUF`](https://huggingface.co/ggml-org/Inkling-2-Mini-GGUF) IQ4_NL 17.6 GB, Q8_0 27.8 GB; [`unsloth/Inkling-2-Mini-GGUF`](https://huggingface.co/unsloth/Inkling-2-Mini-GGUF) UD-Q4_K_XL (re-uploaded 2026-11-23 so mainline loads) |

Open decision: for Qwen3.6 thinking, presence_penalty is 1.5 on the lab card and 0.0 on Unsloth. For a clean comparison, run 1.5 (lab card) as primary and note it. Qwen3.8 thinking is 0.0, so presence differs across Qwen models by design.

## 2. Model-by-model details

### Qwen3.6-35B-A3B
- Card: https://huggingface.co/Qwen/Qwen3.6-35B-A3B [OFF]. Says it follows the Feb 2026 Qwen3.5 series. Hybrid thinking, thinking default.
- `generation_config.json`: temp 1.0, top_k 20, top_p 0.95 (no presence penalty, so a plain llama-server run without the flag gets none).
- Terminal-Bench 2.0 numbers on the card were run at temp 1.0, top_p 0.95, top_k 20, max_tokens 80K, 256K ctx, avg of 5 runs. Useful as the lab's own agentic protocol.
- Qwen-Agent usage passes `enable_thinking` and `preserve_thinking` through `generate_cfg`.
- Unsloth page [UNS]: https://unsloth.ai/docs/models/qwen3.6. Warns about CUDA 13.2 gibberish (irrelevant for Vulkan) and says low context length can cause gibberish. Suggests `--cache-type-k bf16 --cache-type-v bf16` if garbled.
- Our prior local finding (from MEMORY): Qwen3.6-35B-A3B IQ4+MTP, ctx 262k.

### Qwen3.8-27B
- Card: https://huggingface.co/Qwen/Qwen3.8-27B [OFF]. 1M context is for the hosted version; open weights are 262,144 native, YaRN to extend.
- Template (read directly) renders `reasoning_effort` only when thinking is enabled; invalid values raise an error. Supported: xhigh, medium, low. So "thinking low" is a third arm you can add cheaply.
- The card notes `presence_penalty` 0-2 can reduce endless repetition but "may cause language mixing and slight performance decrease".
- Other family members on HF (for the "bigger MoE" slot): `Qwen/Qwen3.8-2.4T-A95B` (2026-08-08), far beyond 64 GB. `Qwen/Qwen-AgentWorld-35B-A3B` (2026-06-22) is an agent-tuned 35B-A3B that I did not read. No mid-size Qwen3.8 MoE appeared in the newest-25 list.
- Unsloth page [UNS]: https://unsloth.ai/docs/models/qwen3.8. Internally inconsistent about `--reasoning-effort` vs `--chat-template-kwargs`; use the kwargs form.

### Inkling 2 Mini
- Architecture [OFF]: 24 layers, layers 6-17 run 3x (48 layer visits), 128 experts / 8 active, 26.4B total, 3.4B active, 5.4B effective per token, 1M ctx, text+image in, Apache 2.0. Checkpoint ~20 GB NVFP4+MXFP8. A DSpark drafter ships for speculative decoding.
- Model-card limitations [OFF], all relevant to our harness: gets stuck in long reasoning loops; "less reliable than larger models at following detailed instructions and project conventions"; may take destructive actions without confirmation and misreport outcomes; knowledge/factual recall is its weakest area.
- Lab-reported numbers (self-reported, [OFF]): Terminal Bench v2.1 71.6%, MCP Atlas 82.7%, BrowseComp 79.0%, SWE-bench Verified 79.2%. The HF blog says it ties Qwen3.8-27B on Terminal-Bench 4.0 and trails it on AutomationBench-AA. Treat as marketing until our harness says the same.
- **llama.cpp status (important for Vulkan):** model support PR [#32695](https://github.com/ggml-org/llama.cpp/pull/32695) was still **open/unmerged** on 2026-11-23, though latest release is v1.0.0 (2026-11-13) and ggml-org/Unsloth GGUFs exist and Unsloth says mainline loads them. Verify your build's `llama-server --version` and that it knows arch `inkling2_loop` before benchmarking. Unsloth's guide uses a custom build `b12649-mix-c7059d6`.
- **Vulkan:** [#32898](https://github.com/ggml-org/llama.cpp/issues/32898) "vulkan: add FA compact bias support for Inkling 2 Mini" is a draft PR opened 2026-11-23. Until it lands, expect flash-attention on Vulkan to be missing or to fall back; a Vulkan user ([#32836](https://github.com/ggml-org/llama.cpp/issues/32836), Ryzen 7 8745HS + 780M) used a fork with Inkling Vulkan optimizations. Do a smoke test with `-fa on` and `-fa off`.
- **Prefill bug** [#32778](https://github.com/ggml-org/llama.cpp/issues/32778): on b12619 (CUDA and CPU), prompts over ~96 tokens produced all-`?` output and the server stayed broken until restart. Our scenarios have long system prompts and tool schemas, so this would be fatal. Confirm that your build is past it with a 2k-token prompt before any run.
- **Reasoning budget bug** [#32836](https://github.com/ggml-org/llama.cpp/issues/32836): `--reasoning-budget N` re-arms on every new thinking block, so Inkling can think forever (finish_reason length, empty content). Do not rely on `--reasoning-budget`; cap with `max_tokens` and a turn limit, and count truncations as failures.
- Other open items: NaN perplexity on CUDA (#32710), no tensor-split mode (#32739), KV locality across layers (#32785). Search "inkling" in llama.cpp issues again on test day.
- Sampling: Unsloth's single preset is temp 1.0, top_p 1.0, top_k 0, min_p 0.0 ([Unsloth Mini page](https://unsloth.ai/docs/models/inkling-2-mini)). It does not cover effort levels, template fixes, or tool calling for Mini (confirmed by reading the page).

## 3. Knowledge cutoff and release dates (hypothesis check)

- No lab stated a cutoff for any of the three. Do not build the experiment on cutoffs from datasheets.
- Third-party claim, unverified: one aggregator ([howaiworks.ai](https://howaiworks.ai/models/qwen)) lists January 2026 for the Qwen3.6 line; DataLearner lists "No data". A [compiled cutoff list](https://metehan.ai/articles/llm-knowledge-cutoff-dates/) [3P] says Alibaba publishes no single cutoff page. Qwen3.8: undisclosed per [DeepLearning.ai](https://www.deeplearning.ai/the-batch/qwen3-8-max-lands-with-a-bang).
- Release dates give only an upper bound: Qwen3.6 (Apr 2026) < Qwen3.8 (Aug 2026) < Inkling 2 Mini (Nov 20, 2026). Cutoffs are typically 3-9 months before release, so ordering is plausible but unproven.
- **Measure the cutoff instead** (section 5). This also makes the hypothesis testable in its own right.

## 4. Thinking on vs off for agentic tool use: published evidence

Summary: thinking helps single-turn function calling at medium scale, is mixed to harmful for long multi-turn tool loops, and costs 3-10x tokens.

- **Qwen3 tech report** ([arXiv 2505.09388](https://arxiv.org/abs/2505.09388), parsed locally from the PDF) [OFF]. BFCL v3: Qwen3-30B-A3B 69.1 thinking vs 58.6 non-thinking (+10.5); Qwen3-14B 70.4 vs 61.5 (+8.9). The unified-model table shows BFCL roughly flat (+/-2) after mode fusion, but the in-house ToolUse benchmark jumped +13 to +15 with thinking. Single-turn/short-horizon evidence only.
- **Small Qwen3 agents on GAIA** ([arXiv 2601.11327](https://arxiv.org/html/2601.11327v1)) [3P], 165 questions, one run: Qwen3-4B 13.3 (no think) vs 9.1 (full think); 8B 10.3 vs 16.4; 14B 17.6 vs 20.6; 32B 25.5 vs 23.0. Failure modes under thinking: skipped tool calls, endless tool loops, format drift. Direction depends on size, noise is large at n=165.
- **tau-bench** ([arXiv 2406.12045](https://arxiv.org/abs/2406.12045)) [3P/academic]: adding a "think" tool did not help function-calling agents. Also reports pass^k, which is the right metric for reliability across repeated runs (see section 5).
- **CCTU** ([arXiv 2603.15309](https://arxiv.org/pdf/2603.15309)) [3P]: extended reasoning left some strong models more confident in wrong initial plans. Only skimmed through search snippets.
- **Artificial Analysis** [3P] Qwen3.6-35B-A3B ([reasoning](https://artificialanalysis.ai/models/qwen3-6-35b-a3b), [non-reasoning](https://artificialanalysis.ai/models/qwen3-6-35b-a3b-non-reasoning)): reasoning variant emitted ~150-160M output tokens on the Intelligence Index vs ~28M non-reasoning, i.e. about 5.5x. Page snapshots show different index versions (reasoning 32 vs 18; non-reasoning 24 vs 15), so quote only the token ratio, not the scores.
- **Inkling-specific:** the lab itself says minimum effort "does not fully disable reasoning", so the Inkling "off" arm is really "minimal reasoning". Report it as `effort=none`, not as "no thinking". Consider also a mid arm (`medium` = 0.7).
- Gap: I found no controlled thinking on/off study on BFCL v4 multi-turn or Terminal-Bench for models of this size. Our harness is the evidence.
- Practical implication for scoring: log reasoning tokens, total tokens, wall-clock, tool-call count and truncation rate per run. Report score per 1k output tokens next to raw score.

## 5. Methodology

### 5.1 Seeds and scenarios
Assume the 2.4 point seed swing is a per-run SD on the 11-point rubric (conservative). Two-sample, alpha 0.05, power 0.80, effect 1.0 point: n = 2 (1.96+0.84)^2 sigma^2 / delta^2.

| Per-run SD | Runs per arm, independent | Runs per arm, paired (rho 0.5) |
|---|---|---|
| 2.4 | ~90 | ~45 |
| 1.2 (if 2.4 is the range of 3-6 seeds) | ~23 | ~11 |
| 1.0 | ~16 | ~8 |

- A "run" here is one suite-level score (mean of the 9 scenarios per seed). Averaging 9 scenarios per seed already cuts noise, so the true per-run SD may be smaller than 2.4; measure it from your first 3 seeds and recompute.
- Design: **paired** (same scenarios, same seeds, same judges across models); compute the difference per scenario-seed and bootstrap the CI of the mean difference, clustering by scenario. This is the standard recommendation of Miller, "Adding Error Bars to Evals" ([arXiv 2411.00640](https://arxiv.org/abs/2411.00640), from memory, not re-fetched).
- **Recommendation:** stage it. Screen with 4 seeds x 9 scenarios per arm (6 arms is cheap enough), drop clear losers (>2 points behind), then run the top 2-3 arms to 10-12 seeds. A true 1-point gap is only resolvable at roughly 10-12 paired seeds; at 4-6 seeds you can reliably call only gaps of ~2 points or more. Pre-declare "tie" for differences whose 95% CI crosses 0 or is under 1 point.
- Also report pass^k style consistency (fraction of seeds a scenario is solved at or above a bar), as in tau-bench; it matters more than the mean for fleet-ops reliability.
- Use fixed seeds in llama-server where possible, but note sampling at temp 1.0 means seed controls only the draw, not the model's variance of interest. Vary seeds across arms identically.
- Count timeouts, truncations (`finish_reason=length`) and malformed tool calls as zero-scoring runs, not as missing data. Inkling's loop risk makes this critical.

### 5.2 Blind LLM-as-judge
All from memory (not re-fetched this session); treat citations as pointers.
- Position bias and verbosity bias are documented in [Zheng et al., MT-Bench / Chatbot Arena, arXiv 2306.05685](https://arxiv.org/abs/2306.05685). Mitigate by randomizing order, or by scoring each answer independently against a rubric rather than pairwise.
- Length bias: [Length-Controlled AlpacaEval, arXiv 2404.04475](https://arxiv.org/abs/2404.04475). Strip or normalize formatting, include length as a covariate in a regression of judge score, and check the score-vs-length correlation per arm. Thinking arms often emit longer final answers.
- Panel of judges from different families beats one big judge and is cheaper: [PoLL, arXiv 2404.18796](https://arxiv.org/abs/2404.18796). Use 3 judges from different vendors, average, and report inter-judge agreement (Krippendorff alpha or per-criterion Spearman).
- Self-preference: judges favor their own family's output ([arXiv 2404.13076](https://arxiv.org/abs/2404.13076)). Exclude a judge from scoring its own family (no Qwen judge for Qwen arms, no Inkling judge for Inkling).
- Blind properly: remove model names, thinking traces, `<think>` tags, tokenizer artifacts and any tell-tale style (XML vs JSON tool-call syntax). Score the trace of tool calls plus the final state, not just prose.
- Prefer rubric items with checkable facts (did it call tool X with arg Y, did the final state match) over holistic 0-10 grading. A code-checked sub-score for tool correctness removes judge noise from the part that can be verified.
- Calibrate: re-score a 10% subsample twice to measure judge test-retest noise; add a few known-good and known-bad anchors to every judging batch.

### 5.3 Knowledge-recency probe
Goal: find each model's effective cutoff and test whether recency helps on brand-new software.
- Pattern from [FreshQA, arXiv 2310.03214](https://arxiv.org/abs/2310.03214) [3P/academic]: classify questions as never-changing, slow-changing, fast-changing, false-premise; grade in relaxed and strict modes. Models struggle most on fast-changing and false-premise items.
- Build questions from **dated, verifiable artifacts** with answers that cannot be guessed: release notes and changelogs, GitHub release tags, CVE ids and dates, package versions on PyPI/npm/crates, kernel/llama.cpp/Qwen/Inkling release dates. Example: "What is the first llama.cpp release tag to support X?" Ground truth comes from the tag API, not from a model.
- Make an **evenly spaced timeline**: 8-10 items per month from about 2025-06 to 2026-11, so you can plot accuracy vs event date and read the cutoff as the knee. Include items at 3, 2, 1 months before each model's release.
- Score three outcomes: correct, **stale** (gives the previous version or the old behavior as current), and abstain/"I don't know". Staleness rate = stale/(stale+correct); a model that abstains is better than one that confidently serves stale answers. Add false-premise items ("Qwen3.9-27B"- style nonexistent versions) to catch confabulation.
- Include **tool-relevant** items: current CLI flags or API signatures that changed after the cutoff, then run the fleet-ops scenario twice, once with the new tool doc in context and once without, to separate "knows it" from "can read the doc". That second contrast is the one that decides whether a newer cutoff matters for agents, because agents are given the docs.
- Run probes with thinking off, one sample at temp 0 plus one at the recommended temp; closed-book, no tools. Use a string/regex or exact-version match for grading, no LLM judge needed.
- Contamination caution: questions about events after a model's real cutoff are the signal; questions from the last month before release may have thin training coverage and look "stale" even for the best model. Do not read one miss as a cutoff.

## 6. Harness checklist
1. Pin `llama-server` build and record `--version`, commit, model SHA, quant, `-fa`, KV type, ctx, for each arm.
2. Pass `--jinja` always. Start from the sampling in section 1, not llama.cpp defaults (defaults are top_k 40, top_p 0.95, min_p 0.05, temp 0.8, which matches none of these models).
3. Per-request, send sampling in the body so the thinking and non-thinking presets differ cleanly; toggle through `chat_template_kwargs` per request where the server supports it.
4. Smoke tests per model before the real run: (a) 2k-token prompt, (b) one tool call round-trip with an assistant `tool_calls` history turn (catches Inkling's string-args template error), (c) thinking off actually yields no `<think>` block (Inkling will still reason a little), (d) `max_tokens` large enough that 81,920-class thinking fits.
5. Cap tokens and turns for every arm (Inkling's card asks for it); record truncations.
6. Save raw transcripts including reasoning for post-hoc audit, but hide them from judges.

## Sources not fully verified
- Section 5.2 paper citations and the Miller error-bars paper are from memory; arXiv ids are believed correct but not re-fetched.
- CCTU and Klear-AgentForge claims come from search summaries; the PDFs were not parsed. The Qwen3 report numbers were parsed from the PDF; the column mapping of the unified-model table is read from layout text and could be off by one column.
- Inkling 2 Mini's training-data doc and the Hugging Face blog's llama.cpp section were not read in full.
