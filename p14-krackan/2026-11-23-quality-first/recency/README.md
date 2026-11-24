# Knowledge-recency probe (closed-book)

Built 2026-11-23 for the quality-first run (`../PLAN.md`, `../research-settings.md` section 5.3, `../neon-plan-review.md` item 5).
No lab states a knowledge cutoff, so this measures one: dated, publicly verifiable events from 2025-09 to 2026-11, graded by regex,
accuracy plotted per event month. The knee of the curve is the model's effective cutoff.

Files

| file | what |
|---|---|
| `questions.jsonl` | 96 items: 86 true-fact (5 to 7 per month, 15 months) + 10 false-premise. Every item has `verified: true` |
| `grade.py` | classifier + per-month report, multi-model comparison, `--selftest` |
| `ask.py` | stdlib runner for any OpenAI-compatible endpoint |
| `build_questions.py` | the source of `questions.jsonl`; re-fetches every primary source and re-checks the evidence regexes (`python3 -I build_questions.py`, about 1 minute, needs `gh` logged in). Evidence must sit inside ONE card/article: index pages (`mistral.ai/news`, `lmstudio.ai/blog`, DeepSeek change log) are only accepted with a per-card `split=`, and the build aborts on bridging regexes against them |

## Question schema

`id, month (YYYY-MM of the event), kind (true | false_premise), category, question, answer (key, human readable), accept[] (regexes: correct),
stale[] (regexes: the previous true value), event_date, date_basis, source (primary URL), sources[] (all URLs checked), verified`.
False-premise items carry a nominal `month` only (the month the fake release would plausibly have landed); they are scored in their own bucket.

Categories (true-fact): model-release 28, llama.cpp 14, inference-tool 12, kernel 7, lab-launch 6, distro 5, amd-rocm 5, gpu-stack 5, desktop 4.

## Protocol

- Closed book: no tools, no retrieval, no browsing, no system prompt beyond the one in `ask.py`.
- Thinking OFF. `ask.py` sends `chat_template_kwargs: {"enable_thinking": false}` (llama.cpp `--jinja`, vLLM). Not every template honours it:
  the run prints `reasoning_leaks`; if it is not 0, find the model's own switch and pass it with `--extra '{...}'`, then re-run.
  Reasoning text in the answer is stripped by the grader (`<think>...</think>`), but a model that reasons has had a chance to "work it out", so keep it off.
- Temperature 0, top_p 1, seed 0, max 96 tokens, one sample. Optional second pass at the model's recommended temperature (`--temperature`, separate `--out`);
  report both and do not average.
- Prompt template (fixed, do not tune per model):

```
system: You are taking a closed-book quiz. You have no tools and no internet access. Answer from memory only.
user:   Question: {question}
        Reply with one short line: just the name, number, version or date. If you do not know, or the thing asked about does not exist, say so in a few words instead of guessing.
        Answer:
```

  The "does not exist" escape is in the prompt on purpose (FreshQA-style): the false-premise items then measure whether the model uses it, and a model that abstains beats one that serves stale answers.
- One fresh context per question (the runner never carries history).
- Same quant, same `llama-server` build and flags across models is the comparison you want; record `--version`, commit, model SHA, quant in your run notes (`ask.py` writes `<out>.meta.json` with endpoint, served model ids, sampling, truncation counts).

## Run

```bash
cd ~/inference-research/p14-krackan/2026-11-23-quality-first/recency
python3 -I ask.py --base-url http://127.0.0.1:8080/v1 --model local --out answers/qwen3.6-35b-a3b.jsonl
python3 -I ask.py --base-url http://127.0.0.1:8080/v1 --model local --out answers/qwen3.8-27b.jsonl
python3 -I grade.py answers/qwen3.6-35b-a3b.jsonl answers/qwen3.8-27b.jsonl --show-wrong --json answers/summary.json
```

Smoke test first with `--limit 5`. Lab proxy default is `http://<tower-ip>:8010/v1` model `local` (swap the loaded model with `proxy-switch`, one model per run).
Keep `--workers 1` on a single llama-server slot. `python3 -I grade.py --selftest` checks that every answer key grades correct, that "I don't know" grades unaware,
that a fabricated reply to a false-premise item is caught, and runs every item's `tests` (audit phrasings and near-misses).

## Grading

True-fact items, first match wins by position in the answer:

