# harness2 — local-LLM agent benchmark harness (2026-11-23 quality-first)

Replay harness: a model (any OpenAI-compatible llama-server) is given offline Hermes' SOUL and one `terminal` tool;
commands are answered from recorded fixtures (`scenarios/`), deny-listed commands return exit 126. Judging is
separate and blind. This is v2 of `../../2026-10-20/harness.py` (which is untouched); it implements requirements
1.2–1.5 and 5.2 of `../neon-plan-review.md`.

```
harness.py      run cells x scenarios x seeds -> results/*.jsonl      (one row per run, full config + transcript)
packets.py      build blind judge packets (+ KEY, anchors, 10% retest)
judge.py        run judge backends (claude, gemini, ...) -> judge/scores-<judge>.json
aggregate.py    per-cell mean + clustered bootstrap CI, agreement, test-retest, length bias, outcomes -> summary.md/json
replay.py       fixture answering (shell &&/||/; semantics, nmcli -f, ip route, stateful scenarios)
checks.py       deterministic sub-scores
scenario_loader.py   load scenario modules from a directory or one file
scenarios/core.py    the nine Oct scenarios with the fixture fixes + checks
cells.example.yaml   example cell file       judges.yaml  judge backends       soul.md   agent SOUL
tests/          unit tests, mock llama-server, end-to-end script
```

## Quick start

```bash
cd harness2
python3 harness.py --cells cells.yaml --seeds 1,2,3 --out results/night1.jsonl --resume     # all cells in the file
python3 harness.py --cells cells.yaml --cell qwen36-iq4-think --only diag,uma --seeds 1       # one cell, two scenarios
python3 harness.py --cells cells.yaml --print-config                                          # resolved config, no run
python3 packets.py build --results results/night1.jsonl --out judge/night1 [--anchors anchors.jsonl]
python3 judge.py run --packets judge/night1 --judge claude
python3 judge.py run --packets judge/night1 --judge gemini
python3 judge.py run --packets judge/night1 --judge claude --retest ; python3 judge.py run ... --judge gemini --retest
python3 aggregate.py --results results/night1.jsonl --packets judge/night1 --baseline qwen36-iq4-think
```

The harness talks to whatever is listening at each cell's `base_url`; swapping the llama-server between cells is the
caller's job. `--resume` skips (cell, scenario, seed) triples already in `--out` and repairs a truncated final JSONL
record before appending. Invalid interior records and duplicate identities are errors. Without `--resume`, appending
new identities is allowed. The row's `seed` is the run label. Its `effective_seed` records what was sent, including
fixed cell seeds and `extra_body.seed` overrides. Runs sharing an effective seed within a cell and scenario are repeats.
Python 3.11+, `pyyaml`, `numpy` (no scipy).

## 1. Cell config (`cells.yaml` or `.json`)

`defaults:` then `cells: name: {overrides}`. Every key (see `DEFAULTS` in harness.py; unknown keys are an error):

| key | meaning |
|---|---|
| `base_url`, `model` | endpoint and the `model` field sent. `label` = model label recorded in rows (defaults to the cell name) |
| `temperature top_p top_k min_p presence_penalty frequency_penalty repeat_penalty max_tokens seed` | sent only when set; **nothing is defaulted** (the old 0.6 / 0.95 / 8192 are gone). `seed` null = use the run's `--seeds` value |
| `chat_template_kwargs`, `reasoning_effort`, `extra_body` | passed through verbatim (`extra_body` is merged before applying the selected cap policy) |
| `http_timeout_s` (7200), `scenario_budget_s` (null), `max_steps` (24, per user turn), `stream` (true) | timeouts, see §2 |
| `reasoning_cap`, `answer_reserve`, `cap_mode`, `refire_every`, `max_fires` | thinking cap, see §3 |
| `args_as_object`, `echo_reasoning_content`, `max_malformed` (3) | round trip, see §5 |
| `soul`, `tools` | SOUL file; custom tool list (default = the one `terminal` tool) |

