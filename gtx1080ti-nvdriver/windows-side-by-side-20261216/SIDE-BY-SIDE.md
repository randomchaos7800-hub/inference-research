# #86 side-by-side: stock 582.78 MMIO recording on the GTX 1080 Ti, and ReplayMmio

Method (Eric Hartford's idea on nvdriver/nvdriver-windows#86): run NVIDIA's own Windows driver on the real GPU, record
every BAR access it makes, and replay that transcript against our core on a mock GPU; any difference is ours to explain.

Evidence tags as in AGENTS.md: `[O]` observed stock behaviour, `[A]` static analysis, `[V]` offline tests,
`[VM]` disposable VFIO Windows VM run.

## Pre-run record (written 2026-12-16 12:14 PST, before the GPU was touched)

- Bench: cha0tikbench (i7 Coffee Lake, ASUS PRIME Z390-A, 64 GB, `intel_iommu=on iommu=pt`), QEMU 11.1.3 (openSUSE),
  trace backend `log` (text). Disk 68% used before the run.
- Card: GTX 1080 Ti GP102 `10de:1b06` rev a1 at host 02:00.0 (+ audio 02:00.1). IOMMU group 2 holds both 1080 Tis and
  both audio functions, so all four go to vfio-pci; only 02:00.0/.1 are passed to the guest. Before hand-off both
  cards were on the production host driver `nvidia_rs` (serving Qwen4 on card 1), so the host driver had initialised
  the card before the VM saw it.
- Guest: the step-1/PR-1 Windows 11 Enterprise eval 24H2 (26100) image. Throwaway dir `~/vm/win11-sbs/` on the bench:
  - `base-snap.qcow2`: btrfs reflink copy of `~/vm/win11/win11.qcow2` taken 12:09 (source mtime 2026-12-16 08:27,
    size 42775937024), read-only, so a build VM on the real base cannot corrupt the overlay's backing file;
  - `win11.qcow2`: fresh overlay on it; copies of OVMF_VARS and swtpm-state; `run.sh` copied from `~/vm/win11` with
    its one `pgrep -f` replaced by a pid-file + `/proc/<pid>/comm` check.
- Stock driver: NVIDIA 582.78 DCH WHQL, installer
  `582.78-desktop-win10-win11-64bit-international-dch-whql.exe` (SHA-256
  `b1e687cc29392de4338831fab23d66b4a331fb2ee0f4ca1e4901d38fd48e8dae`), only `Display.Driver/` extracted with 7z.
  `nv_dispi.inf` `DriverVer = 06/25/2026, 32.0.15.8278`, lists `PCI\VEN_10DE&DEV_1B06` (Section021);
  `nvlddmkm.sys` SHA-256 `ae93846067fbb17327d0fc970ce23c533922e811199830d5ac469523c9ca78a3` (same as the copy used for
  the earlier REA, `ref/ex/Display.Driver/nvlddmkm.sys`). Nothing from the package goes into any repo.
- Overlay prep without the GPU (12:10-12:12, no GPU attached) `[VM]`:
  - before staging, the driver store had only `oem13.inf` (qxldod) and `oem8.inf` (viogpudo) in class Display; no
    `nvdriver_wddm` package and no `nvlddmkm` service (`prep0-nogpu-status.txt`);
  - `pnputil /add-driver C:\src\pkg582\Display.Driver\nv_dispi.inf` -> published as `oem14.inf` (staged only);
  - AutoAdminLogon set to 1 for user `tester` in the overlay so "boot to desktop" reaches a user desktop;
  - testsigning Yes, CrashDumpEnabled 2, AutoReboot 0 (inherited from the image);
  - clean ACPI power-off; overlay snapshot `staged.qcow2` (reflink, read-only).

### Plan (script `~/vm/win11-sbs/sbs.sh`, log `~/vm/win11-sbs/host.log`)

1. `gpu.sh take` (copied from `win11-pr1/gpu.sh`, only the path and the `bench-gpu take home1 ...` reason changed):
   stop Qwen4, unbind both cards from `nvidia_rs`, `rmmod`, all four functions to vfio-pci. `trap` on EXIT always runs
   `gpu.sh restore` (unbind vfio-pci, clear overrides, `modprobe nvidia_rs`, re-probe, `nvdriver-bind-dev-nodes`),
   the CUDA smoke from the earlier runs (`smoke.py`, both cards + peer copy), a dmesg Xid/DMAR check,
   `bench-gpu free --resume`, and waits for `http://<bench-lan-ip>:8040/health`.
2. Prep boot with the GPU, BARs mmapped, no trace: let PnP / `pnputil /add-driver ... /install` bind 582.78 to the
   1080 Ti; record what is bound (INF, version, service, image hash); stop if not `nvlddmkm` with problem code 0.
   Clean power-off.
3. Three traced boots, each `-device vfio-pci,host=02:00.0,...,x-no-mmap=on`, `-msg timestamp=on`, trace events
   `vfio_region_*`, `vfio_quirk_generic_mirror_*`, `vfio_pci_read_config`, `vfio_pci_write_config`, `vfio_pci_reset*`
   to `~/vm/win11-sbs/traces/sN.trace`, host-side UTC marks in `sN.marks`:
   - s1 boot to desktop: trace on from QEMU start, off 60 s after explorer is up;
   - s2 disable then enable: trace off at boot, on at the desktop, `pnputil /disable-device`, 30 s,
     `pnputil /enable-device`, 60 s, off;
   - s3 clean shutdown: trace off at boot, on at the desktop, `shutdown /s /t 0`, until QEMU exits.
   Every step is bounded (guest up 2400 s, explorer 900 s, pnputil 300 s, power-off 300-900 s). A hang or bugcheck
   stops the run (screendump, then restore). A watchdog turns tracing off (not the VM) if the bench disk reaches 88%.

## Part A: what was built (offline, `[V]` only)

Worktree `/home/dino/work/nvdriver-windows-replay`, branch `pascal-replay-mmio` from `origin/main` `29a0472`, not pushed.

| Commit | What |
|---|---|
| `3d4aed4` | `nv-win-core` `replay` module (`ReplayMmio`, transcript parser, no_std SHA-256), `tools/vfio_trace_to_transcript.py`, tests |
| `d577f45` | transcript v2: interleaved hashed runs (`I <n>`), redaction of runs under 16 bytes, after the first real trace showed why (below) |

- `src/nvidia/src/replay/mod.rs`: `ReplayMmio<'a>` implements `MmioAccess` over a `&[Step]` (no_std, no alloc;
  `parse_transcript(text, &mut [Step])` + `count_steps`). The exact rules are in the module docs. In short:
  - writes must match offset and value in order; reads must match offset and return the recorded value;
  - the first divergence is latched as `ReplayError { step, kind, expected, actual }`, later reads return
    `0xbad07e9a`, and `finish(require_end)` reports it (prefix replay allowed with `require_end = false`);
  - **poll rule**: a poll group is a maximal run (at least 2 full periods) of consecutive BAR0 32-bit reads whose
    offset sequence is periodic with period 1..8 (longest cover wins, ties to the smaller period). Inside it the
    driver's reads must follow the offset pattern; the n-th read returns the n-th recorded value, after which reads
    return the last recorded value of that slot (up to `max_extra_poll_reads`, default 100000, then `PollOverrun`).
    The group ends at the first access that is not the next pattern read; then for every slot the driver read, the
    last value it got must equal the recorded final value (`PollOutcome` otherwise), except volatile offsets
    (default `NV_PTIMER_TIME_0/1`, 0x9400/0x9410). So the iteration count may differ from stock; the registers
    polled, their order, and the value the loop ended on may not;
  - hashed runs (`HR`/`HW`) are checked by offsets, count and SHA-256 of the little-endian values; runs with `-`
    (redacted) by offsets and count only; hashed reads return 0 (counted as `unserved_reads`);
  - `I <n>` clusters: any interleaving of the n runs, each in its own order;
  - steps on other BARs and PCI config steps are skipped (counted); a BAR0 step that isn't 32-bit is
    `UnsupportedWidth`.
- `tools/vfio_trace_to_transcript.py`: streams a QEMU `log`-backend trace (`vfio_region_read/write`,
  `vfio_quirk_generic_mirror_*` for the BAR0 0x88000 config mirror, `vfio_pci_read/write_config`) into the transcript,
  with JSON stats and optional host-side marks. Classes stored only as hashes, never values: BAR0 PRAMIN
  `0x700000-0x7fffff`, PROM `0x300000-0x3fffff`, falcon IMEMD/DMEMD ports of the GP10x falcons (PMU 0x10a000, SEC2
  0x87000, FECS 0x409000, GPCCS 0x41a000, NVDEC 0x84000, NVENC 0x1c2000/0x1c3000, display 0x627000; bases `[A]`),
  and every BAR other than BAR0 (BAR1/BAR3 VRAM apertures, BAR5, ROM BAR).
- Tests `[V]`:
  - 28 Rust tests in `src/nvidia/src/replay/tests.rs` plus 2 SHA-256 tests (FIPS 180 vectors). They cover parsing,
    exact replay, a write-value mismatch (step, offset and both values checked), offset/direction mismatch, past
    end/incomplete, skipped foreign steps, odd width, poll with more reads than stock (passes), poll where the
    driver gives up early (`PollOutcome`), fewer reads of an unchanged value (passes), poll overrun, a period-2 poll
    with PTIMER (passes only because PTIMER is volatile), a register-pattern change in a poll, PRAMIN hash
    match/mismatch/short run, a falcon port run, hashed reads, an interleaved PROM->IMEMD copy in two orders, a wrong
    word (`PayloadHash` on the IMEMD run), a wrong PROM offset, a redacted run, a mixed-BAR cluster, and the converter
    fixture replayed end to end;
  - 8 Python tests: `python3 tests/replay/test_vfio_trace_to_transcript.py`. They check the fixture output byte for
    byte, that no payload value appears in it, the hash definition, run breaks, PROM/port/other-BAR hashing, the
    word-by-word copy becoming two 64-word runs, redaction, and pid/width parsing. They are not wired into
    `validate_all.ps1`, which has a fixed 6-gate list.
- Host gate (cha0tikhome, rustc 1.100): `cargo fmt --all -- --check` OK, `cargo clippy --workspace --all-targets --
  -D warnings` clean, `cargo test --workspace` 8 + 139 passed. `validate_all.ps1` (`.sys` build + PE gate) was not run
  for this branch: it needs the Windows build VM. The replay module is not referenced by `kernel-wddm`.

## Part B: recording procedure as run (2026-12-16, all times PST)

The script and logs are copied to `sbs-captures/bench-logs/` (`sbs.sh`, `gpu.sh`, `run.sh`, `host.log`, status files).

### Attempt 1: KVM + `x-no-mmap=on`, stopped by an emulation failure (12:14-12:22)
- 12:14:03 `bench-gpu take home1 ...`; `gpu.sh take`: Qwen4 stopped, `nvidia_rs` unbound and `rmmod`ed (rc 0),
  all four functions on vfio-pci at 12:14:13.
- Prep boot (KVM, BARs mmapped, no trace): PnP had already bound the staged 582.78 at device arrival, so the
  explicit `pnputil /install` branch was not needed. Status `[VM]`: `PCI\VEN_10DE&DEV_1B06&SUBSYS_63933842&REV_A1`
  Status OK, problem 0, `oem14.inf` Section021, DriverVersion 32.0.15.8278, provider NVIDIA, service `nvlddmkm`
  Running, image `...\nv_dispi.inf_amd64_58519edca6172ba9\nvlddmkm.sys` size 110691560, FileVersion 32.0.15.8278,
  SHA-256 `AE938460...C9CA78A3` (= the package file). Clean power-off in 10 s.
- s1 boot under KVM with `x-no-mmap=on`. Two problems:
  1. the trace went to QEMU's stderr (`run.log`), because QEMU takes `file=` from the **last** `-trace` option and
     I had put it on the first;
  2. at 12:16:22 (54 s in) QEMU stopped the VM with `KVM internal error. Suberror: 1 ... emulation failure`. The
     faulting instruction bytes are `f2 0f 11 47 5c` (`movsd [rdi+0x5c], xmm0`), a kernel-mode SSE store at
     `RIP fffff8021c712406`, right after a run of 4-byte writes to BAR3. With `x-no-mmap` every BAR access goes
     through KVM's instruction emulator, and it cannot emulate this SSE move. This is a limit of the recording
     method, not a stock-driver bugcheck. Dump: `attempt1-kvm/kvm-internal-error.txt`.
- Per the stop rule, I collected evidence (screendump, the 3,235,291 trace lines up to the failure), stopped the
  script and let the trap restore: 12:22 both cards back on `nvidia_rs` (build-id `3cc7b59e...725b`), CUDA smoke
  PASS on both cards plus peer copy (6.26 GB/s, byte-exact), `bench-gpu free --resume`, Qwen4 health `ok` /
  `loaded: true`, no Xid/DMAR lines in dmesg.

### Attempt 2: TCG for the traced boots (12:23-13:15), the recording used below
Changes:
- traced boots use `ACCEL=tcg` (`-accel tcg,thread=multi -cpu max`, 4 vCPU, 8 GB). TCG executes every instruction
  itself, so SSE stores to a trapped BAR become ordinary (8-byte) MMIO accesses;
- `file=` moved to the last `-trace` option (checked on `-M none` first);
- `waitup` fails fast if `info status` shows the VM paused;
- the overlay was reverted to `staged.qcow2` and `OVMF_VARS.staged`, so s1 is again the first boot after a clean
  prep power-off.

Prep stayed on KVM with mmapped BARs. Sequence:
- 12:23:52 `bench-gpu take home1` (same reason; `GPU_OWNER` 12:23:52), all four functions on vfio-pci by 12:24:01. Prep boot 12:24:01-12:25:10: same binding as above, clean
  power-off.
- **s1 boot to desktop** 12:25:15-12:41:19: trace on from QEMU start. sshd answered after 677 s, explorer 22 s
  later, then 60 s settle. Status `[VM]`: 1080 Ti OK, problem 0, nvlddmkm 32.0.15.8278; Win32_VideoController lists
  "NVIDIA GeForce GTX 1080 Ti OK 0 32.0.15.8278" next to the Basic Display Adapter (`-vga std`); no new
  bugcheck/41/6008/TDR (4101) events; no nvlddmkm events. Trace off, untraced power-off in 44 s.
- **s2 disable then enable** 12:42:07-13:02:14: untraced boot (sshd 487 s), trace on at 12:54:07-10 (the first
  event is about 3 s before the `trace-on` mark: the four `trace-event` commands take that long).
  - `pnputil /disable-device "PCI\VEN_10DE&DEV_1B06&SUBSYS_63933842&REV_A1\4&123FE57D&0&0028"` -> "Device disabled
    successfully" (rc 0, 19 s). Status: problem code 22, nvlddmkm Stopped.
  - `pnputil /enable-device` -> "Device enabled successfully" (rc 0, 46 s). Status after 60 s: OK, problem 0.
  - Trace off 13:00:51, power-off 84 s.
- **s3 clean shutdown** 13:02:19-13:14:28: untraced boot (sshd 397 s). The pre-shutdown status script hit its
  180 s timeout (rc 124), but the part it wrote shows the 1080 Ti OK, problem 0, nvlddmkm Running. Trace on
  13:13:36, `shutdown /s /t 0` at 13:13:41, QEMU exited at 13:14:28 (47 s).
- 13:14:28 restore: unbind vfio-pci, `modprobe nvidia_rs` (build-id `3cc7b59e...725b`), CUDA smoke PASS on both
  cards plus peer copy (6.27 GB/s, byte-exact), no Xid/DMAR/vfio lines in dmesg, `bench-gpu free --resume`
  (GPU_OWNER back to "serving qwen4"), Qwen4 health `ok` / `loaded: true` at 13:14:59. Bench disk 68% throughout
  (the watchdog never fired). The bench was not rebooted and no GPU was sysfs-reset; the resets were only vfio's own,
  at each QEMU open, as in the earlier VFIO runs.

## Stock driver recorded

NVIDIA 582.78 DCH WHQL, `nv_dispi.inf` DriverVer 06/25/2026 32.0.15.8278 (published `oem14.inf`, Section021,
match `pci\ven_10de&dev_1b06`), `nvlddmkm.sys` 110,691,560 bytes, FileVersion 32.0.15.8278, SHA-256
`ae93846067fbb17327d0fc970ce23c533922e811199830d5ac469523c9ca78a3`. Bound to GTX 1080 Ti
`PCI\VEN_10DE&DEV_1B06&SUBSYS_63933842&REV_A1` (subsystem 3842:6393, EVGA vendor ID). No nvdriver_wddm package was ever in the driver
store of this overlay.

## Transcript stats `[VM]` (converter v2, `--device 0000:02:00.0`, min-hash-bytes 16)

| | s1 boot to desktop | s2 disable/enable | s3 shutdown |
|---|---|---|---|
| raw trace (bench) | 1,334,456,570 B, 15,355,324 lines | 785,558,365 B, 9,038,319 lines | 50,936,983 B, 585,287 lines |
| trace SHA-256 | `64c7ad566c990b6b...` | `0e90f0f2a30bab3c...` | `4e9cde161959df79...` |
| transcript | 13,283,862 B, 560,809 steps | 7,744,844 B, 320,887 steps | 1,163,394 B, 49,182 steps |
| GPU accesses R / W | 372,410 / 14,974,642 | 144,297 / 8,890,251 | 25,977 / 558,856 |
| by BAR (0 / 1 / 3) | 687,097 / 2,965,488 / 11,694,467 | 393,952 / 2,550,867 / 6,089,729 | 43,543 / 1,946 / 539,344 |
| widths 1/2/4/8 | 12.16M / 1,137 / 985,330 / 2.20M | 7.17M / 543 / 652,549 / 1.21M | 398,635 / 18 / 51,826 / 134,354 |
| distinct BAR0 register offsets (plain) | 3,915 | 3,901 | 512 |
| hashed runs / bytes | 48,955 / 31.7 MB | 31,801 / 18.3 MB | 5,636 / 1.5 MB |
| of which redacted (<16 B) | 28,962 runs / 163,361 B | 17,649 / 109,718 B | 4,131 / 24,656 B |
| interleave clusters | 5,652 | 4,821 | 115 |
| config mirror (0x88000) / config | 780 / 4,715 | 471 / 3,524 | 53 / 230 |

Hashed bytes by class (all hash-only): s1 BAR3 W 23.6 MB, BAR1 W 7.0 MB, PRAMIN W 201,496 B (14 runs), PROM R
468,698 B, falcon-port W 71,692 B. The two largest PRAMIN runs (0x700000, 16,384 words each) hash to
SHA-256(64 KiB of zeros), so they are zero-fills `[O]`. Full per-class numbers are in `sN.stats.json`. Per-mark
segments are in `sN.phases.json` (made by `tools/phase_stats.py` on the bench, not in the repo).

### s1 phases (from trace timestamps; the boundary marks were added after the run from gaps in the trace)
- 20:25:19.83-20:25:20.40 UTC: **26,167 BAR0 accesses by firmware**, before BdsDxe starts Windows Boot Manager.
  This is OVMF running the 1080 Ti's GOP option ROM. ROM BAR reads are not in the trace (QEMU serves the ROM from
  its own copy). It reads PROM byte-wise, does a VBIOS devinit-like sequence, and loads PMU IMEM by copying
  256-byte blocks PROM -> `0x10a184` (116 IMEMD runs, all in this phase). So **the card nvlddmkm sees in this VM has
  been POSTed by the GOP**, which explains PR-1's in-VM `posted=yes` (its pre-run expectation was `posted=no`).
  Plain transcript steps: 3,997 R / 184 W, 74 distinct offsets.
