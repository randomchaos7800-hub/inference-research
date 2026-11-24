# Replay/simulator fix — handoff (2026-11-24 ~06:00)
State: P14 idle in production (llama-local on demand). Overnight pair run was stopped by Dino at 04:10 (control 48/48, Inkling high 36/48 on the OLD replay; kept for reference).
Done: harness2 simulator fix rounds 1+2 (Codex), lead fixes (simterm.yaml flag, JSON extraction, stderr logging, openSUSE rule). Tests 67/67 + e2e green.
Round-1 live coverage: fixture misses 55% -> 0.2%. Neon audit 1: GO WITH FIXES (leaks) -> round 2.
Round-2 prewarm (6 parallel): MANY backend CalledProcessError (likely claude -p rate limiting under parallel load) -> world sheets missing for 9 scenarios, sim_failed 25-64% in 5 scenarios. Must re-check sequentially before tonight.
Neon audit 2 (scratchpad sim/neon-audit2.md): round-1 leaks fixed; 4 high items: tailscale --json emits text; curl to a live port returns exit 7; sensors invents ACAD-acpi-0 (leak); find / misses bind-mounted config. Prompt additions listed there (sections 3.1-3.5).
Next: (1) diagnose the CalledProcessError (stderr), add backoff/retry in call_backend; (2) add Neon's 3.1-3.5 prompt rules; (3) sequential prewarm into a scratch cache, quick re-audit; (4) deploy harness2 to the P14 (rsync), empty simcache, launch ./screen.sh --stop-prod --cells qwen36-iq4mtp-think,inkling-q4kxl-high with a NEW results file; (5) judge on home per run/README section 3.