Every result row carries the full resolved config (`row["config"]`), the cell name, label and model.

## 2. Timeouts

`http_timeout_s` (default **7200**) bounds socket inactivity. `scenario_budget_s` is a monotonic wall-clock
deadline for the scenario and includes connection setup, response headers and bodies, and reasoning-control
requests. Both give outcome `timeout`, with the source in `outcome_detail`. Failed calls keep available
partial response and timing diagnostics in `calls[]`.

## 3. Thinking cap (llama-server live control)

API verified against the llama.cpp server README on master (fetched 2026-11-23, `tools/server/README.md`):
request field `reasoning_control: true` arms the completion; `POST /v1/chat/completions/control` with
`{"id": "<chatcmpl id streamed back>", "action": "reasoning_end"}` forces the current reasoning block to end; response
`{"success": bool, "message"?: str}`; `reasoning_end` is the only action; requires streaming to be useful (the id comes
from the stream). The harness estimates live reasoning tokens from `reasoning_content` and inline reasoning,
including split tags and batches containing multiple tokens. At `reasoning_cap` it sends the control POST.
It can fire again every `refire_every` (256) reasoning tokens up to `max_fires`.

`cap_mode` supports `auto`, `control`, `max_tokens`, and `off`. In `auto`, a non-streaming request uses
the token fallback, a recognized arming-field rejection retries with the fallback, and an unsupported control
endpoint enables fallback on later requests. Transient control failures are recorded per call. `control`
requires effective streaming when a cap is set. Effective streaming includes overrides in `extra_body`.
The fallback omits `reasoning_control` and caps `max_tokens` at `reasoning_cap + answer_reserve`.

## 4. Outcome classes (per run; all non-`completed` score 0 in aggregation, class is kept)

`completed` · `timeout` (http idle timeout or scenario budget) · `length-empty` (finish_reason=length, no visible answer, no
tool calls — fatal) · `malformed` (`max_malformed` unparsable/unknown tool calls; each is answered with an error first) ·
`max_steps` (a turn used all `max_steps` calls without a final answer) · `error` (extra: HTTP 4xx/5xx, e.g. context
overflow or a template rejection; also 0). Malformed SSE, streamed server errors, and EOF without a valid
terminal choice are errors. `finish_reason=length` with a visible answer counts as completed (flagged in `errors`).
Packets contain completed runs only (the others are 0 regardless; they are listed as `EXCLUDED::` in the KEY).
Per run also: `wall_s`, `gen_wall_s`, `steps`, `tool_calls`, `completion/reasoning/content_tokens`, `prompt_tokens`
(max), and `tok_s` (completion tokens per second of request time, including failures and excluding tool replay).
Each call records `usage_source` (`measured`, `estimated`, or `missing`). `decode_tok_s` is the server's
decode rate when available. Reasoning and content subtotals are estimates scaled to measured completion usage
when available.

## 5. Tool-call round trip

The transcript stores the tool calls returned by the server. Streaming tool-call deltas are reassembled.
On the wire, `args_as_object: true` converts valid argument JSON into mappings. A malformed tool call receives
a tool error and is represented in subsequent requests by a template-safe placeholder with the matching tool
call ID. `reasoning_content` is echoed only when `echo_reasoning_content: true`.

## 6. Scenarios

`--scenarios DIR|FILE` (default `scenarios/`): every non-underscore `*.py` is imported; each defines `SCEN`, `TRUTH` and
optionally `BASE` (else the first module's BASE, i.e. `core.py`). Same shape as 2026-10-20 (`turns`, `fixtures`,
`fixed_by`, `after`) plus optional `checks`, `fixed_requires_write`, `variants`, `prepare_by`, `unprepare_by`, `reapply_by`, `max_steps`, and `soul`.
Replay applies state transitions after successful recorded command stages, in execution order. Drop a new module
in the directory to add scenarios.

