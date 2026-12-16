# Step 3 findings: GP102 GR falcons and the remaining linux-firmware pieces from R580 (2026-12-15)

Question: can GP102 (GTX 1080 Ti, chip 0x132, legacy HAL index 0x1e) take everything production still reads from
linux-firmware `nvidia/gp102/*` from NVIDIA's own 580.178.04 / 582.78 images instead?

Evidence tags: **[A]** = established by analysis of the artifact (byte compares, emulated original HAL binders on the CPU,
disassembly of getters). **[V]** = validated by building/running our code on the host. Nothing here ran on a GPU.
Source object: Linux 580.178.04 `nv-kernel.o_binary`, sha256 5269a23f... (byte-identical images in Windows 582.78, step 2).

## Short answer

Yes, at the mapping level. Every file has an R580 counterpart that the GP102 HAL itself selects. Three of them are
byte-exact (acr/bl, acr/unload_bl, sw_bundle_init/sw_method_init). The others are newer NVIDIA builds of the same
component in the same container shape: FECS/GPCCS, unload, scrubber, sw_ctx/sw_nonctx. Whether ACR accepts the R580 LS
signatures and production's GR bring-up works with the newer FECS ucode needs hardware. The bench build below tests exactly that.

## Mapping table

| linux-firmware gp102 | R580 record(s): descriptor (bundle/tag), size, sha256 prefix, Win 582.78 blob | Confidence and how |
|---|---|---|
| gr/fecs_inst, gr/fecs_data | netlist **0x11482d0** (Linux idx 205, 90504 B, 0cdb9b0c, Win **1886**), region 1 (23261 B) and region 0 (2792 B) | High [A]: GR HAL for chip 0x1e binds only slot 0x12b0 (`_nv032819rm`); every other netlist slot is a NULL stub (`xor eax,eax`). Region ids 1/0/3/2 = FECS code/data, GPCCS code/data, as in `gr_images.rs`. |
| gr/gpccs_inst, gr/gpccs_data | same netlist, region 3 (13154 B) and region 2 (2084 B) | High [A] |
| gr/fecs_bl | 0x11492f0 (512 B, a350776a, Win 862) + metadata 0x11493f8 (24 B, b84cbd2a, Win 226) | High [A]: FECS setter `_nv005875rm` for chip 0x1e binds +0x130 `_nv027386rm` and +0x138 `_nv027375rm` |
| gr/fecs_sig | 0x1148ae0 (192 B, b344315c, Win 804); Falcon 2, version 2 | High [A]: FECS +0xb8 `_nv027446rm` is the only non-stub signature getter |
| gr/gpccs_bl | 0x114a478 (512 B, 7f78dd89, Win 860/861) + metadata 0x114a568 (24 B, 8dfd044c, Win 207-210); same records as GV100 | High [A] |
| gr/gpccs_sig | 0x1149c98 (192 B, 76a023f9, Win 772); Falcon 3, version 2 | High [A]: GPCCS +0xc8 `_nv029708rm` |
| gr/sw_bundle_init, gr/sw_method_init | netlist 0x11482d0 regions 4 and 7 | Exact [A]: byte-identical to linux-firmware |
| gr/sw_ctx | netlist region 5 | High [A]: 518 records, one differs: 0x419f7c value 0x3c4 (R580) vs 0 (lfw) |
| gr/sw_nonctx | netlist region 6 | High [A]: 309 vs 312 records (an earlier version of this line said all values were 0; that was wrong, the R580 region has non-zero values). R580 adds 0x41a8a0, drops 0x4041e0/0x419d6c/0x419d74/0x419ea0 and moves 0x40880c/0x408910/0x408984 |
| acr/bl | bundle 0x11401d8: tag 0x23 code 0x1153d60 (768 B, f21f1cfb, Win 963) + tag 0x12 header 0x1153d78 (24 B, Win 202/203) | Exact [A]: code equals the lfw payload and header equals the lfw loader descriptor. GP102 SEC2 +0x3a0 = `_nv055663rm` (same as GP106 and GV100) |
| acr/unload_bl | bundle 0x11432e0: 0x114fb18 code (768 B, 18328b68, Win 964) + 0x114fb00 header (24 B, Win 204-206); **already staged in step 2** | Exact [A]: GP102 PMU +0x370 = `_nv052066rm` |
| acr/ucode_unload | bundle **0x1140dd8**: 0x23 image 0x1152e48 (2816 B, c957f387, Win 1109), 0x18 layout 0x1152e60 (36 B), 0x3d/0x39 prod/dbg sig, 0x3b/0x3a patch loc/index (0xa00 / 0) | High [A], structural: OBJACR +0x308 `_nv016903rm` for GP102/GP106. Same 2816 B size, same 36 B load header as lfw, non-secure code byte-identical, same patch location. Only the secure part differs (newer build). That +0x308 is RM's unload call is not traced. |
| nvdec/scrubber | bundle **0x1146f18**: 0x23 image 0x114b318 (3584 B, Win 1165), 0x18 layout (36 B), 0x31/0x32 patch loc/index (0xd00 / 0), 0xd/0xe signatures (16 B each) | Medium-high [A]: OBJBSP +0x260 `_nv018229rm` for chip 0x1e. On GV100 this slot is the HS image RM runs on NVDEC in MemorySystem Load (0x1146eb0), which production already uses there. Same HS container family as lfw, but a different, larger build (non-secure code differs) and different tag names. |
| (acr/ucode_load: production already uses R580 0x1143150) | for reference, OBJACR +0x2b0 bundle 0x1141860 has lfw ucode_load's exact 16640 B layout | info only |