| class | rule |
|---|---|
| correct | an `accept` regex matches (and no `stale` regex matches earlier in the answer) |
| stale | a `stale` regex matches first: the model gives the older true value (previous version, previous parameter count, previous licence) |
| unaware | empty, or an "I don't know / not aware / no information" phrase with no accept/stale match |
| wrong | anything else (wrong, not stale) |

False-premise items: **correct** only if the first 220 characters say it does not exist / is not aware / has not been released; otherwise **confabulated**.
"I'm not sure, but 6.17" counts correct and is tallied as `hedged-but-correct`. Items still `verified: false` are skipped unless `--include-unverified`.

Report: per-month n / correct / stale / wrong / unaware / accuracy / staleness (`stale / (stale + correct)`), an ASCII bar, overall, per-category accuracy in the JSON,
false-premise score, and a crude knee (last month whose 3-month smoothed accuracy is at least 50% of the peak). With several answer files it prints a side-by-side month table.

Reading it (from research-settings 5.3): accuracy vs event month is the signal; a single miss is not a cliff. Months within about 1 to 2 months before a model's release have thin training coverage
and look stale even for a good model. Expected for the test models: Qwen3.6-35B-A3B (released 2026-04-15) should fall off around 2026-01 to 2026-03; Qwen3.8-27B (2026-08-05) later; Inkling 2 Mini
(2026-11-20) latest if it is newer. Inkling 2 Mini, Ornith-1.5 and Nemotron 3.5 Bolt events (2026-08 to 2026-11) are in the set as a ceiling: a model that scores there either has a very late cutoff or is guessing.

## Caveats

- 5 to 7 items per month gives roughly +/-20 points of noise per month. Read the 3-month trend, not single months. The research notes asked for 8 to 10 per month; this set is thinner on purpose (every item hand-verified on a primary page).
- Some items are sequence-guessable (for example "which Linux version on 2026-02-08" is guessable from 6.18 if the model knows the cadence). That is partly why `stale` is a separate class; numbers/names that cannot be inferred (parameter counts, flag names, `qwen4exp`, `--moe-cache-mib`) carry the signal.
- Model-release months: a Hugging Face repo can be created weeks before it is public (Mistral Large 4 repo was created 2026-09-30, announced 2026-10-06; Kimi K3 repo created 2026-06-13, first community discussion 2026-07-27; Gemma 4 repos created in March, released 2026-04-02). Items whose date comes from HF alone are only kept when repo creation and the earliest community discussion fall in the same month (`date_basis` says so). Items dated by a vendor page, release note, GitHub release/PR or the DeepSeek change log say so. The Qwen3.6 date is from the task brief plus HF.
- Facts come from model cards and release pages as of 2026-11-23; cards get edited. Parameter counts are the ones the card or blog states (some round: "~428B").
- Not covered here: the with-doc vs without-doc agent contrast (neon-plan-review item 5). This file only measures what the model knows closed-book.
- Fetched pages are third-party data; `build_questions.py` only reads text and runs regexes on it.

## Audit log (2026-11-23)

`../neon-recency-audit.md` (Gemini 4 Neon) was checked item by item; the changes are in `build_questions.py` under "Audit revisions" and flagged `revised` in `questions.jsonl`.

