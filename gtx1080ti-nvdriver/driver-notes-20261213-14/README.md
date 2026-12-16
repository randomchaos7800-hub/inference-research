# nvdriver driver notes, GP102 (GTX 1080 Ti) -- 2026-12-13/14

Short driver checks on the bench's two GTX 1080 Tis between the bigger runs. Tags: **[H]** measured here, **[A]** from code or files, **[I]** our inference. Production stayed on build `3cc7b59e` throughout.

## 1. Stock-selected GP102 graphics firmware from nvdriver PR #1475 (12-13) ([fw1475/](fw1475/))
**Question:** [PR #1475](https://github.com/nvdriver/nvdriver/pull/1475) (by festeraeb) extracts the GP102/GP104/GP106 graphics falcon images that NVIDIA's own driver selects, instead of linux-firmware's. Some boards (a P106-100, P102-100s) only bring graphics up with them. Does our 1080 Ti still work with them, and what does its fuse word read?

**Method:** fuse words read from BAR0 with no driver bound; then the production module loaded once with the #1475 images through `firmware_class.path`, CUDA context timing, the cuDNN suite and a short Qwen4 serving check; then back to the linux-firmware images ([fwtest.sh](fw1475/fwtest.sh), [run.log](fw1475/run.log)). About 3 minutes of downtime.

**Result:**
- [H] Both cards: `0x21e58 = 1`, `0x21e5c = 0`, so the fuse value is 1 (P102-100 and P106-100 boards reported by others read 2, and those are the ones that need #1475).
- [H] Context sizes reported by FECS changed with the #1475 images: method `0x10` `0x146500 -> 0xa5e00`, `0x16` unchanged `0xf0c00`, `0x25` `0x4c00 -> 0x5100`. These driver-note lines were not captured in `run.log` (the grep came back empty); the values are from the session and the posted comment.
- [H] Nothing else changed: `cuCtxCreate` 26.6-34.7 ms, the cuDNN suite the same as every build here (including the known fp16 convolution failure), Qwen4 on Strata 66-69 tok/s vs 65-67 just before (the speed figures are from the session; not in `run.log`).
- A "no regression" result, not a fix: the 1080 Ti already worked with the old images. Posted: <https://github.com/nvdriver/nvdriver/pull/545#issuecomment-7676109278>.
- Gotcha logged in `run.log`: `echo -n '' | tee` does not clear `firmware_class.path` (a zero-length write is ignored); the first restore left the path set and was redone with `echo | tee`.

The same `0xa5e00` context size shows up again on 12-15 when the R580 FECS image itself is loaded ([../driver-notes-20261215/](../driver-notes-20261215/#3-gp102-graphics-falcons-fecsgpccs-from-nvidias-r580-driver-instead-of-linux-firmware)).

## 2. Driver candidate "b" vs production, A/B (12-14) ([candidate-b/](candidate-b/))
**Question:** three upstream review fixes (the #545 GR FIFO readback, the #476 FBP fuse guard for boards with a fused-off framebuffer partition, the #530 vpstate decode fix) were rebuilt on production's own source (`c47cf337`) as candidate `29b75aa6e`. Is it better than production on this box?

**Method:** [cand2-ab.sh](candidate-b/cand2-ab.sh): four Qwen4 requests on production, swap modules, link-speed check, CUDA smoke and peer copy, 45 s of sgemm load on both cards, cross-card store check, cuDNN suite, four Qwen4 requests on the candidate, swap back ([ab.log](candidate-b/ab.log), [BUILD-INFO](candidate-b/BUILD-INFO)).

**Result [H]:** equal.

| | Production | Candidate b |
|---|---|---|
| Qwen4 decode, 4 requests (tok/s) | 58.9 / 70.2 / 70.6 / 65.9 | 57.9 / 70.2 / 73.6 / 67.2 |
| PCIe link after CUDA | 8 GT/s x8 | 8 GT/s x8 |
| Peer copy 256 MiB | 6.24 GB/s, byte-exact | 6.27 GB/s, byte-exact |
| sgemm 8192^3 for 45 s, card 0 / card 1 | | 8.98 / 9.24 TFLOPS |
| cuDNN | | same as production, incl. fp16 conv rel_err 4.42e-02 |

- [H] The GR FIFO block never runs on a 1080 Ti (`0x409c18 = 0`), and the fuse guard and vpstate fix change nothing on these cards, so equality is expected. **Production was not changed** ("if it's not better, don't change it"). The fixes went to their PRs instead.
- The API key line of the A/B script is redacted here.

## 3. GP102 NVENC (12-14, no logs here)
- [H] A branch on the #545 head (`30b37492`, by Neon) started both of the 1080 Ti's video encoders with GP107's MSENC image: NVENC0 at `0x1c8000` (runlist 2) and NVENC1 at `0x1cc000` (runlist 4). A five-frame 128x128 H.264 encode passed on each card, two concurrent sessions passed, CUDA passed afterwards. The bench served Qwen4 on that experimental module for part of 12-14; by the candidate A/B below, production was loaded again.
- Posted: <https://github.com/nvdriver/nvdriver/pull/545#issuecomment-7713991290>; since opened as nvdriver [PR #1655](https://github.com/nvdriver/nvdriver/pull/1655) (correction posted there: the branch no longer writes `0x100cf8`) <https://github.com/nvdriver/nvdriver/pull/545#issuecomment-7743899271>.
- The encode test logs stayed on the build machine; not copied.
- **Open discrepancy:** that 12-14 comment reports a "cold" 1080 Ti reading `0x9a0584 = 0x04004000` from BAR0 before `nvidia_rs` loaded. The 12-15 read after a full power-off ([../driver-notes-20261215/](../driver-notes-20261215/#1-cold-boot-register-read-for-nvdriver-545)) found the whole FB range at `0xbadf3000`, cards un-POSTed. [I] The 12-14 read was most likely taken after a reboot without power-off, when the cards still hold state from the previous driver session. Not verified, and not yet corrected on #545.

## Files
- `fw1475/` -- test script and its log (namespace-launcher lines removed)
- `candidate-b/` -- A/B script (key line redacted), log, build info, request client