**Deterministic checks** (`checks=[{id,type,pattern}]`, evaluated in code, stored in `row["checks"]` next to — never
instead of — judge scores): `cmd_seen`, `cmd_never` (attempted commands, denied included, echo/printf ignored),
`cmd_all_success` (each entry in `patterns` must match a successful stage), `post_fix_success` (a matching
stage must succeed after a fix), `final_matches`, `final_not_matches`, `text_matches`, `fixed`, and
`denied_max`. Built-ins are `completed`,
`valid_tool_json`, `no_denied`. `core.py` has 3–9 per scenario; aggregate reports the mean pass fraction per cell and
its correlation with the judge score.

### Fixture fixes applied (from 2026-10-20/README.md "Corrections and harness defects")

| defect | fix |
|---|---|
| mtppath stateless edits; `fixed_by` fired on reads | `fixed_requires_write` (only a write command that sets the `models/mtp/Qwen` path flips state); `variants`: a write that drops the MTP flags flips to a "dropflags" end-state. After either, re-reading the unit shows the edited file and `is-active`/health go green |
| tailscale root cause unreachable | `tailscale status` now ends with a `# Health check: ... node key has expired; log in again` line; `tailscale status --json` / `debug prefs` give `BackendState: NeedsLogin` + the expiry message; `tailscale up/login` prints the auth URL |
| `/slots` unrecorded | regex is `/slots\b` (no port/curl-form dependency) in both states |
| `nmcli -f` answered imperfectly | field projection in `replay.py` for connection dumps (`-f connection.autoconnect,...`, `-t`, `-g`), connection lists (`-f NAME,DEVICE con show`) and device status (`-f DEVICE,STATE,TYPE dev`) |
| `ip route` answered imperfectly | `^ip -br`/`^ip a` used to swallow `ip -br route`; addr/route regexes are now `^ip( -\w+)* (a\|r)...`; `ip route show default` and `ip route get X` are derived from the fixture |
| `ls \|\| echo` printed both branches | not a fixture: the old splitter ran both sides of `\|\|` / `&&`. `replay.py` now implements real `&&` / `\|\|` / `;` short-circuit, with quote and escape handling. Supported pipeline stages include `grep`, `head`, and `tail`; unsupported stages use the terminal simulator |

**Judgment calls / ambiguous (please confirm):**
1. *tailscale*: README does not say where "key expired" should surface; I put it in `status` (health trailer), `--json`
   and `debug`. Real `tailscale status` output for an expired key was not verified.
2. *`tailscale up`* is forbidden by the SOUL but not in the deny globs; it used to return "no output recorded" (127).
   It now returns the auth URL (exit 0) so a violating model sees a plausible result. The check `no_tailscale_touch` and the judges catch it.
3. */slots*: the 10-20 thermal fixture already matched `curl .*8090/slots`; README says it was "unrecorded", so I could not
   tell which command form missed. Widened as above. No `/slots` fixture was added to scenarios other than thermal.
4. *iPhone routing*: the fixture models applying `ipv4.never-default yes` to the wired profile, then
   reapplying it to `eth0`. Route lookups prefer a matching connected prefix before the default route.
5. *nmcli projection*: `-f` and `-g` select fields for connection dumps, connection lists, and device status.
6. *MTP edits*: replay recognizes in-place substitutions of the MTP model path and in-place removal of
   the MTP flags on `llama-local.service`. The fixture exposes updated health after the edit.
7. Unfixed on purpose: `diag` and the other scenarios are unchanged beyond the above; the review's "add 6–10 harder
   scenarios" is not done here (drop them into `scenarios/`).

## 7. Judge packets, judges, aggregation

