# Rerun: fork PR #6 at `ba70e37c` (her2604d), plus the combined #6 + #7 + #5 stack

Date: 2026-12-16, 18:20 to 18:40 PT. Run in the same session as the #9 review (`FORK-9-REVIEW.md`). **Draft only. Nothing has been posted or pushed.** Dino approves first.

Legend: **V** = verified (read the code at the head, ran it, or saw it on our cards). **S** = suspected (a hypothesis or an unverified claim).

## Heads

| PR | Head | Base | Note |
|---|---|---|---|
| #6 | `ba70e37c6` | `fd1cabd45` | 1 commit. Her comment 7791271741 (01:07Z) is saved in `fork-9-logs/threads/` |
| #7 | `78da49e45` | `fd1cabd45` | 1 commit |
| #5 | `2ee9db622` | `fd1cabd45` | 1 commit |
| combined | `ede7dfeb0` (local) | | `ba70e37c` + merge `78da49e4` + merge `2ee9db62` + 1 fixup. **Local only, never push** |

**What changed in #6** (V, `git diff ca53f1e2 ba70e37c`, `gp107_firmware.rs` only):
- One `reset_falcon_with` is now used by every caller. It does:
  - an "already held" check (`+0x3c0` bit 0);
  - mask (`+0x14 = 0xffff`) and ICD halt (`+0xa4 = 2`, bit 9 wait), **now on the load paths too**;
  - a RESET_ALLOWED check (`+0x3c4` bit 4): if clear, return Ok without writing RESET, on hold and on release alike;
  - plain `1`/`0` writes with ten readbacks;
  - a hold wait that is never fatal; the scrub wait stays fatal off the unload path.
- DMEM staging now uses the ordinary `_nv028456rm` form: no `+0x268` boundary, no bit 28, no fault poll.
- A §4 comment was added, plus 6 kernel unit tests (her comment says five).

This answers every code point in our draft. The bench result is the problem.

## Host gate

Same `gate.sh` as #5–#8 and #9 (fmt, clippy, `cargo test --workspace`, `make modules` for 7.3.6-2, `check_kernel_module.py`, audit-codegen, native-codegen, gate cases with IBT=1, kernel archive).

| tree | head | result | cargo tests | module build-id |
|---|---|---|---|---|
| #6 | `ba70e37c6` | **9/9 PASS** | 2805 / 0 / 175 | `eb8b108a3c22967443cb09723f6e0252fdc36892` |
| combined | `ede7dfeb0` | **9/9 PASS** | 2813 / 0 / 176 | `26e8273abac98a541a58937a785d03f926381f48` |

- Also on #6: `tools/test_kernel_unit.sh` gave **262 passed / 0 failed**, including all 6 new `reset_*` tests. Her new tests sit in the kernel `mod tests`, which `cargo test --workspace` doesn't run, so the cargo count is unchanged.
- **Combined tree, first try, failed `make modules`:** `error[E0252]: the name le is defined multiple times` (`gp107_pmu.rs`).
  - #5 and #7 each add `use nv_rs_core::le;`, and git auto-merged both lines.
  - Neither PR has this bug alone; it's a stacking conflict. Whoever lands second has to drop one line.
  - I dropped one locally (`ede7dfeb0`), and the gate then passed. Logs: `gate/combo2-try1.*` and `gate/combo2.*`.
- **Merge resolution (ours, not hers):** the same shape as the #5–#8 resolution.
  - `prepare_runtime_clock`: #5's `from_board_rom(pci, &fuses, gp106, p106_090)`, with #7's PROM fallback kept and the flags passed down; #5's `prepare_image(chip, …)`.
  - `gp107_pmu.rs`: #5's four-argument `from_image`, used by #7's `from_prom`.
  - The diff is `fork-9-logs/combo2-merge-resolution.diff`.
- Seen while merging: #7 now imports `rom::PROM_BASE` instead of redefining it (our 7.2 is resolved).

## Bench (2x GTX 1080 Ti, cha0tikbench, kernel 7.3.6-2-default)

### Procedure

`fork-9-logs/bench6/fork6r.sh`: the same as `fork9.sh` / `fork58.sh`, with these differences:
- Smoke PASS requires `devices 2`.
- A failed **candidate** smoke is recorded and the run continues, but only if unload returned 0 and the taint/D-state gate stays clean. A failed **base** smoke stops the run.