The 4-byte patch words don't appear as standalone Windows blobs (same as step 2). They resolve through archive-group
tag sets, the way `stage_pascal_firmware.py` handles the ACR patch words.

Correction to the step-2 notes: GP102's netlist is Linux 205 / Windows **1886**. Linux 228/229 (Win 1862/1863) belong
to GP104 (HAL 0x1f, slot 0x12b8) and GP107 (0x21, slot 0x12b8). The full map: GP100 155 (slot 0x12a0), GP106 206
(slot 0x12b0), GP108 175 (slot 0x12a8), GV100 230 (slot 0x12b8, matching the repo's existing GV100 evidence) [A].

Cross-check [A]: the signature getter offsets follow the netlist slot. FECS signature = 0x98 + 0x10·slot and GPCCS =
0xa8 + 0x10·slot hold for GV100 (slot 3: 0xc8/0xd8) and for GP102 (slot 2: 0xb8/0xc8). So the GP102 signature
belongs to netlist 205.

## Method [A]

- `ref/tools/netlists.py`, `nl_chip.py`: parse every R580 record that has the netlist layout and compare the regions with
  linux-firmware gp100..gp108 and gv100 → candidates 205/206/228 (GP102/104/106 group) and 175/229 (GP107/108).
- `ref/tools/grsel.py`: the repo's `inspect_native_gr_selection.py` (Unicorn run of the original GR HAL setters
  `_nv005883..890rm`) with the chip code as a parameter. Output is in `ref/step3/gr-hal-0x1d..0x23.json`. Chip 0x23
  reproduces the published GV100 selection.
- `ref/tools/lsfsel.py`: the FECS/GPCCS setters `_nv005875/005879rm` plus initializers for each chip, per the repo's
  `gpu_lsf_selected_recover.py` → `ref/step3/lsf-bindings-chips.json`.
- `ref/tools/fwprobe.py`: the repo's whole-object harness (`check_gpu_memory_placement_binary.build_template`) with
  chip 0x1e and boot0 0x132000a1. It runs the OBJACR, PMU, SEC2, Falcon and OBJBSP binders and lists every bound slot
  whose getter returns a firmware descriptor → `ref/step3/fw-getters-0x1e.txt` (plus 0x20 and 0x23 for comparison).
  The GP106 results agree with the repo's existing `tools/gp106/acr_firmware.py` assertions.
- `ref/tools/desc_refs.py`: the `.rela.text` references from each descriptor or bundle to its getter.
- Getter bodies were disassembled with objdump. NULL stubs are `endbr64; xor eax,eax; ret`.

## Format compatibility

