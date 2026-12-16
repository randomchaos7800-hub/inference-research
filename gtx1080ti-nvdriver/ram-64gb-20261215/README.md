# 48 -> 64 GB RAM on the bench: a bad first boot at XMP 3200, then 2933 -- 2026-12-15

**Question:** the big mixture-of-experts runs on this box (DeepSeek V4.1 Flash, Qwen3-Coder-Next 80B) keep part of the model in system RAM, and at 48 GB they were reading experts from the NVMe. What does going to 64 GB buy, and what does it cost?

**Answer (short):**
- **The first boot with the new RAM corrupted data.** With the XMP profile at DDR4-3200 and two different used kits mixed, btrfs reported checksum failures within 70 seconds of boot. We dropped the memory to **DDR4-2933**, ran a 20-minute `stress-ng` memory test over 48 GB (passed), and scrubbed the whole filesystem: one 4 KiB block of a systemd journal file written during the bad boot was damaged on disk; nothing else. That file was removed.
- **DeepSeek V4.1 Flash 1214 (Strata):** warm decode **7.32 -> 7.81 / 8.27 tok/s**, 98% of the experts it needs now in RAM instead of 92%; with DSpark 5.57 -> 6.77 (still slower than without it). Cold start unchanged (4.50 -> 4.21). Details: [../deepseek-v41-flash-20261214/](../deepseek-v41-flash-20261214/#12-15-evening-64-gb).
- **Qwen3-Coder-Next 80B (llama.cpp, `--no-mmap`):** **33.4 -> 32.07 tok/s** (-4%). The model was already fully in RAM at 48 GB, so the extra capacity does nothing for it and the lower memory clock costs a little. A run taken while the filesystem scrub was still going gave about 29.1; that is the scrub, not the RAM (see below).
- **mmap is now usable:** at 48 GB the 48.7 GB file paged from disk during the run (23.7 tok/s at the best split). At 64 GB the same command gives 31.98 tok/s, within 0-4% of `--no-mmap`.

## What changed
| | Before (week of 12-07 to 12-15) | After (12-15 evening) |
|---|---|---|
| Sticks | 2x 8 GB (the PC's original) + 2x 16 GB Corsair Vengeance LPX (CMK32 series, used, "ver 3.41") | 2x 16 GB Corsair Vengeance RGB Pro (CMW32GX4M2E3200C16, used, one stick "ver 5.33", one "ver 3.31") + the same 2x 16 GB LPX |
| Total / usable | 48 GB / 46 GB | 64 GB / 62 GB (`free -g`; 61.74 GB available to stress-ng) |
| Speed | DDR4-3200 (XMP) | **DDR4-2933** (XMP failed, see below) |

The RGB Pro pair was bought used for $135. Its two sticks carry different Corsair version numbers, so it is two different builds sold as one kit, and they were mixed with a third build (the LPX pair). Board: ASUS Prime Z390-A, i7-9700K.

## What happened (bench event log: [bench-event-log.txt](bench-event-log.txt))
1. **17:17** nvdriver held back from loading at the next boot (for the cold register read in [../driver-notes-20261215/](../driver-notes-20261215/)), power off, RAM installed.
2. **19:49** first boot, XMP at 3200. The cold read was taken. Then, at 19:50:02 and 19:50:23, the kernel logged:
   ```
   BTRFS warning (device nvme0n1p2): csum failed root 5 ino 1294519 off 7249920 csum 0x616f7732 expected csum 0x2e2846c0 mirror 1
   BTRFS warning (device nvme0n1p2): csum failed root 5 ino 65454 off 38727680 csum 0x604f8f6c expected csum 0x85f0bdfc mirror 1
   ```
   on `nvidia_rs.ko` and the rpm package database. We rebooted to lower the memory speed; the box did not come back on its own (it stopped before the OS, most likely at a BIOS prompt) and needed a monitor attached. That was our miss: we should have checked for checksum errors before calling the RAM install done.
3. **20:03** booted at DDR4-2933.
4. **20:04-20:24** `stress-ng` vm stressor for 20 minutes, 6 workers x 8 GB = 48 GB of 61.74 GB (the exact command line was not saved; the log states the setup), `passed: 6`, `failed: 0` ([stress-ng-20min.log](stress-ng-20min.log)). This is a load test, not a dedicated memory tester like memtest86; it would catch gross instability, not rare single-bit errors.
5. **20:27:54-20:33:04** `btrfs scrub` over 612 GiB: one uncorrectable 4 KiB block, in a systemd journal file under `/var/log/journal/` written during the bad boot (inode 2044746). Nothing else. The file was removed. The two files from step 2 scrubbed clean, so their checksum failures were bad data in RAM at read time, not damage on disk (our reading of the scrub result).
6. **20:35-20:44** the 64 GB reruns. Each run checked the btrfs counters before and after: `corruption_errs` stayed at 10 and the count of `csum failed` kernel lines at 7 ([csum-baseline.txt](csum-baseline.txt)). Both numbers are the record of steps 2 and 5 (the scrub logged the bad journal block again when it re-read it), not new errors.

## Qwen3-Coder-Next 80B-A3B Q4_K_M, 48 GB vs 64 GB
llama.cpp aa16847, `llama-bench -ngl 99 -fa on -t 7 -p 512 -n 64`, same file and commands as [../bench-queue-20261215/](../bench-queue-20261215/).

| Load | -ncmoe / -ts | 48 GB @ 3200: pp512 / tg64 | 64 GB @ 2933: pp512 / tg64 | raw (64 GB) |
|---|---|---:|---:|---|
| `-lm none` (`--no-mmap`) | 30 / 39/9 | 169 ± 1 / **33.4** | 169.62 ± 1.10 / **32.07** ± 0.21 | [qwen3-coder-next-nommap-64g/](qwen3-coder-next-nommap-64g/) (`-r 3`) |
| mmap | 38 / 1/1 | 97 ± 12 / 27.7 | 133.20 ± 0.06 / 28.25 | [bench-mmap-38-1x1.log](qwen3-coder-next-64g/logs/bench-mmap-38-1x1.log) (`-r 2`) |
| mmap | 30 / 39/9 | 40 ± 16 / 23.7 | 159.90 ± 0.02 / **31.98** | [bench-mmap-30-39x9.log](qwen3-coder-next-64g/logs/bench-mmap-30-39x9.log) (`-r 2`) |

- **The 29.1 run.** The first 64 GB `--no-mmap` run started at 20:29:07, while the scrub (20:27:54-20:33:04) was reading the whole NVMe and using CPU; it gave about 29.1 tok/s. It was rerun at 20:33:13, after the scrub finished, and gave 32.07. Both runs wrote to the same log file, so only the 32.07 log exists; the 29.1 figure comes from our session notes, not a surviving file.
- **-4% on decode** (33.4 -> 32.07) is the only cost we see from 2933 vs 3200. This model's CPU-side experts were all in RAM at 48 GB too, so it isolates the memory speed. One session each.
- The mmap rows at 64 GB ran with the file already in the page cache (61 GB buff/cache), so their load times (19-38 s) do not include a cold read from NVMe. Cold-cache mmap load was not measured.

## Caveats
- RAM size and RAM speed changed together; the Coder-Next `--no-mmap` row is the closest thing to a speed-only comparison.
- Single runs per configuration on the 64 GB side.
- The stress test passed; the data loss from step 2 is limited to the one journal block we know of. We cannot rule out corrupted data written elsewhere during the 70 seconds at 3200 that btrfs had no reason to read back, other than through the full scrub, which found nothing else.

## Files
- [RESULTS-bench.md](RESULTS-bench.md) -- the bench's 64 GB results file (DeepSeek + Coder-Next)
- [stress-ng-20min.log](stress-ng-20min.log), [csum-baseline.txt](csum-baseline.txt), [bench-event-log.txt](bench-event-log.txt)
- `qwen3-coder-next-64g/` -- mmap reruns (script, logs)
- `qwen3-coder-next-nommap-64g/` -- the clean `--no-mmap` rerun (script, log)
- DeepSeek 64 GB logs: [../deepseek-v41-flash-20261214/logs-1215-64g/](../deepseek-v41-flash-20261214/logs-1215-64g/)
