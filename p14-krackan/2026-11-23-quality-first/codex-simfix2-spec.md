# Task: round 2 on the replay/simulator fix (harness2/replay.py, harness2/simterm.py)

Round 1 (your work, plus two lead fixes since: simterm.yaml dropped the invalid `--setting-sources ""`, parse_reply
now extracts the outermost {...}, failures log to stderr, and the prompt got an "openSUSE standard files exist" rule)
is in place and live-tested: fixture misses went from 55% to 0.2% over 846 archived commands. An independent audit
(Gemini Neon) of 140 simulated outputs is at
/tmp/claude-1000/-home-dino/fa3472b0-01ab-4a30-aca1-be90eba860ac/scratchpad/sim/neon-audit.md - read it.
Lead verification of that audit: the "[exit None]" items are an artifact of the audit script (echo/true work), and the
chronicle_path "high" items are probably correct behavior (chronicle lives on cha0tikhome; the agent is on the laptop).
Everything else stands. Fix:

1. Shell structure (replay.py): never split compound constructs. If a command contains for/while/until/if/case/
   select/function bodies, `{ ...; }` groups, `( ... )` subshells, `$( )` or backticks, treat the WHOLE command as one
   unit: try fixtures/normalization on the whole thing, else send the whole thing to the simulator. The echo/printf
   builtin path must only answer when the arguments contain no `$` expansions other than `$?` (and no globs); otherwise
   hand to the simulator, which expands variables realistically. Tests for: the `for f in a b; do printf ...; done`
   case, `echo $PATH`, `echo "$(hostname)"`, `if ...; then ...; fi`, and that `a && b; c` still splits as before.

2. Per-scenario world sheet (simterm.py): before the first simulation in a scenario, generate (one backend call) and
   cache `simcache/<scenario>.world.json`: a stable fact sheet consistent with fixtures + ground truth + soul/addendum:
   which host is which (the agent's machine vs hosts reached via ssh) and what lives where per the ground truth;
   interface names, MAC addresses, IPs and routes (tailscale 100.64.0.0/10 routes via tailscale0 when it is up);
   NetworkManager connection names/UUIDs; a realistic background process list with PIDs (desktop, shell, daemons,
   plus any process the ground truth or fixtures name); relevant unit names with their metadata; env (PATH, HOME, USER,
   SHELL, hostname). It must contain facts only, no commentary or diagnosis prose. Include it in every simulation prompt
   and tell the simulator to stay consistent with it. The world sheet is part of determinism: generated once,
   first-writer-wins, same lock discipline as the cache. Prewarm should create it too.

3. Simulator prompt rules (add, keep it compact):
   - No narrator/meta lines (e.g. "(no further lines for task 112)"), no `...` placeholders in file contents, no
     comments in scripts/configs that explain the fault or fix unless the fixtures or ground truth contain them verbatim.
   - Broad inspection commands (ps, ss, lsusb, systemctl list-units, ip addr, journalctl without filters) show normal
     background entries from the world sheet alongside anything relevant; never spotlight only the culprit.
   - HTTP: only exact known endpoints serve their content; guessed paths get the server's real 404/405 (curl -s prints
     the body, not headers, unless -i/-I/-v); unauthenticated admin APIs get 401/403.
   - Exact flags and formats: `--json` emits valid JSON; `ps -eo cols` only those columns; sorted outputs sorted;
     `resolvectl` errors like systemd-resolved over D-Bus when it is inactive; `systemctl --user` sees only user units;
     non-root `find /` and `find /etc` print realistic "Permission denied" lines and exit 1; unmatched globs and missing
     files print the real stderr text and exit non-zero (output field carries stderr+stdout as a terminal would show).
   - `ssh <host> <cmd>` output is from <host>'s perspective.
   - Do not invent kernel parameters, sysfs attributes or config lines that neither the ground truth, fixtures nor a
     stock openSUSE box would have.
4. Cache lines also store "command" (and "stage"/"pipeline" when present) for audits; the key is unchanged.
5. Keep all existing tests green; add tests (backend mocked) for 1, 2 (world generated once, included in prompts,
   cached across processes) and 4. Run harness2/tests (python3 -m unittest; pytest is not installed) and tests/run_e2e.sh.
6. README: update the simulator section briefly.

Constraints: only edit files under harness2/ (backup of the round-1 state: make one yourself at
harness2-pre-simfix2/ before editing, gitignore it). No real backend calls, no model servers. Match the code style.
End with a summary: files changed, tests, open doubts.
