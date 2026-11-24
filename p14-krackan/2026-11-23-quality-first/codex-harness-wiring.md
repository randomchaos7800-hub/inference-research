Wired all seven hard scenarios into the default harness. It now loads **16 scenarios: 7 hard and 9 core**. `../scenarios_hard.py` remains the single source of truth.

| Change | Files | Regression coverage |
|---|---|---|
| `cmd_precedes` | `checks.py` | Vacuous pass, reversed order, skipped prerequisite, and ordering within one command |
| Scenario SOUL addendum | `harness.py`, `packets.py`, `judge.py` | Captured the model’s system prompt and the judge’s actual prompt |
| Heredoc replay | `replay.py` | Quoted, unquoted, and tab-stripping delimiters, literal shell operators in the body, and input piped to `tee` |
| Write visibility and fixture errors | `replay.py`, `checks.py` | `echo`, `printf`, and `tee` reach command checks and state updates. The type-C sysfs write returns exit 1 with permission denied |
| Nonzero variant entry | `replay.py`, `checks.py`, `../scenarios_hard.py` | Rebase and merge conflicts exit 1, skip the following `&&` stage, and expose markers without scoring as resolved |
| Batched SSH | `replay.py` | Both quote styles preserve SSH context and replay each subcommand with the correct short-circuit behavior |
| Variant exit | `replay.py`, `../scenarios_hard.py` | Abort clears the conflict variant and restores pre-operation status and file contents |
| Scenario loading | `scenario_loader.py` | Default loading finds all 16. Explicit file loading still works |

**Verification:** All 53 unit tests passed. Scripted models covered all seven TRUTH fix paths, 43 forbidden-command or ordering cases, and eight forbidden final answers. `tests/run_e2e.sh` passed with zero failures using `E2E_PIPE_HTTP=1`. The sandbox blocked the default TCP mock server from opening a socket.

The forbidden-case tests cover one representative command per deterministic check. Memsync still uses a collapsed post-resolution fixture state for continue, push, and verification.