- **FECS/GPCCS** [A][V]: production's `gp107_wpr::graphics()` reads linux-firmware's loader container. Word 3 is the
  descriptor offset, word 4 the code offset, word 5 the available bytes. The descriptor is `{start_tag, dmem_off,
  code_off, code_size, data_off, data_size}`. R580's 24-byte metadata has exactly those 6 words (FECS
  94,0,0,256,256,256; lfw 92,...). So the loader is wrapped in memory and the WPR/LSB layout code stays as it is. The R580
  loader is 512 B decoded, but the metadata selects 256 B, which matches the GV100 path (`lsf_image.rs`). Code and data
  come straight from the netlist regions. Signatures use the same 192-byte `lsf_signature_v1` layout
  (falcon_id/versioning checked by `signed_for`).
  **Constraint:** the R580 loader start tag (94) is set for the larger R580 FECS code (0x5b00 rounded). R580
  loader/metadata/signature/code/data must therefore be used as one set. Never mix them with linux-firmware pieces.
- **ACR load** already comes from R580 (`parse_stock_load`, bundle 0x1143150). R580 GR LS signatures are version 2,
  the same as lfw. The R580 ACR is the build NVIDIA ships to verify them, so it is a better match than lfw signatures.
- **ucode_unload** [A]: bundle 0x1140dd8 has exactly the `StockLoad` tag set (image, 36 B layout, prod/dbg 16 B, patch
  loc/index 4 B). `AcrFirmware::parse_stock_load` accepts that shape, but production calls
  `AcrFirmware::parse(unload, unload_bl)` on the lfw container. A switch needs a `LoadUcode`-style source for unload,
  plus `sizes()`.
- **acr/bl, unload_bl** [A]: payloads are byte-identical. Only the 0x10de container header is missing. It can be
  synthesized losslessly from the 24 B header record, or the parser can be changed to take header and code separately.
- **sw_\*** [A]: the netlist regions use the same record formats production checks (nonctx 8 B av, ctx 12 B aiv, bundle 8 B,
  method 8 B). `NonContextInit` / `GoldenInit` hold `FirmwareBytes`, so a switch needs a borrowed-bytes source. The
  Windows side can slice them from the same netlist.
- **scrubber** [A]: `gp10x_vpr_scrub::Scrubber` parses the lfw HS container. R580 gives separate tagged records with
  tags 0xd/0xe for the signatures and 0x31/0x32 for patch. It needs an adapter (production's GV100 NVDEC path already
  handles the 0x1146eb0 shape). It only runs when the VBIOS left VPR locked.

## Bench experiment (built, not run) [V]

- Branch `bench/gp102-r580-gr` @ 38dbe65e3 (local only), worktree `/home/dino/work/nvdriver-r580gr/wt`, base c47cf337.
- `gp102_r580_gr=1` (default 0, GP102 only, fails closed): FECS/GPCCS loader+metadata+signature+code+data come from
  `/lib/firmware/nvidia-rs/580.178.04/gp102-gr.fw`. sw_\*, acr/bl, unload, unload_bl and scrubber stay on
  linux-firmware, so a failure points at the GR falcon images alone.
- Extractor: `tools/extract_gv100_firmware.py --gp102-gr` writes 7 records, 35544 B, sha256 e4e81a31...; `--check`
  passes and the payloads decode to the indexed records.
- Build: 7.3.6-2-default, kernel-hygiene gate passed (largest stack 1016, no memcpy). `nvidia_rs.ko` sha256 fb72f087...
- Outputs, run plan and dmesg proof lines: `/home/dino/work/nvdriver-r580gr/out/BUILD-INFO`.

## Risks of the bench run

1. ACR rejects the R580 LS image or signature (4c470189/018a ≠ 0) → GR down for that load; reboot before the next run.
   No GPU-permanent effect is expected (signed images are checked by the HS ACR, nothing is written to fuses/ROM).
2. Newer FECS ucode vs production's FECS method usage (0x21 watchdog, 0x10/0x16/0x25 size queries, bind/golden-save
   acks, CILP/kill-recovery paths). A different context size (baseline 0x146500) must stay ≤ about 0x160000, or the
   clone check fails (`CONTEXT_LIMIT` 0x2c0000 holds original + clone).
3. Mixed tables: R580 FECS with lfw sw_ctx/sw_nonctx. RM pairs FECS with the netlist's own tables. The differences
   are tiny, but if golden-context setup fails, the next tier is sw_\* from netlist 205.