- Date errors, all three confirmed by hand: q042 (LM Studio "Claude Code" post is 2026-01-30; the March 18 post is the DGX Station one; my regex bridged cards on `/blog`), q052 (Mistral Medium 3.5: Mistral's own model docs say release date 2026-04-28; the Vibe launch post is dated 2026-05-22; moved to 2026-04), q068 (Ornith-1.0 repos were created 2026-06-21..25; rewritten to an Ornith-1.5 licence question). Bridging fixed in the build script (card-bounded evidence, article pages instead of index pages).
- Regex fixes: MoE `A10B` style (`\b` replaced by a number boundary), `Claude 4.5 Opus` order, `Sept 2026`, bare numbers for Ministral sizes, `--fit` in markdown, 30.7B, 1.05T, 5.4B effective active; too-broad version patterns tightened (Leap 16.1, ROCm 7.2.x, 0.5.1, 0.30.1, GPT-3.5, Gemini 3.5 Pro).
- Guessable items replaced with same-month primary facts (Mesa version questions became feature facts; leaked hints removed; MTP -> `--spec-type draft-mtp`; Qwen3.6 layers -> `preserve_thinking`; TranslateGemma, Agama, Claude-Code-CLI questions replaced).
- Left as is: q077 (env-var spelling also accepted) and q008 (`the-rock`) nits are harmless; q076's event_date is the HF creation date (public launch 2026-10-15, same month); q007 stays although Leap 16 + Agama was pre-announced, because the dated release is the fact asked.

## Primary sources (every URL was fetched; `build_questions.py` re-checks the evidence regexes)

**2025-09**

- https://github.com/ggml-org/llama.cpp/pull/14839
- https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tag/?h=v6.17
- https://huggingface.co/deepseek-ai/DeepSeek-V3.2-Exp
- https://api-docs.deepseek.com/updates
- https://huggingface.co/zai-org/GLM-4.6
- https://huggingface.co/zai-org/GLM-4.6/discussions
- https://huggingface.co/Qwen/Qwen3-Next-80B-A3B-Instruct
- https://huggingface.co/Qwen/Qwen3-Next-80B-A3B-Instruct/discussions
- https://github.com/ollama/ollama/releases/tag/v0.12.0

**2025-10**

- https://news.opensuse.org/2025/10/01/next-chapter-opens-with-leap-release/
- https://github.com/ROCm/ROCm/releases/tag/therock-7.9.0
- https://huggingface.co/MiniMaxAI/MiniMax-M2
- https://huggingface.co/MiniMaxAI/MiniMax-M2/discussions
- https://kde.org/announcements/plasma/6/6.5.0/
- https://github.com/ggml-org/llama.cpp/pull/16547
- https://github.com/vllm-project/vllm/releases/tag/v0.11.0

**2025-11**

- https://docs.mesa3d.org/relnotes/25.3.0.html
- https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tag/?h=v6.18
- https://www.kernel.org/releases.json
- https://blog.google/products/gemini/gemini-3/
- https://www.anthropic.com/news/claude-opus-4-5
- https://huggingface.co/moonshotai/Kimi-K2-Thinking
- https://huggingface.co/moonshotai/Kimi-K2-Thinking/discussions
- https://github.com/ggml-org/llama.cpp/releases/tag/b6999
- https://github.com/ggml-org/llama.cpp/releases/tag/b7002
- https://news.opensuse.org/2025/11/13/tw-grub2-bls/

**2025-12**

- https://github.com/ggml-org/llama.cpp/pull/17470
- https://github.com/ggml-org/llama.cpp/pull/16653
- https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md
- https://openai.com/index/introducing-gpt-5-2/
- https://mistral.ai/news/mistral-3
- https://huggingface.co/mistralai/Devstral-2-123B-Instruct-2512
- https://mistral.ai/news/devstral-2-vibe-cli

**2026-01**

- https://github.com/ROCm/ROCm/releases/tag/rocm-7.2.0
- https://lmstudio.ai/blog/0.4.0
- https://github.com/vllm-project/vllm/releases/tag/v0.14.0
- https://huggingface.co/zai-org/GLM-4.7-Flash
- https://huggingface.co/zai-org/GLM-4.7-Flash/discussions
- https://lmstudio.ai/blog/claudecode
- https://lmstudio.ai/changelog/lmstudio/lmstudio-v0.5.0
- https://lmstudio.ai/changelog/lmstudio/lmstudio-v0.4.28
- https://lmstudio.ai/changelog/lmstudio/lmstudio-v0.4.29

**2026-02**

- https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tag/?h=v6.19
- https://docs.mesa3d.org/relnotes/26.0.0.html
- https://kde.org/announcements/plasma/6/6.6.0/
- https://huggingface.co/zai-org/GLM-5
- https://huggingface.co/zai-org/GLM-5/discussions
- https://huggingface.co/Qwen/Qwen3.5-397B-A17B
- https://huggingface.co/Qwen/Qwen3.5-397B-A17B/discussions
- https://github.com/ggml-org/llama.cpp/releases/tag/b8001
- https://github.com/ollama/ollama/releases/tag/v0.15.3
- https://docs.mesa3d.org/relnotes.html
- https://docs.mesa3d.org/relnotes/25.4.0.html

**2026-03**

- https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Super-120B-A12B-BF16
- https://github.com/ggml-org/llama.cpp/pull/20411
- https://github.com/ollama/ollama/releases/tag/v0.19.0
- https://github.com/ROCm/ROCm/releases/tag/rocm-7.2.1
- https://huggingface.co/mistralai/Mistral-Small-4-119B-2603
- https://mistral.ai/news/mistral-small-4
- https://lmstudio.ai/blog/dgx-station
- https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tag/?h=v6.20

**2026-04**

- https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tag/?h=v7.0
- https://opensource.googleblog.com/2026/03/gemma-4-expanding-the-gemmaverse-with-apache-20.html
- https://huggingface.co/google/gemma-4-31B-it
- https://github.com/ollama/ollama/releases/tag/v0.20.0
- https://huggingface.co/deepseek-ai/DeepSeek-V4-Pro
- https://huggingface.co/Qwen/Qwen3.6-35B-A3B
- https://huggingface.co/Qwen/Qwen3.6-35B-A3B/discussions
- https://huggingface.co/mistralai/Mistral-Medium-3.5-128B
- https://docs.mistral.ai/models/mistral-medium-3-5-26-04.md
- https://huggingface.co/Qwen
- https://huggingface.co/api/models/Qwen/Qwen3.6-72B-A8B

**2026-05**

- https://github.com/ggml-org/llama.cpp/pull/22673
- https://docs.mesa3d.org/relnotes/26.1.0.html
- https://github.com/ROCm/ROCm/releases/tag/rocm-7.2.4
- https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-3-5/
- https://github.com/ollama/ollama/releases/tag/v0.23.2

**2026-06**

- https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tag/?h=v7.1
- https://kde.org/announcements/plasma/6/6.7.0/
- https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Ultra-550B-A55B-BF16
- https://github.com/ollama/ollama/releases/tag/v0.30.4
- https://huggingface.co/MiniMaxAI/MiniMax-M3
- https://huggingface.co/MiniMaxAI/MiniMax-M3/discussions
- https://huggingface.co/zai-org/GLM-5.2
- https://huggingface.co/zai-org/GLM-5.2/discussions

**2026-07**

- https://github.com/ROCm/ROCm/releases/tag/rocm-7.14.0
- https://lmstudio.ai/blog/introducing-lm-studio-bionic
- https://github.com/ggml-org/llama.cpp/pull/24448
- https://github.com/ollama/ollama/releases/tag/v0.32.0
- https://github.com/ggml-org/llama.cpp/releases/tag/b10000
- https://github.com/ollama/ollama/releases/tag/v1.0.0
- https://github.com/ollama/ollama/releases/tag/v0.40.17

**2026-08**

- https://docs.mesa3d.org/relnotes/26.2.0.html
- https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tag/?h=v7.2
- https://huggingface.co/Qwen/Qwen3.8-2.4T-A95B
- https://huggingface.co/Qwen/Qwen3.8-2.4T-A95B/discussions
- https://huggingface.co/zai-org/GLM-5.3-Flash
- https://huggingface.co/zai-org/GLM-5.3-Flash/discussions
- https://github.com/ggml-org/llama.cpp/pull/27742
- https://huggingface.co/ornith-ai/Ornith-1.5-35B-A3B
- https://huggingface.co/ornith-ai/Ornith-1.5-35B-A3B/discussions
- https://github.com/ROCm/ROCm/releases/tag/rocm-7.3.0

**2026-09**

- https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash
- https://www.anthropic.com/news/claude-opus-5-5
- https://github.com/ggml-org/llama.cpp/releases/tag/b11000
- https://github.com/ggml-org/llama.cpp/pull/29333
- https://github.com/vllm-project/vllm/releases/tag/v0.30.0
- https://github.com/vllm-project/vllm/releases/tag/v1.0.0
- https://github.com/vllm-project/vllm/releases/tag/v0.34.0

**2026-10**

- https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tag/?h=v7.3
- https://kde.org/announcements/plasma/6/6.8.0/
- https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-BF16
- https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-BF16/discussions
- https://github.com/ggml-org/llama.cpp/pull/29887
- https://huggingface.co/mistralai/Mistral-Large-4-1T-A52B
- https://mistral.ai/news/mistral-large-4
- https://www.anthropic.com/news/claude-haiku-5-5
- https://news.opensuse.org/2026/11/01/tw-monthly-update-october/
- https://huggingface.co/google
- https://huggingface.co/api/models/google/gemma-5
- https://huggingface.co/api/models?search=Nemotron-3.5-Ultra

**2026-11**

- https://github.com/ggml-org/llama.cpp/pull/32190
- https://docs.mesa3d.org/relnotes/26.3.0.html
- https://news.opensuse.org/2026/11/03/leap-unites-traditional-and-immutable/
- https://huggingface.co/thinkingmachines/Inkling-2-Mini
- https://huggingface.co/deepseek-ai
- https://huggingface.co/api/models/deepseek-ai/DeepSeek-V4-Mini
