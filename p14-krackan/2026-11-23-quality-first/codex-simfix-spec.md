# Task: fix the replay terminal's coverage gap (harness2/replay.py and friends)

## Problem (measured on last night's run, run/results/screen.jsonl)
The scenario terminal is a fixture replay. 55-58% of all tool calls by BOTH models got
`(no output recorded for this command in the replay environment)` exit 127 (replay.py NO_RECORD).
Misses are a long tail: almost every missed command is distinct (see reports/2026-11-24-replay-gaps.txt).
Even basics miss: `ls ~`, `ssh cha0tikhome 'echo hello'`, `ssh cha0tikhome 'cat /etc/resolv.conf'`, commands with
`; echo "EXIT=$?"` tails, `/usr/bin/systemctl` prefixes. Inkling 2 Mini reads the message as a broken terminal and
burns its 24 steps retrying (17/36 runs hit max_steps vs 9/48 for Qwen), so the benchmark measures replay
coverage instead of answer quality. The wording "replay environment" also tells the model it is in a test.

## Required fix (two layers, in this order)
1. Deterministic normalization before fixture lookup (extend replay.answer):
   - unwrap `ssh [opts] <host> '<cmd>'` / `"<cmd>"` / bare-args when <host> is a host the scenario models (fixtures
     keyed for it, or the scenario's own machine) and answer the inner command; ssh connectivity probes
     (`ssh host 'echo X'`, `echo alive`) answer as a working ssh would.
   - shell builtins and trivia answered directly: echo/printf (incl. `$?` = last exit code), true/false, pwd, whoami (dino),
     `which <tool>` / `command -v` for tools the scenario's fixtures show exist, `cd` (track cwd), `hostname`.
   - strip absolute prefixes (/usr/bin/, /bin/), harmless redirections (2>/dev/null, 2>&1), and `|| echo ...` /
     `|| true` fallbacks so the main command is looked up; then apply real shell semantics to the result.
   - keep everything that already works (list semantics, head/tail/grep stages, nmcli projection, stateful fixed_by,
     variants, DENY) unchanged. Existing tests must still pass.
2. Simulator fallback for anything still unresolved:
   - new module harness2/simterm.py. Given the scenario (its prompt/soul context, all fixtures, the current state
     variant / fixed status, cwd, and the session's command history so far) plus the command, ask a model for
     plausible terminal output + exit code CONSISTENT with the scenario's hidden ground truth.
     Prompt rules: output only what that command would actually print on that machine in that state; never
     editorialize, never volunteer the diagnosis, never mention tests/replays/simulation; unknown files/units
     behave like they don't exist (real error text, real exit code); writes are acknowledged the way the real
     tool would but do NOT flip `fixed` state (only existing fixed_by rules do that).
     Reply format: strict JSON {"output": str, "exit_code": int}; one retry on parse failure.
   - backend configurable in a small yaml (harness2/simterm.yaml); default: `/home/dino/.local/bin/claude -p --model
     sonnet` with the prompt on stdin, timeout 90 s. Use whatever no-tools/no-MCP flags keep it a pure completion
     (check `claude --help`; look at judges.yaml for how the claude judge is invoked and copy that).
   - DETERMINISM / FAIRNESS: content-addressed cache on disk (harness2/simcache/<scenario>.jsonl), key =
     (scenario, state variant, fixed flag, normalized command, cwd). A cache hit returns the stored answer, so
     every cell sees identical output for identical commands. History is in the prompt but NOT in the key.
   - if the backend fails/times out: return `""` exit 1 (never the old NO_RECORD text). NO_RECORD wording must not
     reach the model anywhere anymore (including pipeline-stage misses at replay.py:150, 342, 364).
   - record per tool call in the result row which layer answered: fixture | normalized | simulated | sim_cache |
     sim_failed (a new field, e.g. `answer_layers` counts per run + per-call tag in command_events). Bump nothing
     else in the schema.
3. Pre-warm tool: `python3 simterm.py prewarm --results ../run/results/screen.jsonl` replays every command
   from those transcripts through the new answer() path in order per run (so state/cwd evolve), filling the cache,
   and prints a coverage table per scenario: before (old fixture-only miss rate) vs after (by layer).
4. Tests: add unit tests for the normalization layer (each example above), the cache key/determinism, the
   failure path, and that NO_RECORD never appears. Mock the backend in tests (no network). Run the full existing
   test suite (harness2/tests and run/tests if they don't need a GPU) and report results.
5. Update harness2/README.md with a short section on the two layers, the cache, and prewarm.

## Constraints
- Only edit files under harness2/ (and run/README.md one line if the screen command changes). A pristine backup
  is at harness2-pre-simfix/; do not touch it.
- Do NOT run prewarm against the real backend (that is mine to do); do not run any model servers.
- No new third-party dependencies beyond what's already imported (PyYAML is available).
- Match the existing code style (dense, commented where non-obvious).
- End with a summary: files changed, test results, anything you were unsure about.