- From 20:25:59.84 UTC: Windows-side traffic (attributed to nvlddmkm by timing; nothing else in the guest drives
  this BAR). 399,684 plain BAR0 steps up to sshd-up, 3,889 distinct offsets.

**First 50 distinct BAR0 register offsets, s1 Windows phase** (same list, same order, as s2 `enable`):
`0xa00 0x4 0x0 0x1070 0x88084 0x88008 0x8802c 0x88000 0x8 0x1373a0 0x21c04 0x610018 0x612018 0x612004 0x620038
0x620838 0x621038 0x627400 0x1078 0x21434 0xd96c 0xd9bc 0xda0c 0xda5c 0xdaac 0xdafc 0xdb4c 0x10ac08 0x15f8 0x140
0x88080 0x1580 0x619480 0x22408 0xe208 0x88004 0x200 0x1100 0x1140 0x122310 0x12232c 0x9410 0x9400 0x619488
0xd7d0 0xdb00 0xdb50 0xd970 0xd9c0 0xda10`

First 50 in the firmware (GOP) phase: `0x88050 0x200 0xd034 0xd054 0xd094 0xd0b4 0xd0d4 0xd0f4 0xd114 0xd134
0x2240c 0x610490 0x1370a0 0x137190 0x13717c 0x1594 0x9410 0x9400 0x1598 0x1584 0x10a100 0x10a3c0 0x10a10c 0x10a180
0x10a188 0x10a1c0 0x10a040 0x10a104 0x1580 0x6194e8 0x61006c 0x6101d0 0x610750 0x22438 0x90020c 0x90420c 0x90820c
0x90c20c 0x91020c 0x91420c 0x22450 0x12006c 0x610754 0x610758 0x610340 0x619e08 0x619e18 0x619e28 0x619e38 0xd648`

