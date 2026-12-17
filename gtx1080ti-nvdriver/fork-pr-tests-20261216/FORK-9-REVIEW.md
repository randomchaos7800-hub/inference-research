# Review: randomchaos7800-hub/nvdriver PR #9 (forkymcforkface, `fix/p4-signed-cold-post`)

Date: 2026-12-16, 18:00 to 18:20 PT. **Draft only. Nothing has been posted or pushed.** Dino approves first.

Legend: **V** = verified (read the code at the head, ran it, or saw it on our cards). **S** = suspected (a hypothesis or an unverified claim).

## Heads reviewed

| PR | Author | Head | Base | Note |
|---|---|---|---|---|
| #9 | forkymcforkface | `0d637a0a7` | `gp102-on-332` = `fd1cabd45` | 1 commit, +11/-18, `adapter_start.rs` and `legacy_hal.rs` |

- I read the body and all 3 comments: the CodeRabbit rate-limit notice, forky's re-verification at `0d637a0a`, and his `@coderabbitai review`. Saved copies are in `fork-9-logs/threads/`.
- **CodeRabbit has not reviewed it.** The check is `SKIPPED` (rate limited, then re-requested at 01:40Z). There are no reviews. AGENTS.md §3 requires an automated review on the latest head before merge, so #9 can't merge yet.
- Fetched with `git fetch fork pull/9/head`. A first fetch from `origin` (nvdriver/nvdriver) pulled upstream's unrelated #9 (`d4c1d31d`); I deleted that ref and used it for nothing.

## Code review

### The gate change is exactly what the body says (V)

- The only logic change is `posts_in_signed_runtime_gate`: the GP104 arm goes from `pci_device == GTX_1080_PCI_DEVICE` to `matches!(pci_device, GTX_1080_PCI_DEVICE | TESLA_P4_PCI_DEVICE)`.
- The predicate is still ANDed with `takes_pascal_devinit_cold_post` (unchanged), so the new set equals the old set plus `(Gp104, 0x1bb3)`, and nothing else.
- `adapter_start.rs` changes comments only: a shorter gate comment, and the stale "The GP102 cold POST ran" line removed. That line was already wrong for the 1080.
- The renamed test `signed_runtime_cold_post_admits_only_the_verified_boards` flips the P4 assertion to `true`. Its GTX 1070, P40, GP106, cross-pair and GP107 refusals are unchanged.
  - That assertion fails on the base, so the test does fail without the fix (CONTRIBUTING).
  - The source-pinning test `pascal_cold_post_gates_use_the_predicate_and_fail_closed` still passes, so the gate order (admit, settled, defer, POST, then geometry) is intact.

### No other device ID changes (V, exhaustive)

- `fork-9-logs/predicate/gen.py` copies both predicates **verbatim** from each commit (`git show fd1cabd45:` and `0d637a0a7:`) into two modules, each with that commit's own `ChipId` and `*_PCI_DEVICE` constants. It then checks all 11 chips × 65,536 device IDs.
- Result (`predicate/result.txt`):

  ```
  GATE DIFF Gp104 0x1bb3 old=false new=true
  pairs=720896 gate_true_old=2 gate_true_new=3 diffs=1
  ```

  `takes_pascal_devinit_cold_post` is identical across all pairs. This matches forky's "720,896 pairs, only 0x1bb3".
- **For a GP102 1080 Ti (`0x1b06`) the predicate value is the same.** Also, a warm-POSTed card (`gp104_devinit_settled` true, as on our bench) never consults it. So the #9 build runs identical code on our cards.

### What actually changes for a P4 (V by reading; S where noted)

