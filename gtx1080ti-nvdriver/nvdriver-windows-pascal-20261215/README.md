# nvdriver-windows on Pascal (GTX 1080 Ti): first steps -- 2026-12-15

**Context:** [nvdriver-windows](https://github.com/nvdriver/nvdriver-windows) is the community open-source Windows kernel driver that pairs with nvdriver on Linux. Its maintainer runs it on silicon only on an RTX 5090; every Pascal row in its support table says "awaiting hardware". We have two GTX 1080 Tis, so we offered to do the Pascal tier ([issue #86](https://github.com/nvdriver/nvdriver-windows/issues/86)) and started with two small, separable steps. Both are open as pull requests; neither is merged.

## Step 1: fail StartDevice closed on chips without a start path ([PR #88](https://github.com/nvdriver/nvdriver-windows/pull/88))
**Question:** what does the current driver do today when Windows hands it a GP102, and does the fix do what it says?

**Setup:** a throwaway Windows 11 Enterprise (24H2, build 26100) VM under QEMU/KVM with one of the bench's 1080 Tis passed through with VFIO; the VM disk was a qcow2 overlay over a read-only base, so nothing persisted. Test-signed driver packages built from main (`1bf0733`, A) and the fix (`1b6018b`, B); hashes of the built `.sys` files in [STEP1-VFIO-RESULTS.md](STEP1-VFIO-RESULTS.md). No kernel debugger attached; evidence is the driver's own log file, PnP status and crash-dump presence.

**Result [H]** (full record with the driver log lines: [STEP1-VFIO-RESULTS.md](STEP1-VFIO-RESULTS.md); PnP status captures in [step1-vfio/](step1-vfio/)):

| | A: main `1bf0733` | B: fix `1b6018b` |
|---|---|---|
| StartDevice | returns success | returns `STATUS_NOT_SUPPORTED` |
| Device Manager | "OK", problem code 0, service running | Code 43, service stopped |
| What actually happened | live start failed, the driver reset the card (FLR), BAR0 then read `0xbadf1100`, and it still reported success | no reset, clean `RemoveDevice` and unload |
| Bugcheck | none in this guest | none |
| dxdiag | lists "NVIDIA GeForce GTX 1080 Ti (nvdriver-windows)", WDDM 2.6, "No Problem" | n/a |

- On main, Windows is told a GPU that was never brought up is healthy. The `0x7E` bugcheck reported in an earlier issue (Server 2022, Hyper-V, a GA106) did not reproduce in this guest.
- With the fix, an unsupported Pascal chip fails start with a clear log line (`StartUnsup Pascal GP102 (chip_id 0x132) not yet supported`) instead.
- Afterwards the card went back to the Linux driver: both cards passed the CUDA smoke test (peer copy 6.27 GB/s byte-exact), and production came back.
- Our own mistakes on the way, as logged: a loop-variable bug in the hand-off script targeted the HDMI audio function instead of the GPU (the script then unloaded the module, which unbound both cards correctly), and the first VM start failed twice on host permissions (`/dev/vfio/2` owner, memlock limit), fixed for the session.
- Later the same day the fix was rebased onto the maintainer's `68aa963` and re-validated in the VM with the repository's `validate_all` (6/6) before the PR was opened (session notes).

## Step 2: stage the Pascal firmware from the user's installed NVIDIA driver ([PR #89](https://github.com/nvdriver/nvdriver-windows/pull/89))
**Question:** the Linux driver's GP102 path loads 22 signed firmware records extracted from NVIDIA's Linux 580.178.04 driver. Can Windows get exactly the same bytes from the NVIDIA Windows driver a user already has installed, so nothing NVIDIA-owned ever ships in the repository?

**Result [A]** ([NOTES-STEP2.md](NOTES-STEP2.md); details and the record table in PR #89):
- **NVIDIA's Windows 582.78 and Linux 580.178.04 drivers carry byte-identical Pascal firmware images.** All 30 records of the three Linux packs the GP102 path uses (22 unique) match a Windows record by SHA-256 of the stored bytes. Across the whole object, 1,982 of 2,405 Linux descriptors have an exact Windows counterpart.
- The R580 Windows resource format differs from what the repository's existing GSP staging script assumes (storage flags 0..6; "stored size != decoded size" is the reliable compression test, not `flags & 1`); documented in the PR, script left alone.
- PR #89 adds a standard-library Python script that reads the installed `nvlddmkm.sys`, picks the 22 records and writes one container in the same format nvdriver uses on Linux, plus a `no_std` parser in the driver core. Host unit tests pass; it is not wired into StartDevice yet.
- **Correction recorded in the notes:** we first thought the Linux GP102 path used no linux-firmware files. It does: FECS/GPCCS, three ACR pieces, the NVDEC scrubber and the `gr/sw_*` tables still come from linux-firmware's `nvidia/gp102/`. Replacing those is step 3; the Linux-side experiment that showed NVIDIA's R580 versions of all of them except the scrubber work on GP102 is in [../driver-notes-20261215/](../driver-notes-20261215/#3-gp102-graphics-falcons-fecsgpccs-from-nvidias-r580-driver-instead-of-linux-firmware).

## Not here, and why
- The Windows VM image, the driver packages and binaries, NVIDIA's installer and anything extracted from it. Only hashes, descriptor IDs and sizes appear.
- The full `dxdiag` capture (machine details); the PR review transcripts.
- The code itself: it lives in the PRs.

## Files
- [STEP1-VFIO-RESULTS.md](STEP1-VFIO-RESULTS.md) -- step 1 pre-run record, both runs, log lines, restore
- `step1-vfio/` -- PnP status after install and after reboot for A and B, host-side log of the card hand-off
- [NOTES-STEP2.md](NOTES-STEP2.md) -- step 2 working notes, including the correction

## 22:49: PR-1 read-only probe on the card (local branch, not yet a PR)

A read-only state probe on the StartDevice refusal path (branch `pascal-readonly-probe` `a8f615d`, stacked on #88; validate_all 6/6) ran in the VFIO VM on a 1080 Ti: same Code 43 and clean unload, plus two `PreGspProbe` lines. The card arrived POSTed with 11264 MiB VRAM readable, because our Linux host driver had initialized it before the hand-off; we had expected the un-POSTed state seen after a full power-off. Details: [pr1-probe-vfio/](pr1-probe-vfio/). Also tonight: the complete GP102 firmware set (43 records) stages from 582.78 and passes validate_all 6/6 (local branch `pascal-firmware-gp102-full`, stacked on #89).
