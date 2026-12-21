# nvdriver #1754 GP102 (`cuda_rc_recovery_parity`) bare-metal repro with #2049 landed (2026-12-20)

- **Host:** `cha0tikbench`, Linux `7.3.6-2-default`, NVIDIA `580.178.04` userspace
- **GPU:** GeForce GTX 1080 Ti (`10de:1b06`, rev a1, BDF `0000:01:00.0`, VBIOS `86.02.39.00.90`)
- **Tree:** `#545` stack `restack3/G` (`b58fd1a2b`, rebased onto `master` `82d71d49b`, which includes `#2049`)
- **Module params:** `runtime_engines=1 pci_target=* driver_version=580.178.04 gp10x_fan_pmu=1 gp10x_mclk_p0=3 gp10x_boost3=1` (warm load after production POST)

## Result
- **No `watchdog_timeout`:** `#2049` caught the MMU fault immediately (`Xid 31`, `ExDetail 0xdeadbe0000`, `warp_esr=0x2010100`) and returned `fault_sync_rc=700`, `destroy_ctx1_rc=0`, `same_proc_create_rc=700`.
- **Fresh-process recovery still fails (`999`):** `child cuCtxCreate failed: 999`, `fresh_proc_ok=false`, `phase3_ok=false`; subsequent PyTorch context fails (`CUDA-capable device(s) is/are busy or unavailable`).
- **Kernel log:** `GV100 IRQ storm quarantine` (`stuck_mask=0x1000`, `pmc0=0x40001000`), repeated `Xid 48` (`PGRAPH fatal exception without valid FECS_CURRENT_CTX`, `ex=0x1000000 detail=0x20005040 warp_esr=0x1100`), runlist timeouts `4c4700de 0/5/6` + `4c4700df 00100008`/`00100000`.
- **Unload:** `unbind 0000:01:00.0` logged `4c4700e2 0000000d`, `runtime worker teardown failed (-5); GPU session quarantined`, `GP107 retirement failed, reboot required before reuse or unload`; `rmmod` failed with `rc=1` (refcount 2). Planned reboot executed to restore Qwen4 production.

## Files
- `summary.log` — test harness transcript
- `parity.out` / `parity.err` — raw `cuda_rc_recovery_parity` JSON & launcher output
- `dmesg-full.log` / `dmesg-run.log` / `dmesg-unload.log` — full kernel logs