4. `CLONED_CONTEXT_HEADER` assumes the lfw-FECS context header layout (likely the same on Pascal, not proven).

## Open questions

- RM's netlist-index chooser (`_nv033300rm`) for chip 0x1e was not executed. Slot 2 is inferred because it is the
  only non-NULL slot, and the signature-offset pattern agrees.
- That OBJACR +0x308 is RM's unload call (vs. another 2816 B HS task) is inferred from structure, not traced.
- Scrubber 0x1146f18 vs 0x1146be8-style alternates for GP102 (GV100 has an OBJBSP +0x270 alternate keyed on
  0x1180fc bits). The GP102 probe showed no +0x270 binding.
- Side finding [A]: the chip-0x1e HAL binds NVDEC LS image/desc/signature **0x1147160/0x1147130/0x11475e0**, but
  production's gp107-pmu pack (and step 2's staged set) uses GP107's **0x11471c0/0x1147190/0x11475f8** on GP102. The
  descriptor (364 B) is identical; image and signature differ. Production works today, but parity says GP102 should use
  its own. DPU was not probed.
- Step-3 Windows design: if the bench run passes, the Windows container adds the 7 GR records and the unload bundle,
  and wraps acr/bl and unload_bl from records. sw_\* would come from netlist regions 4-7, the scrubber via an adapter,
  and nothing from linux-firmware.

## Bench result 2026-12-15 22:05 (cha0tikbench, both GTX 1080 Ti, [H] Linux nvidia_rs)

Build bench/gp102-r580-gr 38dbe65e3 (ko fb72f087…), pack gp102-gr.fw e4e81a31… installed at /lib/firmware/nvidia-rs/580.178.04/. Same .ko, A = param off (control), B = gp102_r580_gr=1. No reboot between runs (gp102_cold_post resets the cards on load).

| note | A (linux-firmware FECS/GPCCS) | B (R580 FECS/GPCCS) |
|---|---|---|
| 4c470580/581/582 (R580 sizes, tags) | absent | 00005add / 00003362 / 005e0034 (both cards) |
| 4c470189 / 018a (ACR accepts FECS / GPCCS) | 0 / 0 | 0 / 0 |
| 4c470046 FECS ready | 1 | 1 |
| 4c47004a main ctx | 0x146500 | **0xa5e00** |
| 4c47004b | 0xf0c00 | 0xf0c00 |
| 4c47004c | 0x4c00 | **0x5100** |
| 4c470051 | 0x146500 | 0xa5e00 |

B: smoke PASS on both cards (matmul, 256 MiB peer copy byte-exact 6.27 GB/s), cudnn suite same as every build (fp16 conv rel_err 4.42e-02 is the constant baseline). No Xid/fault/timeout in dmesg. Production (3cc7b59e) restored, Qwen4 health ok. Logs: ~/work/nvdriver-r580gr/out/dmesg-{A,B}.txt; bench ~/r580gr-step3/.