- The gate is consulted only when the board is **not** Devinit-settled (`adapter_start.rs:2614-2617`). A warm P4 already took the signed path at the base. **#9 changes only the cold P4.**
- **Base, cold P4:** `try_gp107_signed_runtime` returns `Ok(false)` before POST. The legacy path (`boot_maxwell_pascal_pre_gsp_inner`) then posts the card through the same `gp104_runtime_vram` and calls `activate_legacy_runtime(.., None, None)` (`adapter_start.rs:2992`):
  - no signed graphics resources;
  - no golden context image;
  - **no `gp102_events::start`** (that call exists only on the signed path, `:2516`), so no runtime interrupt/MSI service.

  That's exactly what the body says.
- **#9, cold P4:** the POST runs inside the signed gate. The P4 then continues through everything the signed path does:
  - `scrub_protected_video`;
  - `gp107_gr::NonContextInit`;
  - `gp107_firmware::prepare` / `run_runtime` (signed ACR/SEC2/PMU boot, golden context);
  - `serve_gp107_runtime` → `gp102_events::start`.
- **Already P4-specific and unchanged:**
  - The cold-POST routine itself, `gp104_cold_post` (`devinit_bringup.rs:746`, "verified on Tesla P4").
  - The P4 copy-engine topology read (`read_p4_ce_topology`, `rmapi_node.rs:2744`). It sits in `activate_legacy_runtime`, which both paths call, so the signed path keeps it.