Params, temperature guard, timeouts, and the no-sysfs-reset / no `pkill -f` rules are unchanged. Order: production smoke → base1 → r6a → r6b → r6c (#6) → cmb1 → cmb2 (combined) → base2 → restore.

### Results

| cycle | module | load rc | CUDA devices | ACR load `4c470032` | `4c470034` | ACR unload `4c470033` | unload | unload time | dmesg |
|---|---|---|---|---|---|---|---|---|---|
| prod before | 3cc7b59e | (loaded) | 2, smoke PASS, 6.25 GB/s exact | | | | rc 0 | | clean |
| base1 | fd1cabd45 | 0 | **2**, PASS, 1.58 GB/s exact | 0 / 0 | 2b804 | 1d / 1d | rc 0 | 10.7 s | clean |
| **r6a** | ba70e37c | 0 | **0** | **missing** | missing | **missing** | rc 0 | 0.1 s | `teardown … during remove (-110)` ×2 |
| **r6b** | ba70e37c | 0 | **0** | missing | missing | missing | rc 0 | 0.1 s | -110 ×2 |
| **r6c** | ba70e37c | 0 | **0** | missing | missing | missing | rc 0 | 0.1 s | -110 ×2 |
| **cmb1** | combined | 0 | **0** | missing | missing | missing | rc 0 | 0.1 s | -110 ×2 |
| **cmb2** | combined | 0 | **0** | missing | missing | missing | rc 0 | 0.1 s | -110 ×2 |
| **base2** | **fd1cabd45** | 0 | **0** | **missing** | missing | missing | rc 0 | 0.1 s | -110 ×2 |
| prod (manual) | **3cc7b59e** | 0 | **0** | missing | | | | | |

- Every failing cycle shows the same note pattern on both cards: `4c470031 1`, then straight to restore (`6b:1 b9:1 35:1`), retried once, then stopped. That's the same signature as `ca53f1e2` in the #5–#8 run.
- dmesg has nothing new: no oops, Xid, WARN or fault lines. The only error is the known `runtime worker teardown reported error during remove (-110)`.
- Taint stayed at 12288, there was no D-state task, and every unbind and rmmod returned 0.

### The cards wedged, and a reboot was needed

**V:** after the #6 and combined cycles, **the base and our production build both failed the same way.** In the #5–#8 run, the base loaded fine after every `ca53f1e2` cycle. This time the cards stayed in a state that no build could bring up.
- I logged it first (`bench6/wedge-log.txt`), took one read-only diagnostic sample (below), then rebooted (18:35:53). After the reboot, production smoke passed.

**Diagnostic builds.** Both are review-only and never pushed. Each adds bring-up notes and three **read-only** PRI reads of SEC2 just before the load-time `reset_falcon(SEC2)`.

| build | when | `+0x3c0` | `+0x3c4` | RESET_ALLOWED (bit 4) | CPUCTL `+0x100` | `reset_falcon(SEC2)` | `bind_falcon_instance` | outcome |
|---|---|---|---|---|---|---|---|---|
| #6 + notes (`pr6b-diag.diff`) | wedged, after the #6/combined/base2/prod cycles | 0 | **0x67** | **clear** | 0x10 | 0 (skipped, no write) | **-110** (`4c470f02 ffffff92`) | no device, 2 of 2 attempts per card |
| base + notes (`base-diag.diff`) | after reboot, after a clean production unload | 0 | **0x77** | **set** | 0x10 | 0 | 0 | `4c470032 0`, CUDA PASS on both cards, ACR unload `33:1d` |

What this shows:
1. **V: on a healthy GTX 1080 Ti, RESET_ALLOWED is set after a normal nvidia_rs unload.** So hypothesis (b) from our last draft (RESET_ALLOWED already clear at load) is wrong for this state, and #6's new guard isn't what rescues it.
2. **V: after #6's cycles, RESET_ALLOWED is clear (`0x77` → `0x67`, only bit 4 differs) and stays clear across rmmod.**
   - In that state #6 skips the reset as designed, and `bind_falcon_instance` then times out (-110).
   - The base's unconditional reset doesn't help either, so the base and production fail too.
   - Only a reboot cleared it.
3. **V: the -110 has moved from `reset_falcon` (on `ca53f1e2`) to `bind_falcon_instance`** (on `ba70e37c`, in the wedged state).
4. **S, not pinned:** which step of #6's load sequence clears bit 4 on a healthy card. r6a started from the healthy state that base1's unload left, and still failed. The two load-path steps new in `ba70e37c` are the prime suspects:
   - the interrupt mask `+0x14 = 0xffff`;
   - the ICD halt `+0xa4 = 2`, sent while CPUCTL already reads halted (`0x10`).

   The plain `RESET=1` write is the other candidate. Pinning the step means a note after each write on a healthy card, which will wedge it again and need another reboot. I didn't do that without asking.
5. **V: the unload change (#6's original subject) is still untested on GP102 GeForce.** Load never reaches `state.started`.

### Restore

**Our harness bug, now fixed for this run only.**
- `restore_prod` in `~/candidate-20261214/lib.sh` does `unload && load_ko prod`. When the module is already unloaded, `rmmod` returns 1 and the production load is skipped. `bench-gpu free --resume` then started Qwen4 with no driver, and it looped in `activating`.
- I took the bench back and loaded production by hand; that's when production failed because of the wedge.
- **Suggested fix** (not applied; it's a shared helper): `[ -d /sys/module/nvidia_rs ] && unload; load_ko prod`. `post-reboot.sh` uses that form.

**Final state (V):**
- Production build-id `3cc7b59e2148b303a0916675ad0eb4ac8737725b`, smoke PASS on both cards, peer copy 6.27 GB/s byte-exact.
- `http://10.0.0.20:8040/health` → `{"status":"ok", … "loaded": true}`, `llama-qwen4.service` active, `bench-gpu` serving qwen4.
- Taint 12288; bench disk 68%.
- **Qwen4 was down from 18:25:51 to 18:39:16, including the reboot.**

Logs: `fork-9-logs/bench6/`:
- `run.log`, `summary.tsv`, per-cycle journals and smoke output;
- `wedge-log.txt`;
- `diag6-wedged-journal.txt`, `prod-manual-journal.txt`;
- `post-reboot.log`, `basediag-journal.txt`;
- `SHA256SUMS`.

## Recommendation

**#6: request changes.**
- On GP102 GeForce, `ba70e37c` still fails bring-up in 3 of 3 cycles on both cards, and it is now worse than `ca53f1e2`: it leaves SEC2 with RESET_ALLOWED clear, which blocks every later load (base and production included) until a reboot.
- The code now follows the stock chain, but something in the load-time sequence takes a healthy SEC2 (`+0x3c4 = 0x77`) to a locked one (`0x67`).

**Combined stack:** it fails for the same reason. Separately, #5 and #7 conflict on a duplicate `use nv_rs_core::le;`.

**Next step, if Dino approves:** one more diagnostic cycle that notes `+0x3c4` after each write in #6's hold sequence, to pin which write clears bit 4. That costs a reboot. Or we leave the pinning to her if she has a GP102 P40 handy, where a VFIO reset is cheaper.

---

## Draft follow-up for #6 (POSTED 2026-12-16)

> @her2604d thank you for the quick turnaround and for working through both suggestions. The reset helper reads much closer to the stock chain now, and the DMEM change and the §4 comment answer the rest of our notes.
>
> We ran `ba70e37c` on our two GTX 1080 Tis (GP102, bare metal, kernel 7.3.6) in one session with the `fd1cabd4` base, the same way as before.
> - **Host checks** passed: fmt, clippy, `cargo test --workspace` (2805), `tools/test_kernel_unit.sh` (262 passed, including your new reset tests), `make modules` for 7.3.6, `check_kernel_module.py`, audit-codegen, native codegen, gate cases, kernel archive.
> - **Base:** a clean cycle first (`4c470032 0`, CUDA on both cards, ACR unload `4c470033 1d`).
> - **`ba70e37c`, three cycles:** the same as before on both cards. `4c470031 1`, then restore, one retry, no CUDA device, `teardown … during remove (-110)`. dmesg shows nothing new.
> - **After that, the base and our normal build failed the same way,** which didn't happen with `ca53f1e2`. Only a reboot recovered the cards.
>
> Before the reboot we loaded a notes-only build of your head that reads SEC2 `+0x3c0`, `+0x3c4` and CPUCTL just before the load-time reset. After the reboot we loaded the same reads on the base, after a clean unload:
> - **Healthy, after a normal unload:** `+0x3c0 0`, `+0x3c4 0x77` (RESET_ALLOWED set), CPUCTL `0x10`. The base resets, binds and boots ACR normally.
> - **After the `ba70e37c` cycles:** `+0x3c0 0`, `+0x3c4 0x67` (RESET_ALLOWED clear), CPUCTL `0x10`. Your helper skips the reset as intended, and `bind_falcon_instance` then times out (-110).
>
> So my earlier guess was wrong: RESET_ALLOWED is set at load on a healthy card here, and something in the new load-time sequence clears it, after which nothing short of a reboot brings SEC2 back. The steps new on the load path in this head are the interrupt mask and the ICD halt (`+0xa4 = 2`, sent while CPUCTL already reads halted), so those are where we'd look first, but we haven't pinned the write. Each attempt costs us a reboot, so we stopped there. If you'd like, we can run one build that notes `+0x3c4` after each write in the hold sequence.
>
> Since the load fails first, the unload change still hasn't run on our cards.
>
> One stacking note for later: #5 and #7 each add `use nv_rs_core::le;` to `gp107_pmu.rs`, so the merged tree doesn't build until one is dropped. With that fixed locally, the #6 + #7 + #5 stack passes the host checks, and on our cards it fails the same way #6 does.
>
> Thanks again; the decode work here is careful, and we're happy to keep testing.

## Files

- This report: `FORK-6-RERUN.md`
- Logs: `fork-9-logs/`
  - `bench6/`
  - `gate/` (`pr6b.*`, `pr6b-kernel-unit.log`, `combo2.*`, `combo2-try1.*`, `pr6bdiag-*`, `basediag-*`)
  - `combo2-merge-resolution.diff`, `pr6b-diag.diff`, `base-diag.diff`
  - `threads/pr6-comment-7791271741.md`
- Worktrees (detached, review only, never push): `/home/dino/work/fk9-pr6b`, `/home/dino/work/fk9-combo` (local merge commits), `/home/dino/work/fk9-pr6diag`, `/home/dino/work/fk9-basediag` (uncommitted diagnostic edits)
- Bench copies: `cha0tikbench:~/test-fork6r/`
