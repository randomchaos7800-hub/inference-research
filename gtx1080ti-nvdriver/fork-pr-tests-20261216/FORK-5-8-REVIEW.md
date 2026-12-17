# Review: randomchaos7800-hub/nvdriver PRs #5, #6, #7, #8 (all on `gp102-on-332` = #545 head `fd1cabd45`)

Date: 2026-12-16, 14:40 to 15:05 PT. **Drafts only. Nothing has been posted.** Dino approves first.

Legend: **V** = verified (read the code at the head, ran it, or saw it on our cards). **S** = suspected (a hypothesis or an unverified claim).

## Heads reviewed

| PR | Author | Head | Note |
|---|---|---|---|
| #5 | her2604d | `8dc7d2eff` | 1 commit on `fd1cabd45` |
| #6 | her2604d | `ca53f1e20` | **The brief said `33b76950`.** `ca53f1e2` came at 17:14Z and is comment-only against `33b76950` (bits 6:5 → 2:1 wording, after greg's note). I checked that the code is the same as `33b76950`, which greg ran on the P40. |
| #7 | her2604d | `52ae34d3d` | 1 commit on `fd1cabd45` |
| #8 | forkymcforkface | `9e001d669` | 1 commit on `fd1cabd45`, `tests/p4/` only |

- I read every thread in full, including our review comment 7774020628. Saved copies are in `fork-5-8-logs/threads/`.
- CodeRabbit skipped all four PRs: the base isn't the default branch. AGENTS.md §3 requires an automated review on the latest head before merge, so none of these can merge yet.
- #6 is waiting on us to approve its Build gate run (actions run 49856825464, `action_required`). I didn't approve it; that's Dino's click.

## Host gate (all 6 trees: base, #5, #6, #7, #8, combined)

Commands:
- `cargo fmt --all -- --check`
- `cargo clippy --workspace --all-targets -- -D warnings`
- `cargo test --workspace`
- `make modules` for 7.3.6-2-default (KS = `~/work/kbuild/validation-sysroot/usr/src/linux-7.3.6-2`)
- `check_kernel_module.py`, `audit-codegen`, `check_native_codegen.py`
- `test_gate_cases.py` (IBT=1), `test_kernel_archive.py`

**All 9 steps passed on all 6 trees.**

| tree | head | cargo tests passed / failed / ignored |
|---|---|---|
| base | fd1cabd45 | 2805 / 0 / 175 |
| #5 | 8dc7d2eff | 2810 / 0 / 176 |
| #6 | ca53f1e20 | 2805 / 0 / 175 |
| #7 | 52ae34d3d | 2807 / 0 / 175 |
| #8 | 9e001d669 | 2805 / 0 / 175 |
| combined | 6e1d261c9 (local) | 2812 / 0 / 176 |

- Logs are in `fork-5-8-logs/gate/`. The `ko …` line at the end of each `.result` file is a bug in my script's `find` and should be ignored; the real hashes are below.
- Not run: `tools/validate_all.sh`, because its `live` step insmods on home. QEMU EDU guest tests were not run either.

**Combined tree.** #5 does not merge cleanly on top of #6 + #7.
- There are conflicts in `gp107_firmware.rs` (`prepare_runtime_clock`) and `gp107_pmu.rs` (`from_board_rom`/`from_prom`/`from_image`).
- Both #5 and #7 add their own `BoardGroups::from_image`.
- I resolved it locally: #5's `from_image(image, fuses, gp106)`, `from_prom` given a `gp106` argument, the #7 fallback kept, and the #5 1c09 check after it. The diff is `fork-5-8-logs/combo-merge-resolution.diff`.
- **This resolution is ours, not her2604d's.** Her "combined stack" was never published as a branch.

## Bench (2x GTX 1080 Ti, cha0tikbench, kernel 7.3.6-2-default)

### Procedure

Copied from `~/candidate-20261214b/cand2-ab.sh` and `~/candidate-20261214/lib.sh`, and laid out like `~/test-1580/run1580-v3.sh`.
- Script: `fork-5-8-logs/fork58.sh`; log: `bench/run.log`; summary: `bench/summary.tsv`.
- One `bench-gpu take`, with an EXIT trap that runs `restore_prod` and then `bench-gpu free --resume`.
- Taint and D-state gate before every GPU touch and every unload.
- `timeout -k 5 120` on every CUDA opener.
- No sysfs reset, no reboot, no `pkill -f` or `pgrep -f`.