- **New for the P4: the sequence "cold POST in the gate, then the signed path in the same open".**
  - It was verified on a 1080 Ti (GP102, Runs 015/016) and on a GTX 1080 (GP104, denisps VFIO, #545).
  - It has now been verified on a P4 only by forky's VFIO run.
  - A GTX 1080 is GP104 like the P4, which makes this a small step. It is still the 1080's evidence, not the P4's, until his run.
- **S, not exercised by anyone:** a second load on the same P4 without a reset in between. The card would then be warm/settled and take the ordinary signed path, which is the base behaviour.
  - forky's guests are separate VMs, so each probably starts cold after the VFIO reset.
  - A same-host rmmod/insmod on a P4 after a signed session is untested. That's not a blocker, just a gap.

### Comments, tests and docs (V)

- Nothing left says only the 1080 is admitted. `rg` over `src docs reports tests` found no stale "P4 defers to the legacy path" text, and the old test comment was removed.
- **Pre-existing, not #9's:**
  - `reports/qwen/gp102-post.md` is cited three times (`legacy_hal.rs:222`, `:248`, `:3026`) but is not in the tree at the base or the head, nor in any commit.
  - `devinit_bringup.rs:821` doc lists "Tesla P4 / GTX 1070 on GP104, GTX 1080 Ti on GP102" and omits the GTX 1080.

  Either is worth a separate cleanup, not this PR.
- The new `adapter_start.rs` comment drops the "why" that the old one gave: a cold GP102 left to the legacy path is zero-filled through PRAMIN for minutes (Runs 015/016). That "why" still lives in the `posts_in_signed_runtime_gate` doc, so nothing is lost.

### Stock citation / evidence tags (V)

- This predicate chooses between two **nvidia_rs** paths (signed vs legacy). Stock 580.178.04 has no such split, so no REA function can be cited for "admit the P4 here". The evidence has to be hardware ([O]/physical silicon).
- The stock evidence that the P4 shares the GP102 cold-POST HAL is already on `takes_pascal_devinit_cold_post`: `[A]/[E]`, HAL 0x1f, the same slots as 0x1e.
- **Small ask:** the new doc line ("On a cold Tesla P4, deferring POST also skips signed graphics setup and runtime interrupts") has no run citation. The 1080 sentence right above it names its run (denisps, #545). CONTRIBUTING §5 asks to keep evidence categories separate. A short citation would match:
  - the physical P4 VFIO run, matched stock guests, 5.15, this PR;
  - `[E]` for the Unicorn POST-selector check the body mentions.
- **Body nit:** the body still says the original timed-out native-hello "was not repeated". forky's later comment says both native-hello seeds now pass and match stock. The body could be updated.

### §4 scan (V)

`git diff fd1cabd45 0d637a0a7 -U0` over production `.rs` piped through the AGENTS.md §4 grep gives 0 hits. No new functions, no duplicates.

## Host gate on `0d637a0a7`

Fresh detached worktree `/home/dino/work/fk9-pr9`. Same script as #5–#8 (`fork-9-logs/gate/gate.sh`), with one fix: the module finder now uses a stamp file, so the `ko` line is real this time.

Commands:
- `cargo fmt --all -- --check`
- `cargo clippy --workspace --all-targets -- -D warnings`
- `cargo test --workspace`
- `make modules KERNEL_UNAME=7.3.6-2-default` (KS = `~/work/kbuild/validation-sysroot/usr/src/linux-7.3.6-2`)
- `python3 tools/check_kernel_module.py`
- `make -C src/nvidia audit-codegen`
- `python3 tools/check_native_codegen.py`
- `NV_RS_KERNEL_IBT=1 python3 -m unittest tests/kernel-module-gate/test_gate_cases.py`
- `python3 tests/kernel-module-gate/test_kernel_archive.py`

**All 9 passed** (`fork-9-logs/gate/pr9.result`).

| check | result |
|---|---|
| cargo test | **2805 passed / 0 failed / 175 ignored**, the same counts as the base `fd1cabd45` (the test was renamed, not added) |
| check_kernel_module | passed; `largest_stack 1016`, `ibt_gate_enforced true`, 0 GOT, 0 memcpy/memset/memmove |
| module | `nvidia_rs.ko` sha256 `7a80e474…c945c198`, build-id `8978bed4469b25bc2243191749b0fb8c9588409d` |

Not run: `tools/validate_all.sh`, because its `live` step insmods on home (same as #5–#8). forky reports it passing (53 PASS, 5 SKIP).

## Bench (2x GTX 1080 Ti, cha0tikbench, kernel 7.3.6-2-default)

### Procedure

The same procedure as #5–#8. The script `fork-9-logs/fork9.sh` is `fork58.sh` with two changes:
- **The smoke counts as PASS only with `devices 2`.** That closes the vacuous-PASS hole from the last run.
- The cycle list is one base control followed by three #9 cycles. The base control is the same `base.ko` (`fd1cabd45`, sha `537599f4…`) from the #5–#8 run, sha-checked, so the comparison is within one session.

Unchanged from #5–#8:
- One `bench-gpu take`, with an EXIT trap that restores production.
- Taint and D-state gate before every GPU touch and every unload.
- `timeout -k 5 120` on every CUDA opener.
- No sysfs reset, no reboot, no `pkill -f` / `pgrep -f`.
- Params `runtime_engines=1 pci_target=* driver_version=580.178.04`, checked against `modinfo -p`.
- The cards were warm-POSTed by production.

Order: production smoke → base1 → pr9a → pr9b → pr9c → production (18:11:42–18:15:06 PT). Each cycle is load → `smoke.py` (matmul on both cards plus a 256 MiB peer copy) → unload.

### Results

| cycle | module | load rc | CUDA devices | smoke rel_err (card0 / card1) | peer copy 0→1 | ACR load `4c470032` | ACR unload `4c470033` | unload | unload time | kernel log |
|---|---|---|---|---|---|---|---|---|---|---|
| prod before | 3cc7b59e | (loaded) | 2 | 8.9e-07 / 9.0e-07 | 6.25 GB/s exact | n/a | n/a | rc 0 | | clean |
| base1 | fd1cabd45 (`4201b11a`) | 0 | 2 | 8.8e-07 / 9.0e-07 | 1.58 GB/s exact | 0 / 0 | 1d / 1d | rc 0 | 10.7 s | clean |
| **pr9a** | 0d637a0a7 (`8978bed4`) | 0 | **2** | 8.5e-07 / 7.6e-07 | 1.58 GB/s exact | 0 / 0 | 1d / 1d | rc 0 | 10.6 s | clean |
| **pr9b** | 0d637a0a7 | 0 | **2** | 8.6e-07 / 9.4e-07 | 1.58 GB/s exact | 0 / 0 | 1d / 1d | rc 0 | 10.6 s | clean |
| **pr9c** | 0d637a0a7 | 0 | **2** | 8.6e-07 / 8.3e-07 | 1.58 GB/s exact | 0 / 0 | 1d / 1d | rc 0 | 10.6 s | clean |
| prod after | 3cc7b59e | 0 | 2 | 7.6e-07 / 7.5e-07 | 6.27 GB/s exact | | | | | clean |

- **V: GP102 is unaffected, 3 of 3 cycles on both cards.** The full ACR unload note sequence (`31:1 32:0 b5:1 33:1d 6b:1 b9:1 35:1`) is identical to the base on both cards. The problem-pattern count in the journal is 0 for every cycle.
  - This is expected: on warm 1080 Tis the changed predicate is never consulted, and its value for `0x1b06` didn't change. The bench confirms the build, not new behaviour.
- The 1.58 GB/s peer copy is the same on the base. It's a property of these fd1cabd45-based builds versus production (6.25 GB/s), not of #9.
- Taint stayed at 12288 throughout, and no D-state task appeared at any gate. Every unbind and rmmod returned 0. No card wedged; nothing needed a reboot.
- **Production restored:** build-id `3cc7b59e2148b303a0916675ad0eb4ac8737725b`, smoke 6.27 GB/s byte-exact, `http://10.0.0.20:8040/health` → `{"status":"ok", … "loaded": true}`, `llama-qwen4.service` active, `bench-gpu` back to "serving qwen4".
  - Qwen4 was down from 18:11:42 to 18:15:06.
  - Bench disk stayed at 68%. Peak temperature was 59 C.
- Logs: `fork-9-logs/bench/` (`run.log`, `summary.tsv`, `*-journal.txt`, `*-smoke.out`, `SHA256SUMS`). The `base1` card-02 notes column also picks up the tail of the production unload, which was inside the journal window.

## Does #9 explain the P4 native-hello timeout on #8?

**S, very plausibly yes.**
- #8 ran the Rust driver at `fd1cabd4` on a P4 in a fresh VFIO guest, which is most likely a cold board.
- At the base, a cold P4 goes to the legacy runtime: no signed graphics setup, no golden context, no `gp102_events::start` (V, by reading).
- So the first real CUDA workload (native-hello) has no runtime interrupt service and no golden context behind it. A 30 s hang, followed by a failed teardown (`-5`, quarantine), fits that.
- The GTX 1080 showed the same pattern on #545: a cold 1080 timed out on the legacy path and passed only with the signed-gate POST (`f02a6f466`), which is the predicate this PR extends.
- forky's later comment on #9 reports both native-hello seeds (`317735713`, `3630928240`) now matching stock at `0d637a0a`.
- What we can't confirm: the #8 log doesn't show whether the board was cold (no `4c47001x` markers quoted), and we have no P4 here.

## Findings

1. **V:** the gate change is exactly as described. Exhaustively, only `(Gp104, 0x1bb3)` changes.
2. **V:** only a *cold* P4 behaves differently. A warm P4 already took the signed path at the base.
3. **V:** GP102 is unaffected: host gate 9/9, and on the bench 3/3 #9 cycles clean, identical to the base control.
4. **Nit (evidence tags):** cite the P4 run next to the new doc sentence, as the 1080 line does, and tag the Unicorn POST-selector check `[E]`.
5. **Nit (body):** update "native-hello not repeated" now that it has been.
6. **S / gap:** a same-host reload on a P4 without a reset is unexercised. Not blocking.
7. **Pre-existing, separate:** the dangling `reports/qwen/gp102-post.md` citations, and the 1080 missing from the `devinit_bringup.rs:821` doc.
8. **Gate:** CodeRabbit hasn't reviewed the head (rate limited, re-requested).

## Recommendation

**Approve after CodeRabbit.**
- The change is small and exact, the host gate is clean, and GP102 shows no regression on our bench.
- forky's physical P4 evidence is thorough: matched stock guests, digests, ioctl trace and clean teardown.
- The two nits are non-blocking. AGENTS.md §3 still needs a completed CodeRabbit (or Greptile fallback) review on `0d637a0a7` before merge.

---

## Draft for #9 (POSTED 2026-12-16)

> @forkymcforkface thank you for this, and for following up on the #8 result so quickly. The writeup made the change easy to check.
>
> What we ran on `0d637a0`:
> - **The predicate.** We pasted `posts_in_signed_runtime_gate` and `takes_pascal_devinit_cold_post` from `fd1cabd4` and from your head into one program and compared them over all 720,896 (chip, device) pairs. Only `Gp104 0x1bb3` changes, as you said.
> - **Host checks** all passed: fmt, clippy, `cargo test --workspace` (2805 passed), `make modules` for 7.3.6, `check_kernel_module.py` (largest stack 1016, IBT enforced), audit-codegen, native codegen, the gate cases and kernel archive.
> - **Our two GTX 1080 Tis** (GP102, bare metal): one base control cycle and three cycles of your build, each load, CUDA matmul on both cards plus a peer copy, then unload. All four were clean, with the same SEC2 ACR load and unload notes as the base, unload in 10.6 s, and no taint change. That's expected, since warm 1080 Tis never reach this gate, but it confirms the build.
>
> Reading the code, we agree with the cause: at the base, a cold P4 goes to the legacy runtime with no graphics resources, no golden context and no `gp102_events::start`. That very plausibly explains the native-hello timeout on #8, and it's the same pattern denisps hit on the cold 1080.
>
> Two small things, neither blocking:
> - The new doc sentence on the P4 has no run citation, while the 1080 sentence above it names its run. A short reference to your physical P4 VFIO run (and `[E]` for the Unicorn POST-selector check) would keep the evidence categories separate, as CONTRIBUTING asks.
> - The body still says the original native-hello wasn't repeated. Your later comment shows both seeds passing, so it may be worth updating.
>
> One question for later: has a same-host reload on the P4 (rmmod, insmod, no reset in between) been tried? That second open would take the ordinary signed path on a warm board.
>
> This looks good to us. Since the project rules want an automated review on the latest head before merge, we'll approve once CodeRabbit has reviewed it.

## Files

- This report: `FORK-9-REVIEW.md`
- Logs: `fork-9-logs/`
  - `threads/`: PR body, comments and diff
  - `predicate/`: `gen.py` (generator), `pred.rs` (generated), `result.txt`
  - `gate/`: `gate.sh`, `pr9.log`, `pr9.result`
  - `bench/`: `run.log`, `summary.tsv`, journals, smoke output, `SHA256SUMS`, `fork9.sh`
  - `fork9.sh`
- Worktree (detached, review only, never push): `/home/dino/work/fk9-pr9`
- Bench copies: `cha0tikbench:~/test-fork9/` (`base.ko`, `pr9.ko`, logs)
- Local ref: `refs/remotes/review/fork-pr9` in `~/work/nvdriver-neon`

## Addendum: #6 rerun in the same bench session

The coordinator asked for a #6 `ba70e37c` rerun and the combined #6 + #7 + #5 stack while the bench was held. Results and a draft follow-up are in `FORK-6-RERUN.md`.
- #6 still fails on both 1080 Tis, and its cycles left SEC2 with RESET_ALLOWED clear. The base and production then failed too, so the bench needed a reboot (logged first).
- Production and Qwen4 were restored at 18:39 PT.
- None of this affects the #9 results above. #9 ran first, on healthy cards.
