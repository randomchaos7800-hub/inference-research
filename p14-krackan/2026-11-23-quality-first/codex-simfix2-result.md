Round 2 is implemented. I read the Neon audit and saved the round-1 state in `harness2-pre-simfix2/`, with an entry in `.gitignore`.

- `harness2/replay.py` keeps compound commands and command substitutions intact. Echo and printf defer variable expansion and globbing to the simulator. Simple command lists still short-circuit.
- `harness2/simterm.py` generates and atomically caches one world sheet per scenario under the existing cache lock. Prewarm creates missing sheets, and every backend simulation receives the sheet and the updated realism rules. New cache rows record command and pipeline metadata using the existing key formula.
- `harness2/README.md` documents the behavior. `harness2/tests/test_simterm.py`, `test_replay.py`, and `test_hard.py` cover the new behavior or supply mock world sheets.

**Verification:** All 67 unit tests passed. `E2E_PIPE_HTTP=1 tests/run_e2e.sh` passed with zero failures. No real backend calls were made, and no model servers were started.

**Open doubts:** Live output realism and the archived-command miss rate remain unverified for round 2. Existing cache hits still return their original answers, so a fresh cache is needed to measure the updated prompt.