s2 `disable` first offsets: `0x180 0x160 0x0 0x100 0x9100 0x104 0x10450c 0x104510 0x9410 0x9400 0x9420 0x20460
0x2630 0x8000bc 0x8000c4 0x70000 0x2270 0x2274 0x100c80 0x100cb8 ...`. s3 `shutdown` first offsets: `0x180 0x160
0x100 0x9100 0x104 0x0 0x9410 0x9400 0x9420 0x20460 0x10450c 0x104510 0x400120 0x10458c 0x104590 0x2630 ...`
(lists of 50 in `sN.phases.json`).

### Observations `[O]` worth acting on
- Repeatability: s1's Windows boot path and s2's re-enable path are identical for the first 463 plain BAR0 steps
  (op, offset and value) and for 3,493 steps by op and offset. The first difference is a read value:
  `PMC_ENABLE 0x200` reads `0x40002121` at boot but `0x40003121` at re-enable (bit 12 left set after the disable).
  The writes that follow are identical (`0x40002021`, then `0x40003121`). This is the kind of state difference
  the replay rule turns into a precise error.
- While the device is disabled (s2, `disabled-settled` to `enable`) there is **no BAR0 traffic at all**.
- Shutdown ends with a PMU boot, not a halt. After a PMU falcon reset (`0x10a10c`), the stock driver loads 84 B
  of DMEM (`0x10a1c4`, 21 words) and 512 B of IMEM (`0x10a180 = 0x100fe00`, tags `0x100`/`0x101`), writes BOOTVEC
  `0x10a104 = 0x10000`, then CPUCTL `0x10a100 = 0x12` (start), and does no further BAR0 access. What that program
  does is not known from this trace (interpretation left open; relevant to STEP3-PLAN §1.9 teardown).