**Params:** `runtime_engines=1 pci_target=* driver_version=580.178.04`.
- Dropped `gp10x_fan_pmu`, `gp10x_mclk_p0`, `gp10x_boost3` and `gp102_cold_post`. None of them is a parameter of fd1cabd45-based builds (checked with `modinfo -p`).
- The cards were warm-POSTed by production.

**Modules** (built on home, vermagic `7.3.6-2-default SMP preempt mod_unload modversions`):

| module | sha256 | build-id |
|---|---|---|
| base fd1cabd45 | `537599f4…ceec5` | `4201b11a732ec2cbb9c387ff090a0184929f30f9` |
| #6 ca53f1e2 | `558535d0…f2195` | `6aa4ca45baafa6ff81fe11a1aa4cae34dec6a834` |
| combined 6e1d261c9 | `c05287c2…eb62c` | `5584dda645a81172d04f784a5e4d65e7dc8b05ea` |
| #6 + notes-only diagnostic | `07ba5334…d87b` | `ba85251b7edea9389a6fd3bd8704132a7ff5d8e7` |

**Order:** production smoke → base1 → #6a → base2 → #6b → #6c → combo1 → combo2 → base3 → production (14:51–14:59 PT). Each cycle was load → `smoke.py` (matmul on both cards plus a 256 MiB peer copy) → unload.

The diagnostic session followed at 15:00–15:02 PT: diag1 → production.

### Results