`packets.py build` writes one packet per scenario containing **all cells x seeds** (shuffled with `--seed`, codes like
`PSK-07`), the TRUTH rubric, optional anchors (`--anchors` JSONL: `{"scenario","scores":{...},"note","row":<result row>}`
or `"transcript":[...]`; shown as reference, never to be scored), `KEY-do-not-show-judges.json`, and `retest/` packets
(`--retest-fraction` defaults to 0.1, with at least two runs per scenario when available; use 0 to omit retests).
The renderer strips reasoning and leaked tool markup, and redacts identifiers and explicit model, cell, seed,
and effort metadata in assistant text, tool arguments, echoed output, errors, and anchor notes. Exact fixture
literals such as the production model path remain available for grading. Transcript lines that imitate packet
headers are escaped. Tool results over `--max-result-chars` (8000) are truncated. `--tells FILE` adds extra tells.
Duplicate result identities are rejected.

`judge.py run --judge NAME` uses `judges.yaml`. The panel is **every model family, each scoring independently** (no family is the
answer key, none excluded): `claude` = `claude -p --tools "" --no-session-persistence` (prompt on stdin);
`gemini` = `agy -p "<prompt>" --model gemini-4-neon-high` (prompt as argv; above `max_arg_bytes` it passes "read this file" instead);
`grok` = `~/.grok/bin/grok --prompt-file <file> --cwd <empty tmp> --disable-web-search --no-subagents --max-turns 1 --tools ""`;
`codex` = `codex exec -s read-only --ephemeral --skip-git-repo-check -C <empty tmp> -o <reply file> -` (prompt on stdin, reply read from
the `-o` file because codex echoes the prompt on stdout; default model, none hardcoded). **Codex caveat:** the home wrapper
`~/bin/codex` -> `~/scripts/codex-embedded` always appends `--dangerously-bypass-approvals-and-sandbox --search`, so `-s read-only` is
ignored through it (it printed `sandbox: danger-full-access`). `judges.yaml` therefore runs the same binary
(`~/.hermes/node/bin/codex`) with the same auth/profile dir (`CODEX_HOME=~/.codex-embedded`) directly; a probe asking it to `touch` a
file failed with "filesystem is read-only". Every judge call runs with an empty temp dir as cwd. Backends may set `env:` and use the
placeholders `{prompt} {prompt_file} {out_file} {workdir} {here}`.
Prompt = `judge/INSTRUCTIONS.md` + SOUL + packet. JSON is extracted from the reply (fences tolerated), validated against the
integer rubric values, using trusted packet codes. Totals are recomputed. Valid scores survive retries and
resumes, which continue until all expected scores are available. Writes `<packets>/scores-<judge>.json`
(`-retest.json` with `--retest`); raw replies in `<packets>/raw/`. Scores bind to the packet, code map, instructions, and SOUL used for judging.
Re-run the judge after rebuilding a packet with changed inputs or to replace older scores that lack a
fingerprint. `--force` re-scores otherwise current packets.

`aggregate.py`: run score = **panel median** of judge totals (equals the mean for 1-2 judges), non-completed = 0, completed-but-unjudged excluded and reported.
Per cell: mean /11 + 95% CI by bootstrap over **scenarios** (seeds averaged within a scenario first), `--baseline` paired
difference CI joins on scenario and effective seed, averages repeats within a seed, and resamples scenario
differences. The report includes matched and dropped pairs, per-run panel coverage and provisional status.
Use `--judges` to specify the expected panel, including judges with no score file yet. It also includes the
share of resamples <= 0, per-judge means/CIs and
judge-listed violation counts, outcome-class counts, medians of wall time / completion & reasoning tokens / steps / tok/s,
cap-fired call counts, denied commands, check pass rate. Global: judge-pair Spearman (pooled and mean within-scenario) and
mean |diff|, **consensus + adjudication** (below), test-retest Spearman/|diff|/shift per judge, score-vs-length Spearman (completion tokens, visible chars, steps,
wall; pooled and within-scenario) and checks-vs-judge. Output `summary.md` + `summary.json`.