- `0x87100` (SEC2 CPUCTL) is polled 1,135 times in one run during boot; PTIMER is read as TIME_1/TIME_0/TIME_1.
- 514 BAR0 accesses are 8 bytes wide (reads at `0x640000`/`0x640008`, display-side), in both s1 and s2 `enable`.

## Caveats (read before using these transcripts)
1. **TCG, not KVM.** The traced boots ran under TCG because KVM cannot emulate SSE stores to trapped BARs. The
   guest CPU is far slower than real while the GPU runs at real speed: boot to sshd took 397-677 s against about
   20 s on KVM. Every count of a wait loop (PTIMER, falcon status, SEC2 CPUCTL) is therefore lower than on real
   hardware or KVM, and timeouts in the stock driver may take different branches. The replay poll rule (register
   pattern + final value, count free) is built for this, but **any non-poll path that depends on elapsed time can
   differ**. `-cpu max` (TCG) also differs from `-cpu host` (KVM prep boot).
2. **x-no-mmap changes timing as well**: every BAR access is a QEMU exit and a `pread`/`pwrite` on the vfio fd, plus
   a trace line. Posted writes become synchronous. Ordering is preserved per device as QEMU saw it.
3. **Multi-vCPU ordering**: 4 vCPUs, and the transcript is one global order (ISR/DPC/worker threads interleaved).
   Our replay is single-threaded order. Interrupt-handler traffic (`0x100`, `0x160`/`0x180`, `0x9100`) is
   interleaved with init sequences, and a replay of one code path needs that traffic filtered or modelled.