| cycle | module | load rc | CUDA devices | smoke | peer copy 0→1 | ACR load (SEC2, `4c470032`) | ACR unload (`4c470033`) | unload | unload time | kernel log |
|---|---|---|---|---|---|---|---|---|---|---|
| prod before | 3cc7b59e | (loaded) | 2 | PASS 7.4e-07 / 9.4e-07 | 6.25 GB/s exact | n/a | n/a | rc 0 | | clean |
| base1 | fd1cabd45 | 0 | **2** | PASS 7.7e-07 / 8.7e-07 | 1.58 GB/s exact | `0` on both cards | `1d` on both cards | rc 0 | 10.6 s | clean |
| **#6a** | ca53f1e2 | 0 | **0** | **no CUDA device** | n/a | **missing**: 31 then restore, ×2 per card | **missing** | rc 0 | 0.1 s | `runtime worker teardown reported error during remove (-110)` ×2 |
| base2 | fd1cabd45 | 0 | 2 | PASS 9.2e-07 / 7.2e-07 | 1.58 GB/s exact | 0 / 0 | 1d / 1d | rc 0 | 10.6 s | clean |
| **#6b** | ca53f1e2 | 0 | **0** | no CUDA device | n/a | missing ×2 per card | missing | rc 0 | 0.1 s | -110 ×2 |
| **#6c** | ca53f1e2 | 0 | **0** | no CUDA device | n/a | missing ×2 per card | missing | rc 0 | 0.1 s | -110 ×2 |
| **combo1** | 6e1d261c9 | 0 | **0** | no CUDA device | n/a | missing ×2 per card | missing | rc 0 | 0.1 s | -110 ×2 |
| **combo2** | 6e1d261c9 | 0 | **0** | no CUDA device | n/a | missing ×2 per card | missing | rc 0 | 0.1 s | -110 ×2 |
| base3 | fd1cabd45 | 0 | 2 | PASS 9.0e-07 / 8.4e-07 | 1.58 GB/s exact | 0 / 0 | 1d / 1d | rc 0 | 10.6 s | clean |
| prod after | 3cc7b59e | 0 | 2 | PASS 8.1e-07 / 8.0e-07 | 6.27 GB/s exact | | | | | clean |
| diag1 (#6 + notes) | | 0 | 0 | no CUDA device | n/a | **`4c470f01 = ffffff92` (-110) from `reset_falcon(SEC2)`**, 4 of 4 attempts | missing | rc 0 | 0.1 s | -110 ×2 |
| prod after diag | 3cc7b59e | 0 | 2 | PASS | 6.27 GB/s | | | | | clean |

**Correction about my own tooling.** `smoke.py` prints `SMOKE PASS` when torch sees 0 devices, so `summary.tsv` says PASS for the #6 and combo rows. That PASS is vacuous: each of those `*-smoke.out` files says `torch … devices 0`. The table above uses the device count.

### What this shows

1. **V: #6 breaks GPU bring-up on both GTX 1080 Tis, every time (5 of 5 cycles, both cards).**
   - The PMU staging succeeds (`4c470031 = 1`).
   - Then the load-time `reset_falcon(aperture.guard, SEC2)?` at `gp107_firmware.rs:3131` fails. That reset now uses the strict hold wait (`reset_falcon_with(.., false, false)`, `:858`).
   - The diagnostic build pins it: `4c470f01 = 0xffffff92` (-110) on 4 of 4 attempts. `bind_falcon_instance` and `stage_falcon_bootloader` never run.
   - The driver retries once per card and then gives up. CUDA sees no device.
   - The diagnostic adds only bring-up notes around the existing calls, with no new register access. Its diff is `fork-5-8-logs/pr6diag-notes-only.diff`.
2. **V: the base, built and run the same way in the same session, is clean in 3 of 3 cycles.**
   - It logs `4c470032 0` (SEC2 ACR accepted), CUDA works on both cards, and the full ACR unload runs (`4c470033 1d`, `b5`, `6b`, `b9`, `35`) in 10.6 s.
   - So the difference is #6's.
3. **V: #6's new unload preamble never ran on our cards.**
   - Load fails before `state.started`, so the restore path never reaches `unload_protection`.
   - The "-110 during remove" is the teardown of a runtime that never started.
   - **The change #6 is about (the unload) is still untested on GP102 GeForce.**
4. **V: no lasting damage.**
   - Taint stayed at 12288 throughout, with no D-state task after any step. Every unbind and rmmod returned rc=0.
   - The next base load after each #6 cycle worked, and production came back. Production checks: build-id `3cc7b59e2148b303a0916675ad0eb4ac8737725b`, smoke 6.27 GB/s byte-exact, `http://10.0.0.20:8040/health` → `{"status":"ok", … "loaded": true}`, `llama-qwen4.service` active.
   - Qwen4 was down twice: 14:51:18–14:58:43 and about 15:00–15:02.
5. **S: why the SEC2 hold bit doesn't read back here when it did on greg's P40 at load.** Two candidates:
   - Hypothesis (a): SEC2 is still running from the previous nvidia_rs session. greg saw exactly that at P40 teardown (SEC2 running, `SCTL` LS, `+0x3c0` stays 0). His P40 loads always followed a stock unload; ours followed an nvidia_rs unload.
   - Hypothesis (b): the stock decode of `_nv052194rm` (`acr_unload.rs:385-399`) reads `RESET_ALLOWED` (`+0x3c4`) bit 4 first, and if it's 0 it returns `0x1b` without writing the reset register. #6 never reads `+0x3c4`.
   - I haven't read `+0x3c0`/`+0x3c4` on the card, so neither is confirmed.
6. **Temperature.** The hwmon temp guard read 0 C or ENODATA for most samples on these builds, so it was partly blind. The #6 cycles ran no CUDA work. The base peak was 56 C and production after was 58 C, and no step came close to 83 C.

## PR #6: findings

**Blocking**
- **6.1 V (bench):** load-time strict SEC2 hold wait. See above (`gp107_firmware.rs:3131`, `:858`).
  - The teardown and unload callers got `hold_best_effort`; the three load callers (`:3121`, `:3125`, `:3131`) and the encoder start (`:164`) did not.
  - greg's "load fine on GP102" holds for his P40 after a stock unload, not for a GTX 1080 Ti after an nvidia_rs unload.

**Sources checked against the tree's own stock decodes**
- **6.2 V (matches):**
  - `falcon_mask_interrupts` = `IRQMCLR (0x14) = 0xffff`, as in `acr_unload.rs` `interrupt_mask(false)`.
  - `halt_falcon` = `ICD_COMMAND (0xa4) = 2` and wait for bit 9, as in `acr_unload.rs` `halt`.
  - Hold, then wait for RESET bit 0; release, then scrub wait `DMACTL & 6`. Matches `reset`/`scrub_done` (`acr_unload.rs:457-`, `nvdec_hs_run.rs:484`).
  - `0x10ae24 |= 0x80` after the DMACTL bit 0 clear matches `acr_unload.rs:669-671` (`_nv052291rm`).
  - The unload start writes `CPUCTL | 2` through CPUCTL, matching `acr_unload.rs:691`.
  - The DMEM boundary branch matches `acr_load::dmem` (`acr_load.rs:861-890`, `_nv028457rm`).
- **6.3 V (differences from those decodes):**
  - #6 does a read-modify-write on `+0x3c0`; stock writes `1`/`0` outright.
  - #6 never reads `RESET_ALLOWED +0x3c4` (`acr_unload.rs:392`).
  - #6 has no "already held" early return (`_nv052223rm`, `acr_unload.rs:488`).
  - After release, #6 skips the SLCG/BLCG reload and the idle wait (`acr_unload.rs:478-483`). The base never had these either.
  - The DMA index words (`0x10ae00..`) are written after the DMACTL clear and the `0x10ae24` OR (inside `bind_pmu_instance`); stock writes them before.
  - A DMEM fault returns -5; in the unload launcher stock only logs it ("The status of the descriptor transfer is only logged", `acr_unload.rs:672`).
- **6.4 S, open question:** every decode cited is the **GV100** decode (`acr_unload.rs` header: "chip HAL 0x23"). Nothing in the PR shows that the Pascal HAL binds the same functions.
  - The tree's own GP106 decode says stock takes the *ordinary* `_nv028456rm` branch for SEC2 staging (`gp106_sec2_boot.rs:45-51`: plain `1<<24`, no `+0x268` boundary, no fault check). That contradicts applying the `_nv028457rm` boundary/bit-28 branch on Pascal.
  - On GP102 `+0x268` = `0x100` (greg), so the code takes the unchecked branch anyway, but a Pascal board that reads 0 would get bit 28.
- **6.5 V:** the DMEM descriptor read-back that `fd1cabd45` did (`0x1c0 = 1<<25`, compare each word) is removed for all chips. That matches the decode, but on GP102 there is now no check at all on the staged descriptor.

**Style**
- **6.6 V, §4:** `falcon_mask_interrupts`, `halt_falcon`, `unload_start_control` and `reset_falcon_with` re-implement logic that already exists, generically over `Services`, in `acr_unload.rs`. There's no comment saying why the kernel can't reuse it. Probably acceptable, since the kernel side uses `LockedGpuRegisters`, but §4 asks for the reason in writing.
- **6.7 V:** the §4 diff scan is clean for #6.

## PR #5: our earlier asks, one by one

| our ask (comment 7774020628) | status | evidence |
|---|---|---|
| 1. GP107 freq-controller mapping byte-for-byte | **Resolved (V)** | `gp107_clock_control.rs` diff only adds `serialize_group_gp106`/`serialize_group_inner`; the GP107 `serialize_group` is untouched |
| 2. `restore_gating` writing zeros / skipping restores | **Resolved (V)** | guarded by `gating_saved` (`gp107_pmu.rs:1369`), called after `flush.restore` and the PMC_ENABLE restore (`gp107_firmware.rs:2908-2920`) |
| 3. FLL slot numbering for all chips | **Resolved for GP107 (V)**; **partly for GP106** | `index_for_slot` returns the record index when `!single_gpc` (`gp107_clock_fll.rs`). GP106 still compacts the FLL group ([O] "PMU rejects a group naming controller 3") while the freq-controller group keeps gaps ([A] `_nv000184rm`). Still no stock source for the FLL side |
| 4. Raw reads reaching GP107 | **Resolved (V)** | only `0x627108`, only on GP106; `PMU+0xc08` and both HWCFG reads stay PRI-checked (`prepare_runtime_clock`) |
| Split falcon / PROM out | **Resolved (V)** | now #6 / #7. But the #5 body still lists "Port the Falcon reset/staging/unload preamble"; it's stale |
| Source of 1.06875 V | **Partly (V code, S source)** | now read from VBIOS BIT P `+0x68` VoltRail rail 0 → VFE eq ceiling (`gp107_clock_transition.rs:205`, `gp107_clock_vfe.rs equation_voltage_ceiling_uv`). Tags are [A]/[T]/[O], but the [A] names no stock function for the `rel_vfe` decode ("`_nv000184rm`-side"). The test `p106_090_vfe_rel_limit_matches_vbios` is `#[ignore]` (`:448`) |
| Static top point with no governor | **Answered, not changed (V)** | she says stock sits near 1885 MHz with `SW Power Cap: Active`; this PR pins that point with no power or thermal control. Stock only reaches it under an active power cap |
| Duplicates | **Partly** | `reset_falcon_checked` now in #6 (resolved); `read_fll_requests` uses the consts (resolved); board check is one check (resolved). **New duplicate:** `rom_pci_device_id` (`gp107_pmu.rs:306`) re-does `pf_pcirom::device_id` (`_nv060058`: word 0x18 then pointer+6). It also compares a slice with `!=` in kernel code (`gp107_pmu.rs:313`), which §4 forbids (`le::idx::eq`) |
| Smaller items | **Resolved (V)** | `Session.gp106` gone; boost provider is board-gated; LUT-step comment now cites `_nv019795rm`/`_nv005866rm` (S: I did not check that claim in REA) |
| Evidence tags per value | **Mostly (V)** | most values are tagged. The CLK_LOAD subtype 2 skip is [O] only (`gp107_pmu.rs:600`), which is honest |
| P106-090 retest; GP102/GP107 smoke | **Partly** | the P106-090 run at 15:04Z used #6 as it was *before* `33b76950`/`ca53f1e2`. The current heads have not run together on the P106. Our combined run on the 1080 Tis fails because of #6.1. No GP107 run by anyone |

**New findings on #5**
- **5.1 V:** `has_cuda_boost_provider` now also requires `resources.cuda_boost`. That is false on a GP107 whose runtime clock didn't start, either because `gp107_pmu_runtime_clock_control=0` or because preparation fell back (`gp107_firmware.rs:2853`, `rmapi_engine.rs:9629`).
  - Such a GP107 now answers PERF_BOOST with the generic `OK`.
  - Before, the call went to `nv_rs_runtime_request_clock`, which returns 0 when parked with no clock, but 0x56 when not parked or busy (`gpu_owner.c:1040-1060`).
  - It's a small GP107 ABI change, probably the intended "no-op ABI", but it isn't byte-for-byte #545.
- **5.2 V:** `try_gp107_runtime_clock` now runs for every GP106 (`adapter_start.rs:2665`).
  - A GTX 1060 / P106-100 now does the ACPI `_ROM` call, the fuse reads and the full board parse before `-95` (`prepare_runtime_clock`).
  - It falls back (`Ok(false)`), but the board check could come before the parse.
- **5.3 V, §4 scan:** `black_box` byte loops and a new local `write` helper (`gp107_clock_control.rs:107,132`, `gp107_clock_programs.rs:211`), plus `from_le_bytes` in production code.
  - The same pattern already exists in the base GP107 file, so this is house style there.
  - The GP106 `serialize_group_inner` repeats most of the GP107 body. Our "keep GP107 byte-for-byte" ask caused that, and the doc comment explains it.
- **5.4 V:** `gp107_clock_programs.rs` now accepts non-zero FLL data bytes 5..13 for all chips.
  - Output for any ROM GP107 accepted before is unchanged, because those bytes were required to be zero.
  - ROMs that were refused before are now accepted.
- **5.5 V:** #5 conflicts with #6 + #7 (see "Combined tree").
  - On P106-090 #5 also needs #7, because ACPI `_ROM` fails there (`4c4701a9 fffffffe` in her run). Without #7 the clock path falls back.
  - So #5 alone does not do what its description says on her card, and the stack order needs stating.

## PR #7: findings

- **7.1 V:** still derived from Nouveau. `assemble_prom_image` cites "Linux v6.8 Nouveau `nvkm/subdev/bios/…`" (`gp107_voltage.rs:410`); no 580.178.04 function is cited.
  - AGENTS.md §1 and CONTRIBUTING ask for stock REA.
  - The tree already has stock-derived pieces for each step:
    - PROM capture: `rom.rs` (`_nv059933rm` subset, `PROM_BASE`)
    - image chain: `rom_descriptors.rs` (`_nv060125rm`/`_nv059939rm`)
    - NPDE override: `rom_validate.rs::npde` (`_nv000307rm`)
    - `0x00`/`0xe0` image pairing: `rom_tail.rs::security_size`
  - The PR body says it overlaps these and leaves the merge for later. §4 does not list that as a reason.
- **7.2 V:** `PROM_BASE` is redefined (`gp107_pmu.rs:43`); `rom::PROM_BASE` already exists.
- **7.3 V, §4 scan:** these production lines hit the scan:
  - `to_le_bytes` + `black_box` byte loops (`gp107_pmu.rs:329-339`);
  - `read_u16_prom` and `u16::from_le_bytes` (`gp107_voltage.rs:403-`), where `le::get`/`le::u16` and `le::idx::copy` exist.
- **7.4 S:** `from_prom` does 65,536 BAR0 reads under the register lock with no PROM-enable step.
  - `rom.rs`'s `PromSelection::select` admits only GV100 PF today, so the existing reader can't simply be called for GP106. That part of the author's point is fair.
  - Whether stock enables the PROM window first on Pascal is not shown.
- **7.5 V:** not reachable on our 1080 Tis. `prepare_runtime_clock` is GP107 only in #7, plus GP106 with #5. It was in the combined build, but GP102 never reaches it. Not tested on hardware by us.
- **7.6 V:** GP107 behaviour change. A 1050 Ti whose ACPI `_ROM` fails used to fall back to no runtime clock; now it tries the PROM image.

## PR #8: findings

Test-only. All 10 files are under `tests/p4/`. No driver code changes.
- **V:** the offline checks pass on the head:
  - `python3 tests/p4/test_compare_cuda_guest.py`: 5 tests OK.
  - `sh tests/p4/check_matched_guest_teardown.sh`: rc 0.
  - `bash -n` / `sh -n` on all scripts: OK.
  - `gcc -Wall -Wextra -Werror` of `matched_guest_shm_probe.c`, then running it: `P4_POSIX_SHM_REEXEC_PASS`.
- **V:** every helper the harness needs exists at the base:
  - `tests/p4/p4_smoke.cu`, `tests/hardware/native_hello.{cu,rs}`;
  - `tools/cuda_llm_engine_parity.cu`, `tools/cuda_parity_suite.c`;
  - `tools/vm/run_vfio_guest.py::{bindable_members, validate_iommu_group}`;
  - `tools/extract_gv100_firmware.py`.
- **V, safety:** the safety design fits the project rules.
  - It never changes the host binding.
  - It checks host taint and D-state before and after.
  - Every guest step is bounded by a timeout that kills the whole process group.
  - No driver calls after a timeout.
  - `prepare_remove` is required before unbind, and the comparator refuses partial or retried logs.
- **Not run by us:** no P4 here, so no guest or hardware run. shellcheck isn't installed on home.
- **The finding the PR reports** matters more for #545 itself: the Rust driver at `fd1cabd45` times out on the first CUDA workload on a Tesla P4 (GP104), and the guest quarantines.
- **Nits:** the lock is named `ao-p4-guest.lock`, and the device ID `0x1bb3` is hard-coded (fine for a P4-only harness).

## Recommendations

| PR | recommendation | why |
|---|---|---|
| #5 | **Request changes (light)** | Most of our asks are resolved, and the remaining ones are small. Still needed: the `pf_pcirom::device_id` duplicate and the slice `!=` in kernel code; the stale body and the stack order with #6/#7 (it conflicts); a note on the GP107 PERF_BOOST answer change. Also hold until #6 is fixed and the current heads run together on the P106 |
| #6 | **Request changes** | Bring-up fails on both GTX 1080 Tis, every cycle (bench, pinned to the load-time SEC2 hold wait). Also open: the Pascal HAL binding of the cited GV100 decodes |
| #7 | **Request changes** | Nouveau-derived where stock-derived ROM code exists; duplicate `PROM_BASE`; §4 scan hits. Not reachable on our cards |
| #8 | **Approve after CodeRabbit** (comment now) | Test-only, the offline checks pass, careful safety design. AGENTS.md §3 still needs an automated review on the head |

---

## Draft comments (POSTED 2026-12-16)

### Draft for #6

> @her2604d thank you for splitting this out so quickly, and for working through greg's P40 runs. The stock function names in the comments make this much easier to check.
>
> We ran it on our two GTX 1080 Tis (GP102, bare metal, kernel 7.3.6) next to the #545 base (`fd1cabd4`), built the same way, in one session.
> - **Base:** three load / CUDA / unload cycles, all clean. SEC2 ACR accepted (`4c470032 0`), CUDA matmul and a peer copy passed on both cards, and the ACR unload ran (`4c470033 1d`).
> - **`ca53f1e2`:** three cycles. Bring-up failed on both cards in every cycle and CUDA saw no device. Each card logged `4c470031 1`, then went straight to the restore notes, retried once and stopped. Remove then logged `runtime worker teardown reported error during remove (-110)`.
> - **Recovery:** nothing stuck. rmmod returned 0, taint didn't change, and the base and our normal build loaded fine afterwards.
>
> To find the failing step, we added bring-up notes around the three calls after `4c470031` in `start_acr_transaction`. That build adds notes only, no other register access. `reset_falcon(aperture.guard, SEC2)` at `gp107_firmware.rs:3131` returned -110 (`4c470f01 ffffff92`) on all four attempts, so bind and staging never ran. That's the strict hold wait: the teardown callers got `hold_best_effort`, but the three load callers (`:3121`, `:3125`, `:3131`) and the encoder start keep it fatal.
>
> On greg's P40 the load-time hold bit read back at once, but his loads always followed a stock unload; ours followed an nvidia_rs unload. Two guesses, neither checked on the card:
> - SEC2 is still running in LS mode from the previous session, as greg saw at teardown.
> - Or it's the `RESET_ALLOWED` check: the stock `_nv052194rm` decode in the tree (`acr_unload.rs:385-399`) reads `+0x3c4` bit 4 first and returns `0x1b` without writing the reset register when it is clear, and #6 doesn't read `+0x3c4`.
>
> Could the load-time resets get the same treatment as teardown, or could you follow the stock reset (`+0x3c4` check, "already held" return) for all callers? We're happy to rerun on both cards.
>
> Because the load fails first, the new unload preamble never ran on our cards, so we can't say anything yet about the unload itself on GP102 GeForce.
>
> Two smaller points from reading the code:
> - The decodes cited (`acr_unload.rs`, `acr_load::dmem`) are the GV100 ones. The tree's GP106 SEC2 decode (`gp106_sec2_boot.rs:45-51`) says stock takes the ordinary `_nv028456rm` branch there, with no `+0x268` boundary check and no bit 28. Is there evidence that the Pascal HAL binds `_nv028457rm`'s boundary branch? On GP102 `+0x268` reads `0x100`, so it makes no difference here, but it would for a board that reads 0.
> - Compared with the stock launcher: the reset write is a read-modify-write rather than a plain `1`/`0`, the DMA index words are written after the DMACTL clear and `0x10ae24` rather than before, and the clock-gating reload and idle wait after the release are skipped (the base skipped those too). The new helpers also re-implement `acr_unload.rs`'s `interrupt_mask`/`halt`/`reset`; AGENTS.md §4 asks for a short comment saying why the kernel side can't share them.
>
> Host checks on `ca53f1e2` all passed here: fmt, clippy, `cargo test --workspace` (2805 passed), `make modules` for 7.3.6, `check_kernel_module.py`, audit-codegen, native codegen, the gate cases and kernel archive. Logs and the notes-only diff are available if useful. Thanks again for the careful work.

### Draft for #5

> @her2604d thank you for reworking this so thoroughly. I went through `8dc7d2e` against my earlier list and most of it is done:
> - GP107 `serialize_group` is untouched.
> - `restore_gating` only runs after `prepare()` saved the words, and after the flush and PMC_ENABLE restores.
> - GP107 keeps its FLL slot numbering.
> - Only `0x627108` is raw-read, and only on GP106.
> - The board check is one check.
> - `read_fll_requests` uses the constants.
> - The boost point now comes from the VBIOS VoltRail ceiling instead of a constant.
>
> Thank you also for the stock behaviour note under load.
>
> A few things left:
> 1. **Duplicate and a kernel-object rule.** `rom_pci_device_id` (`gp107_pmu.rs:306`) repeats `pf_pcirom::device_id` (`_nv060058`: word 0x18, then pointer + 6). It also compares a slice with `!=` in kernel code (`:313`), which AGENTS.md §4 asks to write with `le::idx::eq`. Could it call `pf_pcirom::device_id` instead?
> 2. **Stack order.** On top of #6 and #7, this PR conflicts in `prepare_runtime_clock` and `BoardGroups` (both this PR and #7 add `from_image`). On your card it also needs #7, since `_ROM` fails there. Could the body say the order (#6, #7, then #5) and drop the falcon-preamble line, which now lives in #6?
> 3. **GP107 PERF_BOOST.** With `cuda_boost`, a GP107 whose runtime clock didn't start now answers PERF_BOOST with the generic `OK`. Before, it went to `nv_rs_runtime_request_clock`, which can return 0x56 when the runtime isn't parked. That's probably the behaviour you want, but it's a small change on GP107; could you mention it?
> 4. **GP106 boards that aren't 1c09.** They now run the ACPI `_ROM` call and the full board parse before `-95`. Checking the device ID first would skip that work.
> 5. **Sources.** The FLL group still compacts on GP106 on the strength of the PMU's refusal ([O]), while the frequency-controller group keeps gaps per `_nv000184rm` ([A]). If you find the stock rule for the FLL side, a tag would help. The `rel_vfe` decode would also benefit from the stock function name. `p106_090_vfe_rel_limit_matches_vbios` is ignored without the ROM, so CI doesn't run it.
> 6. **Static boost.** I'd still like a maintainer's view on holding a static top point with no power or thermal control, since stock reaches it with its power cap active.
>
> **Testing.** The 15:04 P106-090 run used #6 from before `33b76950` / `ca53f1e2`, so the current heads haven't run together on the P106 yet. We built #6 + #7 + #5 together (our own merge resolution) and ran it on two GTX 1080 Tis. It fails at bring-up, but that comes from #6's load-time SEC2 reset (details on #6), not from anything in this PR; GP102 doesn't reach the clock path.
>
> Host checks on `8dc7d2e` passed here: fmt, clippy, `cargo test --workspace` (2810 passed), `make modules` for 7.3.6, `check_kernel_module.py`, audit-codegen, native codegen, the gate cases and kernel archive.

### Draft for #7

> @her2604d thanks for splitting this out, and for saying plainly in the description where it overlaps the existing ROM code.
>
> - **Source and the duplicate rule.** This is still derived from Nouveau (`gp107_voltage.rs:410`). The project asks for driver logic derived from 580.178.04, and the tree already has stock-derived pieces for each step:
>   - `rom.rs` (the `_nv059933rm` PROM capture and `PROM_BASE`, which this PR defines again at `gp107_pmu.rs:43`);
>   - `rom_descriptors.rs` (`_nv060125rm` / `_nv059939rm` image chain);
>   - `rom_validate::npde` (`_nv000307rm`);
>   - `rom_tail::security_size` (the `0x00` / `0xe0` pairing).
>
>   I agree `PromSelection::select` only admits GV100 today, so it can't simply be called. Could the PR either reuse the chain walk and NPDE handling and widen the selection for Pascal with a stock citation, or put a comment by the copy with one of the reasons AGENTS.md §4 accepts? "Unify later" isn't one of them.
> - **§4 scan.** The byte loops use `black_box` and `to_le_bytes` (`gp107_pmu.rs:329-339`), and `read_u16_prom` repeats `le::get` / `le::u16`. `le::idx::copy` covers the copies.
> - **PROM enable.** `from_prom` reads 256 KiB from BAR0 with no PROM-enable step. Do you know whether stock enables the window first on Pascal?
> - **GP107 behaviour change.** A 1050 Ti whose `_ROM` call fails now tries the PROM image instead of falling back to no runtime clock. That's worth a line in the description.
>
> What we ran: host checks on `52ae34d` all passed (fmt, clippy, `cargo test --workspace` with 2807 passed including your two new tests, `make modules` for 7.3.6, `check_kernel_module.py`, audit-codegen, native codegen, gate cases, kernel archive). Our cards are GP102, which never reach this code, so we have no hardware result for it.

### Draft for #8

> @forkymcforkface thank you for this, and for the careful write-up. The matched stock and Rust guests with a strict comparator are exactly the kind of evidence we want, and the reported P4 result is useful in its own right.
>
> What we ran on `9e001d6` (no P4 here, so offline only):
> - `test_compare_cuda_guest.py` (5 tests OK) and `check_matched_guest_teardown.sh` (passes).
> - Syntax checks on all the scripts.
> - A `-Wall -Wextra -Werror` build of the shm probe, which printed `P4_POSIX_SHM_REEXEC_PASS`.
> - The usual host gate: fmt, clippy, `cargo test --workspace` (2805 passed), `make modules`, `check_kernel_module.py`.
> - Every helper the harness calls exists at the base.
>
> The safety design reads well: the host binding never changes, every guest step has a kill-group timeout, nothing touches the driver after a timeout, `prepare_remove` comes before unbind, and partial or retried logs are refused.
>
> This looks good to us. Since the project rules want an automated review on the latest head before merge, we'll ask CodeRabbit to review it, and approve once that comes back clean.
>
> On the result itself: the Rust driver at `fd1cabd4` timing out on the first native-hello on the P4, with a quarantined teardown, is worth its own issue against #545, if you're open to filing one. On our two GTX 1080 Tis the same base runs CUDA and unloads cleanly, so it may be GP104-specific.

## Files

- This report: `FORK-5-8-REVIEW.md`
- Logs: `fork-5-8-logs/`
  - `threads/`: PR bodies and comments
  - `gate/`: host gates
  - `bench/`: run logs, journals, smoke output, `summary.tsv`
  - `fork58.sh`, `fork58-diag.sh`
  - `combo-merge-resolution.diff`, `pr6diag-notes-only.diff`, `dup-scan.txt`
- Worktrees (detached, review only): `/home/dino/work/fk58-{base,pr5,pr6,pr7,pr8,combo,pr6diag}`. `fk58-combo` and `fk58-pr6diag` hold local commits or edits that must never be pushed.
