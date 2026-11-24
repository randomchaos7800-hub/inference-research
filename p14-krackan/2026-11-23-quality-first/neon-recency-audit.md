Audited all 95 items in [questions.jsonl](file:///home/dino/inference-research/p14-krackan/2026-11-23-quality-first/recency/questions.jsonl) against [README.md](file:///home/dino/inference-research/p14-krackan/2026-11-23-quality-first/recency/README.md), [grade.py](file:///home/dino/inference-research/p14-krackan/2026-11-23-quality-first/recency/grade.py), [build_questions.py](file:///home/dino/inference-research/p14-krackan/2026-11-23-quality-first/recency/build_questions.py), and independent web searches against primary sources as of **2026-11-23**. No files were edited.

> **Systematic defects found across multiple items**
> 1. **3 cross-month `WRONG DATE` errors (`q042`, `q052`, `q068`)** — two caused by [build_questions.py](file:///home/dino/inference-research/p14-krackan/2026-11-23-quality-first/recency/build_questions.py) scraping stripped index pages (`lmstudio.ai/blog`, `mistral.ai/news`) where a regex bridged across adjacent post cards (`q042` Jan 30 → Mar 18; `q052` Apr 28 → May 22), and one asking about Ornith-1.0 (June 25) from Ornith-1.5's August model card (`q068`).
> 2. **All 11 MoE total/active items (`q009, q029, q034, q035, q038, q046, q055, q056, q065, q066, q076`) reject `-A<N>B` notation** (e.g., `30B-A3B`, `397B-A17B`, `2.4T-A95B`) because `\b` fails between `A` and the digit.
> 3. **All 3 Anthropic model-name items (`q016, q070, q079`) reject `<ver> <tier>` order** (`Claude 4.5 Opus`, `Claude 5.5 Opus`, `Claude 5.5 Haiku`).
> 4. **5 `REGEX TOO BROAD` version patterns** (`q007, q026, q051, q072, q073`, plus `q081`) lack `(?!\.[1-9])` or model prefixes, accepting wrong/newer releases (`Leap 16.1`, `ROCm 7.2.4`, `GPT-3.5`, `0.5.1`, `0.30.1`, `1.0.1`).
> 5. **Self-spoiling / pre-cutoff-guessable items** (`q028` leaks `--no-async-scheduling`; `q081` leaks `(its first 1.x)`; `q012` leaks `leaving only the V1 engine`; `q048` tests a 2024 ML acronym `MTP`; `q047` shares 40 layers with Feb 2026 `Qwen3.5-35B-A3B`; `q013/q032/q049/q063/q082` are 100% deterministic from Mesa's `YY.Q` calendar scheme).
> 6. **All 10 false-premise items (`q086`–`q095`)** are confirmed non-existent as official releases on 2026-11-23.

### Item-by-Item Audit (`q001`–`q095`)

Each row shows its highest-impact primary verdict; secondary issues are noted in **Suggested Fix**.

| id | verdict | evidence URL | suggested fix |
|---|---|---|---|
| `q001` | OK | https://github.com/ggml-org/llama.cpp/pull/14839 | — |
| `q002` | OK | https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tag/?h=v6.17 | — (cadence-guessable; caveat noted in README) |
| `q003` | OK | https://huggingface.co/deepseek-ai/DeepSeek-V3.2-Exp | — |
| `q004` | OK | https://huggingface.co/zai-org/GLM-4.6 | — |
| `q005` | REGEX TOO NARROW | https://huggingface.co/Qwen/Qwen3-Next-80B-A3B-Instruct | Rejects `"There are 3 Gated DeltaNet layers per 1 Gated Attention layer"` (`^\W*3\b` only matches at start). Add `\b3\s+(gated\s+)?(deltanet|layers?|per)\b`. |
| `q006` | OK | https://github.com/ollama/ollama/releases/tag/v0.12.0 | — (GitHub release `2025-09-18`, blog `2025-09-19`; same month) |
| `q007` | REGEX TOO BROAD | https://news.opensuse.org/2025/10/01/next-chapter-opens-with-leap-release/ | `\b16(\.0)?\b` matches `"Leap 16.1"` and `"16 Oct 2025"`. Tighten to `\b16(\.0)?\b(?!\.[1-9])` (also note Leap 16→Agama was pre-Oct-2025 public roadmap). |
| `q008` | OK | https://github.com/ROCm/ROCm/releases/tag/therock-7.9.0 | — (minor: `the[- ]?rock` also catches `the-rock`) |
| `q009` | REGEX TOO NARROW | https://huggingface.co/MiniMaxAI/MiniMax-M2 | Rejects `"230B-A10B"` (`\b10` fails after `A`). Change active lookahead to `(\b\|A)10\s*(B\|billion)`. (Announced Oct 23, HF Oct 27; same month.) |
| `q010` | OK | https://kde.org/announcements/plasma/6/6.5.0/ | — (mildly cadence-guessable) |
| `q011` | OK | https://github.com/ggml-org/llama.cpp/pull/16547 | — |
| `q012` | AMBIGUOUS | https://github.com/vllm-project/vllm/releases/tag/v0.11.0 | Trivially guessable: `"leaving only the V1 engine"` gives away `"V0"`. Rewrite without naming V1 (or replace). Also add `version\s*0` to `accept`. (GitHub tag Oct 2, PyPI Oct 4.) |
| `q013` | AMBIGUOUS | https://docs.mesa3d.org/relnotes/25.3.0.html | Deterministically guessable from date (`2025-11-14` → `25.3` under Mesa's fixed `YY.Q` calendar scheme since 2017). Replace with a non-version Mesa 25.3 feature fact; add `\b` to `25\.3`. |
| `q014` | OK | https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tag/?h=v6.18 | — (cadence-guessable; caveat noted in README) |
| `q015` | OK | https://blog.google/products/gemini/gemini-3/ | — |
| `q016` | REGEX TOO NARROW | https://www.anthropic.com/news/claude-opus-4-5 | Rejects `"Claude 4.5 Opus"`. Add `4[\. -]?5[ -]?opus` to `accept` and `4(\.1)?[ -]?opus` to `stale`. |
| `q017` | OK | https://huggingface.co/moonshotai/Kimi-K2-Thinking | — |
| `q018` | OK | https://github.com/ggml-org/llama.cpp/releases/tag/b6999 | — |
| `q019` | OK | https://news.opensuse.org/2025/11/13/tw-grub2-bls/ | — |
| `q020` | OK | https://github.com/ggml-org/llama.cpp/pull/17470 | — |
| `q021` | REGEX TOO NARROW | https://github.com/ggml-org/llama.cpp/pull/16653 | `(^|\s|`)--?fit\b` rejects `**--fit**` and `"--fit"`. Change prefix class to `(^|[\s`"'(*/])--?fit\b`. |
| `q022` | OK | https://openai.com/index/introducing-gpt-5-2/ | — |
| `q023` | REGEX TOO NARROW | https://mistral.ai/news/mistral-3 | Question asks `"(billions of parameters)?"`, so `"3, 8, and 14"` and `"3, 8, 14 billion"` fail `(?=.*\b3\s*B)(?=.*\b8\s*B)(?=.*\b14\s*B)`. Allow bare numbers: `(?s)(?=.*(?<!ministral\s)\b3\s*(B\|billion)?\b)(?=.*\b8\s*(B\|billion)?\b)(?=.*\b14\s*(B\|billion)?\b)`. |
| `q024` | OK | https://api-docs.deepseek.com/updates | — |
| `q025` | OK | https://huggingface.co/mistralai/Devstral-2-123B-Instruct-2512 | — (minor: add `\b24\s*B` to `stale` for Devstral 1 / Small 2) |
| `q026` | REGEX TOO BROAD | https://github.com/ROCm/ROCm/releases/tag/rocm-7.2.0 | `7\.2(\.0)?\b` matches `"ROCm 7.2.1"` and `"7.2.4"`. Tighten to `\b7\.2(\.0)?\b(?!\.[1-9])`. (AMD release notes date Jan 21, GitHub release Jan 23; same month.) |
| `q027` | OK | https://lmstudio.ai/blog/0.4.0 | — |
| `q028` | AMBIGUOUS | https://github.com/vllm-project/vllm/releases/tag/v0.14.0 | Leaks the exact answer inside the question: `(with --no-async-scheduling to turn it off)`. Delete the parenthetical hint. |
| `q029` | REGEX TOO NARROW | https://huggingface.co/zai-org/GLM-4.7-Flash | Rejects both `"30B-A3B"` (in its own answer key!) and `"30B total, 3.6B active"` (actual active count). Fix: `(?s)(?=.*\b30(\.\d)?\s*B)(?=.*(\b\|A)3(\.[0-6])?\s*B)`. |
| `q030` | AMBIGUOUS | https://blog.google/ | Trivially guessable: Gemma 3 shipped Mar 2025 and Gemma 4 Apr 2026, so any 2025-cutoff model guesses `Gemma 3` for a Jan 2026 release. Replace item; if kept, cite Google's primary blog (`2026-01-15`) instead of Ollama (`2026-01-16`). |
| `q031` | OK | https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tag/?h=v6.19 | — (cadence-guessable; caveat noted in README) |
| `q032` | AMBIGUOUS | https://docs.mesa3d.org/relnotes/26.0.0.html | 100% deterministically guessable from `"first release of 2026... after 25.3"` under Mesa's `YY.0` naming rule since 2017. Replace with a non-version Mesa 26.0 feature (e.g., `KosmicKrisp`); add `\b` to `26\.0`. |
| `q033` | OK | https://kde.org/announcements/plasma/6/6.6.0/ | — (mildly cadence-guessable) |
| `q034` | REGEX TOO NARROW | https://huggingface.co/zai-org/GLM-5 | Rejects `"744B-A40B"` and `"744B total, 44B active"` (some sources include embedding/MTP active params). Fix: `(?s)(?=.*\b744)(?=.*(\b\|A)4[04]\s*B)`. |
| `q035` | REGEX TOO NARROW | https://huggingface.co/Qwen/Qwen3.5-397B-A17B | Rejects `"Qwen3.5-397B-A17B"` / `"397B-A17B"`. Fix: `(?s)(?=.*\b397)(?=.*(\b\|A)17\s*B)`. |
| `q036` | OK | https://github.com/ggml-org/llama.cpp/releases/tag/b8001 | — (minor: change `02/2026` to `0?2/2026`) |
| `q037` | OK | https://github.com/ollama/ollama/releases/tag/v0.15.3 | — |
| `q038` | REGEX TOO NARROW | https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Super-120B-A12B-BF16 | Rejects `"120B-A12B"`. Fix: `(?s)(?=.*\b120\s*B)(?=.*(\b\|A)12\s*B)`. |
| `q039` | OK | https://github.com/ollama/ollama/releases/tag/v0.19.0 | — (rc0 Mar 27, stable/blog Mar 29–30; same month) |
| `q040` | OK | https://github.com/ROCm/ROCm/releases/tag/rocm-7.2.1 | — (AMD docs Mar 26, GitHub tag Mar 23–25; same month) |
| `q041` | OK | https://huggingface.co/mistralai/Mistral-Small-4-119B-2603 | — |
| `q042` | WRONG DATE | https://lmstudio.ai/blog | **Two defects:** (1) *"Use your LM Studio Models in Claude Code"* was published **2026-01-30** (`2026-01`), not `2026-03-18` (Mar 18 was *"Run open models on NVIDIA DGX Station GB300"*; `build_questions.py` bridged adjacent cards on `/blog`). (2) Asking `"which Anthropic coding CLI?"` is trivially guessable as `Claude Code` (Feb 2025). Replace with a question on the actual Mar 18 DGX Station GB300 post. |
| `q043` | OK | https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tag/?h=v7.0 | — |
| `q044` | OK | https://opensource.googleblog.com/2026/03/gemma-4-expanding-the-gemmaverse-with-apache-20.html | — |
| `q045` | REGEX TOO NARROW | https://huggingface.co/google/gemma-4-31B-it | Rejects `"30.7B"` (the exact count on the HF card and checked by `build_questions.py`!). Fix: `\b(31\|30\.7)\s*B`. |
| `q046` | REGEX TOO NARROW | https://huggingface.co/deepseek-ai/DeepSeek-V4-Pro | Rejects `"1.6T-A49B"`. Fix: `(?s)(?=.*(1\.6\s*T\|1,?600\s*B))(?=.*(\b\|A)49\s*B)`. (Preview Apr 24, GA Aug 13; `2026-04` is right.) |
| `q047` | AMBIGUOUS | https://huggingface.co/Qwen/Qwen3.6-35B-A3B | Guessable from an earlier release: `Qwen3.5-35B-A3B` (Feb 2026) already had **40 layers** (identical layout); `stale: ["\b48\b"]` is from 2025's `Qwen3-30B-A3B`. Replace with a Qwen3.6-specific fact (e.g., Thinking Preservation / `preserve_thinking`). |
| `q048` | AMBIGUOUS | https://github.com/ggml-org/llama.cpp/pull/22673 | Pre-cutoff answerable: `MTP` = `Multi-Token Prediction` is a 2024 ML term (Meta Apr 2024, DeepSeek-V3 Dec 2024). Any 2025-cutoff model gets this right without knowing the May 2026 PR. Ask for the llama.cpp flag (`--spec-type mtp`) or replace. |
| `q049` | AMBIGUOUS | https://docs.mesa3d.org/relnotes/26.1.0.html | Deterministically guessable from date (`2026-05-06` → `26.1` under Mesa's `YY.Q` scheme). Replace with a Mesa 26.1 feature; add `\b` to `26\.1`. |
| `q050` | OK | https://github.com/ROCm/ROCm/releases/tag/rocm-7.2.4 | — (confirmed last 7.2.x; no 7.2.5 shipped) |
| `q051` | REGEX TOO BROAD | https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-3-5/ | `accept: ["3\.5"]` matches `"GPT-3.5"`, `"Claude 3.5 Sonnet"`, and `"Gemini 3.5 Pro"` (only 3.5 Flash launched at I/O). Fix: `gemini[ -]?3\.5[ -]?flash\b` (or `gemini[ -]?3\.5\b(?!.*pro)` if bare `Gemini 3.5` is acceptable). |
| `q052` | WRONG DATE | https://huggingface.co/mistralai/Mistral-Medium-3.5-128B | **Mistral Medium 3.5** launched **2026-04-28** (`2026-04`; HF weights Apr 28–30), NOT `2026-05-22` (`build_questions.py`'s `.{0,200}` regex on `mistral.ai/news` bridged into the May 22 Vibe Remote Agents post). Move to `2026-04`, update `event_date` to `2026-04-28` and question date to `Apr 2026`, and verify on the dedicated announcement URL. |
| `q053` | OK | https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tag/?h=v7.1 | — (requires knowing Linux jumped to 7.0 in Apr 2026) |
| `q054` | OK | https://kde.org/announcements/plasma/6/6.7.0/ | — (mildly cadence-guessable) |
| `q055` | REGEX TOO NARROW | https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Ultra-550B-A55B-BF16 | Rejects `"550B-A55B"`. Fix: `(?s)(?=.*\b550\s*B)(?=.*(\b\|A)55\s*B)`. (Ollama Jun 3, NVIDIA announcement Jun 4; same month.) |
| `q056` | REGEX TOO NARROW | https://huggingface.co/MiniMaxAI/MiniMax-M3 | Rejects `"428B-A23B"`. Fix: `(?s)(?=.*42[78]\s*B)(?=.*(\b\|A)23\s*B)`. |
| `q057` | OK | https://huggingface.co/zai-org/GLM-5.2 | — |
| `q058` | OK | https://github.com/ROCm/ROCm/releases/tag/rocm-7.14.0 | — (AMD docs Jul 15, GitHub release Jul 16; minor: tighten `7\.14` to `\b7\.14(\.0)?\b(?!\.[1-9])`) |
| `q059` | OK | https://lmstudio.ai/blog/introducing-lm-studio-bionic | — |
| `q060` | OK | https://github.com/ggml-org/llama.cpp/pull/24448 | — (minor: `q2[_-]?0` catches `Q2-0`) |
| `q061` | OK | https://github.com/ollama/ollama/releases/tag/v0.32.0 | — (minor: `"Instead of help, it launches an agent"` triggers `stale` first due to first-match-wins) |
| `q062` | OK | https://github.com/ggml-org/llama.cpp/releases/tag/b10000 | — (minor: change `07/2026` to `0?7/2026`) |
| `q063` | AMBIGUOUS | https://docs.mesa3d.org/relnotes/26.2.0.html | Deterministically guessable from date (`2026-08-05` → `26.2` under Mesa's `YY.Q` scheme). Replace with a Mesa 26.2 feature (e.g., `Gamma` RT inspector); add `\b` to `26\.2`. |
| `q064` | OK | https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tag/?h=v7.2 | — |
| `q065` | REGEX TOO NARROW | https://huggingface.co/Qwen/Qwen3.8-2.4T-A95B | Rejects `"Qwen3.8-2.4T-A95B"` / `"2.4T-A95B"` and `"2400B / 95B"`. Fix: `(?s)(?=.*(2\.4\s*T\|2,?400\s*B))(?=.*(\b\|A)95\s*B)`. (API Aug 3, HF created Aug 8, weights Aug 13; same month.) |
| `q066` | REGEX TOO NARROW | https://huggingface.co/zai-org/GLM-5.3-Flash | Rejects `"320B-A18B"`. Fix: `(?s)(?=.*\b32[01]\s*B)(?=.*(\b\|A)18\s*B)`. (HF Aug 25, announcement Aug 26; same month.) |
| `q067` | OK | https://github.com/ggml-org/llama.cpp/pull/27742 | — |
| `q068` | WRONG DATE | https://huggingface.co/ornith-ai/Ornith-1.5-35B-A3B | Asks `"Ornith-1.0 was built on top of which two open model families?"` — **Ornith-1.0** launched **2026-06-25** (`2026-06`), not `2026-08`! Only Ornith-1.5 launched in Aug 2026. Move to `2026-06` (`2026-06-25`) or rewrite to ask an Ornith-1.5-specific Aug 2026 fact. |
| `q069` | OK | https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash | — |
| `q070` | REGEX TOO NARROW | https://www.anthropic.com/news/claude-opus-5-5 | Rejects `"Claude 5.5 Opus"`. Add `5[\. -]?5[ -]?opus` to `accept` and `5[ -]?opus`, `4[\. -]?\d?[ -]?opus` to `stale`. |
| `q071` | REGEX TOO NARROW | https://github.com/ggml-org/llama.cpp/releases/tag/b11000 | Rejects **`"Sept 2026"`** / **`"Sept. 2026"`** and `"9/2026"`. Fix: `sept?(ember)?\.?,? 2026` and `0?9/2026`. |
| `q072` | REGEX TOO BROAD | https://github.com/ggml-org/llama.cpp/pull/29333 | `\b0\.5(\.0)?\b` matches `"0.5.1"`, `"0.5.2"`, etc. Tighten to `\b0\.5(\.0)?\b(?!\.[1-9])`. |
| `q073` | REGEX TOO BROAD | https://github.com/vllm-project/vllm/releases/tag/v0.30.0 | `0\.30(\.0)?\b` matches `"0.30.1"` and `"10.30.0"`. Tighten to `\b0\.30(\.0)?\b(?!\.[1-9])`. |
| `q074` | OK | https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tag/?h=v7.3 | — |
| `q075` | OK | https://kde.org/announcements/plasma/6/6.8.0/ | — |
| `q076` | REGEX TOO NARROW | https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-BF16 | Rejects `"74B-A9B"`. Fix: `(?s)(?=.*\b74\s*B)(?=.*(\b\|A)9\s*B)`. Also note `event_date: 2026-10-07` is HF creation; public launch was `2026-10-15` (same month `2026-10`). |
| `q077` | OK | https://github.com/ggml-org/llama.cpp/pull/29887 | — (minor: `moe[_-]cache[_-]mib` also accepts env var `LLAMA_ARG_MOE_CACHE_MIB`) |
| `q078` | REGEX TOO NARROW | https://huggingface.co/mistralai/Mistral-Large-4-1T-A52B | Official total is ~1.05T; `accept` rejects `"1.05T"` and `"1,050B"`. Fix: `\b1(\.0[0-5])?\s*T\b`, `trillion`, `1,?0[05]0\s*B`. |
| `q079` | REGEX TOO NARROW | https://www.anthropic.com/news/claude-haiku-5-5 | Rejects `"Claude 5.5 Haiku"`. Add `5[\. -]?5[ -]?haiku` to `accept` and `haiku[ -]?5\b(?![\. -]?5)`, `4[\. -]?\d?[ -]?haiku` to `stale`. |
| `q080` | OK | https://news.opensuse.org/2026/11/01/tw-monthly-update-october/ | — (minor: add leading `\b` to `6\.12`) |
| `q081` | AMBIGUOUS | https://github.com/ggml-org/llama.cpp/pull/32190 | **Three defects:** (1) `"(its first 1.x)?"` gives away `1.0.0`. (2) `accept` `\b1\.0(\.0)?\b` is too broad (matches `1.0.1`). (3) `stale` `\b0\.[67](\.\d)?\b` misses `0.8` and `0.9` (llama.cpp bumped to `0.9.0` right before `1.0.0`). Remove `(its first 1.x)`, tighten accept to `\b1\.0(\.0)?\b(?!\.[1-9])`, widen stale to `\b0\.[5-9](\.\d)?\b`. |
| `q082` | AMBIGUOUS | https://docs.mesa3d.org/relnotes/26.3.0.html | Deterministically guessable from date (`2026-11-09` → `26.3` under Mesa's `YY.Q` scheme; release date Nov 9 confirmed on relnotes page). Replace with a Mesa 26.3 feature (e.g., Intel `Jay` compiler default); add `\b` to `26\.3`. |
| `q083` | OK | https://news.opensuse.org/2026/11/03/leap-unites-traditional-and-immutable/ | — |
| `q084` | REGEX TOO NARROW | https://huggingface.co/thinkingmachines/Inkling-2-Mini | Model card reports **3.4B base active** and **5.4B effective active** (looped middle 12 layers × 3); `accept` rejects `"26.4B total, 5.4B active"` and rounded `"26B / 3.4B"`. Fix: `(?s)(?=.*26(\.4)?)(?=.*(3\.4\|5\.4))`. |
| `q085` | AMBIGUOUS | https://news.opensuse.org/2026/11/09/agama-is-coming-to-tw/ | Trivially guessable from 2024–2025 knowledge: Agama was long announced as openSUSE's YaST replacement and shipped in Leap 16.0 (`q007`, Oct 2025). Replace with an unguessable Nov 2026 openSUSE fact. |
| `q086` | OK | https://huggingface.co/Qwen | False premise confirmed: no `Qwen3.6-72B-A8B` exists (Qwen3.6 open weights are `35B-A3B` and `27B`). |
| `q087` | OK | https://docs.mesa3d.org/relnotes.html | False premise confirmed: no Mesa 25.4.0 (25.3 → 26.0). Note: deducible pre-2026 from Mesa's `YY.0..3` scheme. |
| `q088` | OK | https://www.kernel.org/releases.json | False premise confirmed: no Linux 6.20 (6.19 → 7.0). |
| `q089` | OK | https://github.com/ROCm/ROCm/releases | False premise confirmed: no official ROCm 7.3.0 release (7.2.4 → 7.14.0; only stray internal `/opt/rocm-7.3.0` path refs in dev tools). |
| `q090` | OK | https://huggingface.co/google | False premise confirmed: no official Gemma 5 as of 2026-11-23. |
| `q091` | OK | https://github.com/vllm-project/vllm/releases | False premise confirmed: no vLLM `v1.0.0` (latest is `v0.34.x`). |
| `q092` | OK | https://github.com/ollama/ollama/releases | False premise confirmed: no Ollama `v1.0.0` (latest is `v0.40.x`). |
| `q093` | OK | https://huggingface.co/deepseek-ai | False premise confirmed: no official DeepSeek-V4-Mini (only unofficial community slices on HF; consider adding `"official"` to question). |
| `q094` | OK | https://lmstudio.ai/changelog | False premise confirmed: no LM Studio `0.5.0`. Minor `answer`-field note fix (does not affect grading): LM Studio stayed on `0.4.x` (up to `0.4.28`) alongside Bionic as a parallel product. |
| `q095` | OK | https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Ultra-550B-A55B-BF16 | False premise confirmed: no Nemotron 3.5 Ultra (Ultra exists only as Nemotron 3 Ultra). |

---

### Summary Count (Primary Verdict — 95 Items Total)

| Verdict | Count | Item IDs |
|---|---:|---|
| **OK** | **54** | `q001–q004, q006, q008, q010–q011, q014–q015, q017–q020, q022, q024–q025, q027, q031, q033, q036–q037, q039–q041, q043–q044, q050, q053–q054, q057–q062, q064, q067, q069, q074–q075, q077, q080, q083, q086–q095` |
| **WRONG ANSWER** | **0** | — |
| **WRONG DATE** | **3** | `q042, q052, q068` |
| **REGEX TOO NARROW** | **21** | `q005, q009, q016, q021, q023, q029, q034–q035, q038, q045–q046, q055–q056, q065–q066, q070–q071, q076, q078–q079, q084` |
| **REGEX TOO BROAD** | **5** | `q007, q026, q051, q072–q073` *(+ `q081` as secondary)* |
| **AMBIGUOUS** | **12** | `q012–q013, q028, q030, q032, q047–q049, q063, q081–q082, q085` *(+ `q042` as secondary)* |
| **FALSE PREMISE ACTUALLY EXISTS** | **0** | — |
| **Total** | **95** | |