4. **Warm card.** Before the take, the host driver `nvidia_rs` had initialised both cards (Qwen4 on card 1). Then, in
   attempt 2, the untraced prep boot ran stock 582.78 on the card, and every QEMU start reset the device through
   vfio. On top of that, in this VM **OVMF's GOP POSTs the card before Windows** (above). So s1 is not a cold-card
   bring-up, and stock's Windows path never had to devinit. A cold-POST capture would need the ROM BAR disabled
   (`rombar=0`) or a different firmware path, which is a separate run.
5. **DMA in system memory is not covered**: only BAR traffic is traced. Pushbuffers, instance blocks or ucode the
   GPU fetches from guest RAM are invisible. Most of the payload in these traces goes through BAR3 (11.7M accesses
   in s1) and BAR1, which we hash but `ReplayMmio` cannot replay (no BAR1/BAR3 trait yet).
6. **Hashed reads cannot be served**: PROM (VBIOS), PRAMIN, falcon DMEMD and BAR1/BAR3 reads return 0 in replay.
   A driver that reads the VBIOS or falcon DMEM messages needs a side channel (for example the user's own VBIOS
   loaded at test time, the way firmware is loaded at runtime) before replay can go past those reads.
7. **Redaction**: 163 KB (s1) of short payload runs carry no hash, only offsets and count. They include single
   PRAMIN words (for example `0x709200`-`0x709208`, meaning not established), whose values are not checked. Raising
   coverage means a keyed hash (HMAC with a key kept off-repo) or deciding per class.
