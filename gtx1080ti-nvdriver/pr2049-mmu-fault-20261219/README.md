# PR #2049 Pascal MMU Fault Reporting on 2x GTX 1080 Ti (2026-12-19)

**Question:** Does [nvdriver PR #2049](https://github.com/nvdriver/nvdriver/pull/2049) (`@AILIFE4798`, `e89ecfd46` — Pascal MMU fault capture + Xid 31 RC reporting + disabling unserviced replayable-fault channel bits) turn an unmapped GPU memory fault on real GP102 silicon into a prompt `Xid 31` + `CUDA_ERROR_ILLEGAL_ADDRESS` (`700`) instead of a hang, without breaking normal CUDA or peer-to-peer?

**Answer (short):** **Yes.** On real 2x GTX 1080 Ti (`GP102`, `10de:1b06`, Linux `7.3.6-2-default`, CUDA `12.9`), an explicit `sm_61` PTX store to unmapped VA `0xdead0000` on card 1 returned `CUDA_ERROR_ILLEGAL_ADDRESS` (`sync_rc=700`) in **0.439 s** (no hang), latched the exact faulting VA in `NV_PFIFO_INTR_MMU_FAULT_*` (`0x2800..0x280c`), and emitted `NVRM: Xid (PCI:0000:02:00.0): 31 ... ExDetail 0xdead0000 ... notified=8`. Multi-GPU isolation also held: after card 0 faulted, card 1 kept passing valid CUDA control stores (`0.080 s` / `0.116 s`). Two operational observations are documented honestly below: (1) our harness set a `180 s` timeout on `managed 192 200` (which needs ~`277 s` on this rig), killing it mid-flight and triggering a second real `Xid 31` (`0x7fd63e000000`) rather than letting `managed` finish; (2) after `Xid 31`, `GV100 IRQ storm quarantine (stuck_mask=0x1000 ... pmc0=0x40001000)` and repeated `Xid 48` (`PGRAPH fatal exception without valid FECS_CURRENT_CTX`) fired until reboot, consistent with GR reset being a separate follow-up PR.

## Build & Provenance

- **Base stack:** `restack2/G` (`af1cdd078`, `#545` -> `#476` -> `#483` -> `#530` -> `#1655` on `master` `16895dc2c`)
- **PR #2049 head tested:** `e89ecfd46` (7 commits `072b7d2e2..e89ecfd46`, net diff applied onto `restack2/G`, combining `capture_mmu_faults` and `checked_pri_status` in `src/nvidia/kernel/rmapi_engine.rs`)
- **Built `nvidia_rs.ko` sha256:** `b9dbab1b4db4d6fa6d792c12c37c769bbc2022c69a22b1a5b06e38604e8647ec`
- **Offline gates before load:**
  - `cargo test -p nv-rs-core channel_without_serviced_replayable_faults_has_no_fault_replay_bits` -> **PASS**
  - `python3 -m unittest tests/offline/test_rmapi_rc_merge.py` -> **PASS**
  - `tools/check_kernel_module.py` -> **`passed: true`** (`largest_stack: 1016`, `ibt_gate_enforced: true`, `rust_object_calls_to_memcpy_memset_memmove: []`)
- **Hardware:** 2x NVIDIA GeForce GTX 1080 Ti (`0000:01:00.0` and `0000:02:00.0`), PCIe 3.0 x8/x8, open-source `nvidia_rs` kernel driver, CUDA `12.9`

## Live Results

| Test | Card | Result | Key Evidence |
| --- | --- | --- | --- |
| Module load + `nvidia-smi` | 0 & 1 | **PASS** | Both GPUs up (`48 C` / `43 C`, `250 W` cap), `rmmod` of prior module clean (`rc=0`) |
| PyTorch `2.6.0+cu126` matmul | 0 & 1 | **PASS** | `card0 rel_err=7.87e-07`, `card1 rel_err=7.52e-07` |
| P2P `0->1` / `1->0` 256 MiB x5 | 0 & 1 | **PASS** | `1.54 GB/s`, `byte_exact=True` (`SMOKE PASS`) |
| Valid `sm_61` PTX store (`control`) | 1 | **PASS** | `CONTROL dev=1 val=0x13572468 ok=True dt=0.116s` (and `0.080s` after card 0 faulted) |
| Explicit unmapped store (`0xdead0000`) | 1 | **PASS (Xid 31 + rc=700)** | `FAULT dev=1 addr=0xdead0000 launch_rc=0 sync_rc=700 dt=0.439s`; exact `Xid 31` with `ExDetail 0xdead0000` |
| `managed 192 200` (harness timeout `180 s`) | 0 | **INCONCLUSIVE (harness killed at 180 s)** | Normally takes `277.2 s` on this rig; `SIGKILL` (`rc=137`) at 180 s triggered mid-flight MMU fault at `0x7fd63e000000`, which `#2049` reported cleanly as `Xid 31` |
| Post-fault new context on faulted card | 0 | **Expected `999` (no GR reset yet)** | `cuCtxCreate_v2=999` until reboot; card 1 remained unaffected |

## Exact Hardware MMU Fault Captures

### 1. Card 1 (`0000:02:00.0`) — Explicit PTX Store to `0xdead0000` (`18:37:33–34`)

```text
00002100 = 10000000   (PFIFO MMU fault pending)
0000259c = 00000001   (MMU fault unit 0 active)
00002800 = 002b789a   (NV_PFIFO_INTR_MMU_FAULT_INST)
00002804 = dead0000   (NV_PFIFO_INTR_MMU_FAULT_LO)
00002808 = 00000000   (NV_PFIFO_INTR_MMU_FAULT_HI)
0000280c = 02010100   (NV_PFIFO_INTR_MMU_FAULT_INFO)

NVRM: Xid (PCI:0000:02:00.0): 31, Channel 00000000, TSG 0, ExDetail 0xdead0000 warp_esr=0x2010100 (inst=0x2b789a000 notified=8 gr_st=0x81 ctx=0x2b789a eng=0x9000d000)
```

Userspace (`cuda_fault_2049.py fault 1 0xdead0000`):
```text
FAULT dev=1 addr=0xdead0000 launch_rc=0 sync_rc=700 dt=0.439s
```

### 2. Card 0 (`0000:01:00.0`) — Mid-Flight `SIGKILL` of `managed 192 200` (`18:36:30–31`)

```text
00002100 = 10000000
0000259c = 00000001
00002800 = 002b7890
00002804 = 3e000000
00002808 = 00007fd6
0000280c = 00020402

NVRM: Xid (PCI:0000:01:00.0): 31, Channel 00000000, TSG 0, ExDetail 0x7fd63e000000 warp_esr=0x20402 (inst=0x2b7890000 notified=8 gr_st=0x81 ctx=0x2b7890 eng=0x9000d000)
```

### 3. Follow-On Post-Fault Observations (Expected Until Separate GR Reset PR)

On both cards, immediately after `Xid 31` was emitted and userspace notified:
- `nvidia_rs: GV100 IRQ storm quarantine (PCI:0000:0X:00.0): stuck_mask=0x1000 active_mask=0x100 err=0x0 pmc0=0x40001000`
- Repeated `NVRM: Xid (PCI:0000:0X:00.0): 48, PGRAPH fatal exception without valid FECS_CURRENT_CTX (ex=0x1000000 detail=0x5040/0x20005040 warp_esr=0x1300/0x1100)` (`182` callbacks suppressed on card 0; `118` + `56` suppressed on card 1).
- Subsequent `cuCtxCreate_v2` on the faulted card returned `999` (`CUDA_ERROR_UNKNOWN`), while the other card stayed fully operational.

## Bench Restore

- Planned reboot logged before rebooting (`18:39` PST).
- Production `nvidia_rs`, `bench-fan-auto.timer`, and Qwen4 (`llama-qwen4.service`, Strata) resumed cleanly and verified live (`/health` OK + live completion verified at `18:41:26` PST).
- Total production Qwen4 downtime: **8 min 36 s** (`18:32:50`–`18:41:26` PST).

## Files

- [`logs/cuda_fault_2049.py`](logs/cuda_fault_2049.py) — minimal `sm_61` PTX control + unmapped-address fault reproducer
- [`logs/run-2049.sh`](logs/run-2049.sh) — test harness run on `cha0tikbench`
- [`logs/run-2049.log`](logs/run-2049.log) — complete stdout/stderr of steps 1–9
- [`logs/full-kernel-2049.log`](logs/full-kernel-2049.log) — complete `journalctl -k` capture covering module load, both faults (`0x7fd63e000000` and `0xdead0000`), and post-fault PGRAPH state