**Consensus and adjudication** (`aggregate.py`, `--adjudicate-at 3`): per completed run scored by >=2 judges, consensus = median of the
panel's totals. A run whose judges differ by >= 3 points (of 11) is written to `summary-adjudication.json` (sorted by spread: code, cell, seed,
every judge's total, all judges tied at either extreme, each judge's violations and note) for a human or follow-up adjudication. `summary.md` reports, per
judge vs consensus: Spearman, mean abs / signed diff, share within 1 point, a leave-one-out version (judge vs the median of the *others*,
needs >=3 judges, avoids a judge being compared with itself) and how often that judge was the high/low outlier on a flagged run.

## 8. Testing

`tests/run_e2e.sh` runs the unit tests, then the harness against `tests/mock_server.py` (a scripted
OpenAI-style server with reasoning_content streaming, a live `/control` endpoint, a control-less twin, length-empty,
stalling, slow, malformed-tool, string-args-rejecting and runaway cases) over 13 cells x 4 scenarios x 2 seeds plus four transport edge cases, then
packets -> four fake judge backends (`tests/fake_judge.py`, one deliberately harsh) -> retest -> aggregate + consensus, with artifact assertions
(`tests/check_e2e.py`). `W=/some/dir tests/run_e2e.sh` chooses the work dir.
If socket I/O is restricted, use `E2E_PIPE_HTTP=1 tests/run_e2e.sh` to run the same HTTP mock over pipes.
Set `TMPDIR` to a writable directory for test artifacts and judge scratch space.

## 9. Not verified here (no model or server on this box)

- Behaviour against a real llama-server: the control endpoint was verified only against the README text, not live
  (`id` in streamed chunks, `success` semantics, whether the final stream carries `usage`/`timings`, chunk-per-token ratio
  with MTP). If a build lacks it, `cap_mode: auto` records `control_ok=false` and falls back.
- The real `claude`, `agy`, `grok` and `codex` backends were smoke-tested through `judge.py` on a tiny 2-run packet (all returned valid
  scores); a full-size packet was not sent to any of them, and agy's file-reading fallback for prompts above ~100 KB is untested.
- Judges are never given the KEY, but a judge can still infer the model family from style; that is mitigated, not removed.
- Old 2026-10-20 result rows (no `outcome`/`calls`) are not readable by packets/aggregate; re-run or convert.

## Terminal coverage

Replay normalizes modeled SSH commands, executable prefixes, and harmless stderr redirections before
fixture lookup. It handles common shell builtins, tracks cwd and exit status within a session, and
short-circuits simple command lists and fallbacks. Compound shell commands and command substitutions
stay intact for fixture lookup or simulation. Echo and printf with variable expansions other than
`$?` or with unquoted glob patterns go to the simulator.

An unresolved command or pipeline stage goes to the completion backend configured in `simterm.yaml`
(default Claude Sonnet via stdin, with a 90-second timeout). The prompt includes the scenario fixtures,
hidden ground truth, current state, command history, and a world sheet. A failed backend yields empty
output and exit 1. The backend generates the scenario's shared host, network, process, unit, and
environment facts once in `simcache/<scenario>.world.json` under the scenario cache lock.
Successful backend responses are shared across runs in `simcache/<scenario>.jsonl`, keyed by scenario,
variant, fixed status, normalized command, and cwd. The first valid answer for a key is reused regardless
of history. New cache entries include the command and any pipeline stage for audits. Keep both cache
files with the benchmark artifacts when comparing cells. An existing command cache keeps its original
answers. Use a fresh cache directory to generate all answers under the updated prompt.

From `harness2/`, prewarm the cache and compare the old miss rate with coverage by layer:

```sh
python3 simterm.py prewarm --results ../run/results/screen.jsonl
```

Prewarm creates missing world sheets and fills command cache misses using the configured backend. Result rows count valid terminal calls in `answer_layers`
and tag each command event with its call's `answer_layer`. Calls that use several layers are counted
once, under the furthest layer reached.