8. **Clean-room status of the transcripts**: plain register writes include the stock driver's register
   programming (for example GR/netlist register lists), which some will consider derived from NVIDIA data.
   Transcripts are not in any repo. Whether `captures/` may carry them is a call for the maintainers and Eric. The
   **raw traces contain actual VBIOS and ucode bytes** and must never leave the bench.
9. **Config mirror reads** (`0x88000+`) are served by QEMU's NVIDIA quirk from emulated config space, not by the
   card (marked `# cfg-mirror` in the transcript). The 0x1800 mirror is absent (no `x-vga`).
10. **Marks**: host-side marks are taken after the guest command returns, and `trace-on` is about 3 s after the
    first traced event. The firmware/Windows boundary marks in s1 were added after the run from trace-timestamp
    gaps (`s1.marks.host` holds the originals).
11. **8-byte BAR0 accesses** (514 per Windows start) are `UnsupportedWidth` in `ReplayMmio`. Until `MmioAccess`
    has `read64`/`write64`, those steps stop a replay.
12. Not run: `validate_all.ps1` (Windows build VM) on `pascal-replay-mmio`; any replay of our Pascal core against
    these transcripts; KDNET (none attached). Firmware-phase PROM reads are 1-byte (`UnsupportedWidth`).

## Replaying our Pascal core against these: what is needed next
1. **Pick the code path and cut the transcript to it.** Use the s1 `windows-first-bar0` segment, or the s2
   `enable` segment (cleaner: no boot noise). Write a filter that keeps the single-thread init path and drops
   ISR-pattern accesses (`0x100`, `0x160`/`0x180`, `0x9100`, `0x104`) into a separate expected set, or extend
   `ReplayMmio` with an "unordered background" register set.
