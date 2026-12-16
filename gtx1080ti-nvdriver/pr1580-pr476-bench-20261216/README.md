# 2026-12-16: PR #1580 event/sync smoke and the #476 topology guard on two GTX 1080 Tis

- **#1580** (skoroneos, P102-100 support, head `64e26bbf`): correct on both cards (0 mismatches, no hangs, clean kernel log, 45 s load 8.98/9.01 TFLOPS), but blocking CUDA event waits stall: 5-22 of every 2000 at 5.0-5.7 ms and a few at 78-90 ms, against at most 1.8 ms in six runs on our production build. Upstream master `77a2df42` cannot open CUDA on a 1080 Ti, so there is no upstream baseline. Details: [1580-BENCH.md](1580-BENCH.md). Posted: nvdriver#1580 comment 7776333363.
- **Peer copy:** every build except our production branch gives 1.58 GB/s card to card (production 6.27). Not caused by #1580.
- **#476 topology guard** (`40cc1f174`): accepted on both 1080 Tis with the same note value as production, memory held 5508 MHz under load. That branch has no PMU fan control, so card 1 reached 81 C in a 45 s load. Details: [476-TOPO-SILICON.md](476-TOPO-SILICON.md).
- Raw logs: `1580-bench-logs/` (control run in `control/`).