**Decision for step 3:** the R580 GR falcon images (FECS/GPCCS + NVIDIA's LS signatures) run on GP102 under the R580 ACR with our driver. Windows can source them from the user's installed driver like the step-2 records; no linux-firmware needed for GR falcons. Still on linux-firmware in this run: sw_* tables, acr/bl, acr/ucode_unload, acr/unload_bl, nvdec/scrubber (all mapped above; test next).

## Context size 0xa5e00 (R580 FECS) vs 0x146500 (linux-firmware FECS)

- [A] The host data does not explain it. Netlist regions 8-32 (the ctxsw register lists) are byte-identical in all three
  GP102/GP104/GP106 netlists. They add up to tens of KB: sys about 229, gpc 134, tpc 87 and ppc 20 entries of 12 B. That
  is far below either image size or the 0xa0700 difference. linux-firmware ships no register lists at all, and production
  never sends lists or sizes to FECS. It only asks FECS (methods 0x10/0x16/0x25) and allocates what FECS reports.
- [A] Neither build's FECS code or data contains 0x146500 or 0xa5e00 as a 32-bit literal, so the size is computed inside the
  FECS ucode at boot. The change (and 0x4c00 → 0x5100 for method 0x25) comes from the newer ucode's own context layout.
  It is not caused by anything our driver passes. Exactly which part shrank would need the FECS ucode disassembled
  (Falcon ISA), which was not done.
- [V] Production's checks accept the smaller image: the golden save/clone/reuse checks passed and 4c470051 = 0xa5e00. The
  clone limit (`CONTEXT_LIMIT` 0x2c0000) now has more headroom. Open: whether stock 580 on a 1080 Ti allocates the same
  0xa5e00. That is an [O] check on a stock-driver box, if wanted.

## Level 2 (gp102_r580_gr=2): built, not run

- Branch bench/gp102-r580-gr @ a4437c6c5. Level 1 keeps its tested behaviour: same pack, same 7-record check, same notes.
  This .ko also changes the level-0/1 code paths, but only in type (a `Blob` wrapper around the same linux-firmware bytes).
- [A][V] acr/bl and acr/unload_bl rebuilt from R580 records are byte-identical to the linux-firmware files. My container
  layout also rebuilds lfw ucode_unload, ucode_load and nvdec/scrubber exactly from their own parts
  (`ref/tools/synth.py`). R580 unload rebuilds to 3328 B (sha 45dd45c2…) and the scrubber to 4096 B (sha abd5abae…). The
  scrubber needed no new parser: the existing `gp10x_vpr_scrub::Scrubber` reads the rebuilt container. NVDEC signature
  tags are 0xe = production and 0xd = debug, following `nvdec_bringup.rs`.
- The exact load line, proof notes and failure stages are in `/home/dino/work/nvdriver-r580gr/out/BUILD-INFO-L2`.
- Exercised by a normal load and unload on the bench (from dmesg-A/B and the code paths):
  - sw_nonctx, sw_ctx, sw_bundle_init, sw_method_init: every load (GR init and golden context).
  - acr/bl: every load. It is staged on SEC2 and runs the R580 ACR load.
  - acr/unload_bl: every load, staged on the PMU as a dry check before SEC2 starts. It runs at teardown.
  - acr/ucode_unload: runs at module unload in `restore()`. That was seen as 4c4701b7 0 in the A/B teardown and gets the new
    note 4c47058b. It also runs on a failure path after ACR started.
  - nvdec/scrubber: **not exercised**. It runs only when the VBIOS left VPR locked (`0x100cd0` index 2, bit 4), and 4c470230 is absent in
    both A and B logs. It stays untested on this box unless VPR is locked.

## Bench result, level 2, 2026-12-15 22:16 ([H] Linux nvidia_rs, both GTX 1080 Ti)

Build a4437c6c5 (nvidia_rs-l2.ko f087a590…), packs gp102-gr.fw e4e81a31… + gp102-r580-l2.fw 17b9f169…. Run: L1 recheck (gp102_r580_gr=1) then L2 (=2), unload, production reload. No reboot.

- L1 on the new build: identical notes to the 22:05 run (0580/0581/0582, 0189=0, 018a=0, 0046=1, ctx 0xa5e00/0xf0c00/0x5100). Smoke PASS.
- L2: all of L1 plus sw tables from netlist (0583 9a8, 0584 1848, 0585 1e00, 0586 3000) and rebuilt acr/bl, unload_bl, ucode_unload (0587 500, 0588 500, 0589 d00). Scrubber (058a) not exercised (VPR not locked on our boards), as predicted. Smoke PASS both cards, peer copy byte-exact 6.27 GB/s, cudnn same as baseline. No Xid/fault/timeout.
- Unload with the R580 ucode_unload: 4c47058b 80000000 (ran, OK) and 4c4701b7 0 on both cards. Production (3cc7b59e) reloaded without a reboot, smoke PASS, Qwen4 health ok.
- Logs: ~/work/nvdriver-r580gr/out/dmesg-L1.txt, dmesg-L2.txt, dmesg-L2-unload.txt (bench ~/r580gr-step3/).

**Conclusion:** on GP102 our driver runs end to end (load, CUDA, unload) with every firmware piece taken from NVIDIA's own R580 driver and nothing from linux-firmware (scrubber untested here). For Windows this means the whole Pascal firmware set can come from the user's installed 582.xx driver. For Linux it is a candidate cross-port: dropping the linux-firmware dependency for GP102 (and newer FECS images), per Eric's "port fixes both ways".