2. **Extend the trait surface**: `read64`/`write64` for the 0x640000 accesses, and a `Bar1/Bar3` access trait so the
   BAR3 instance-memory writes (most of the traffic) can be replayed and hash-checked.
3. **Serve hashed reads from user-supplied data at test time**: the user's own VBIOS dump for PROM reads, and the
   staged firmware (`stage_pascal_firmware.py` output) for comparing the hash of IMEM/DMEM uploads. A test can then
   check that our upload of a given ucode equals stock's by hash, with no bytes in the repo.
4. **Decide the warm/cold question**: our StartDevice will meet a GOP-POSTed card in this VM. Decide whether PR-1/2
   target that state (it matches these transcripts) and capture a `rombar=0` cold run separately.
5. **Self-replay harness on real data** (done ad hoc, scratch only): the full s1 transcript parses (560,809 steps)
   and a perfect-driver replay of the Windows segment goes through 5 poll groups cleanly before reaching the
   first interleave cluster, which the ad hoc harness doesn't drive. The first BAR0 hashed write in the Windows
   segment is at step 4,672 (the 64 KiB zero-fill), so a core-vs-transcript test of the first ~4.6k steps needs
   only plain-register support plus the background filter.
6. **Repeat on KVM if a newer kernel's emulator accepts `movsd` to MMIO**, or try `-cpu host,-sse...` style
   masking (it may change stock's code paths), to get closer timing. Until then, treat counts and timing-dependent
   branches as TCG-specific.
7. Before any of this goes to a PR: run `validate_all.ps1` in the build VM, wire the Python tests into the gate if
   the maintainers want them, and get the transcript-in-repo question answered (caveat 8).

## Paths
- Branch/worktree: `/home/dino/work/nvdriver-windows-replay` (`pascal-replay-mmio`, commits `3d4aed4`, `d577f45`,
  base `29a0472`; not pushed).
- Raw traces (bench only, contain NVIDIA bytes): `cha0tikbench:~/vm/win11-sbs/traces/s1.trace`, `s2.trace`,
  `s3.trace`; attempt 1 partial `cha0tikbench:~/vm/win11-sbs/attempt1-kvm/s1-kvm.trace` (280,540,267 B, SHA-256
  `1615d30d...`) and `run.log.attempt1`.
- Transcripts, stats, marks, phases (hash-only; bench `~/vm/win11-sbs/traces/` and home
  `/home/dino/work/nvdriver-windows-pascal/sbs-captures/`; that dir is excluded from the home git repo):
  `s1.transcript` (SHA-256 `ef0380e6...`), `s2.transcript` (`b660961e...`), `s3.transcript` (`39bffb47...`),
  `sN.stats.json`, `sN.phases.json`, `sN.marks`, `sN.trace.sha256`, `attempt1-kvm/s1-kvm.transcript`.
- Bench VM dir: `cha0tikbench:~/vm/win11-sbs/`. It holds `base-snap.qcow2` (a reflink of the 08:27 base, extents
  shared), `staged.qcow2` (driver staged, before the GPU), `win11.qcow2` (after the three scenarios, 582.78
  installed), `OVMF_VARS.staged`, `pkg582/`, the scripts, and screendumps `s1-desktop.ppm` and
  `attempt1-kvm/screen.ppm`. 61 GB apparent size. Nothing was deleted.
- Bench helper copies: `~/vm/win11-sbs/tools/vfio_trace_to_transcript.py` (= branch head), `tools/phase_stats.py`.
