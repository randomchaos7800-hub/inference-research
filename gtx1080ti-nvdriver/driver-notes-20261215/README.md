# nvdriver driver notes, GP102 (GTX 1080 Ti) -- 2026-12-15

Three small driver experiments on the bench's two GTX 1080 Tis, each run for a question someone asked on the nvdriver tracker or for our own Windows work. All three are register reads or opt-in debug builds; none of this changes the driver the bench serves with (production build `3cc7b59e`, base `c47cf337`), and each run ended by reloading production and checking that the Qwen4 service came back.

Evidence tags as in the other driver notes: **[H]** measured on the hardware here, **[A]** from analysis of files or code, **[I]** our inference.

## 1. Cold-boot register read for nvdriver #545 ([cold-read-545/](cold-read-545/))
**Question (from hardi-ux on [#545](https://github.com/nvdriver/nvdriver/pull/545)):** what do the GP102 memory-bank registers `0x9a0160`, `0x9a065c`, `0x9a0584`, `0x9a070c` hold after a full power-off, before `nvidia_rs` loads?

**Method:** the RAM swap that evening ([../ram-64gb-20261215/](../ram-64gb-20261215/)) needed a full power-off anyway. Before shutting down we held back the module autoload (`/etc/modules-load.d/nvdriver.conf` moved aside). After the cold boot, [read.py](cold-read-545/read.py) mapped BAR0 of each card read-only through sysfs (`resource0`) and read 13 registers. PCI memory decode was off on both cards (COMMAND `0x0000`), so it was switched on through sysfs `enable` for the read and back off after. Nothing else was written. Steps: [README](cold-read-545/README).

**Result [H]** ([cold.txt](cold-read-545/cold.txt)), identical on both cards:

| Register | Value |
|---|---|
| `0x000000` (BOOT_0) | `0x132000a1` |
| `0x02240c` | `0x00000000` |
| `0x9a0160`, `0x9a065c`, `0x9a0584`, `0x9a070c` | `0xbadf3000` |
| `0x9006a0`, `0x9006a4`, `0x9046a0`, `0x9046a4` | `0xbadf3000` |
| `0x10ebb0` (strap) | `0x40210f02` |
| `0x101000` | `0x00400080` |
| `0x10ecc0` | `0x00000000` |

- The cards come up **un-POSTed** on this box: `0x2240c` bit 1 clear, and the whole FB/FBPA range reads `0xbadf3000`. [I] The system BIOS most likely never runs their VBIOS because the boot display is the Intel iGPU. So there is no pre-driver bank state to read here; the first values exist only after devinit (nvdriver's `gp102_cold_post`).
- `0x10ebb0 & 0x1f` = 2 on both cards. [I] If GP102 picks its RAMMAP group the same way, these boards use group 2.
- **Failed:** a second read right after devinit (loading with `gp10x_mclk_p0=0`) was refused: the kernel's `CONFIG_IO_STRICT_DEVMEM` blocks a second mapping of BAR0 once the module owns it ([postdevinit-mclk0.txt](cold-read-545/postdevinit-mclk0.txt)).
- Posted: <https://github.com/nvdriver/nvdriver/pull/545#issuecomment-7759572793>.

## 2. PMU DMEM dump around a memory-clock switch, for nvdriver #1186 ([pmu-dmem-1186/](pmu-dmem-1186/))
**Question (from Va55 on [#1186](https://github.com/nvdriver/nvdriver/issues/1186), a Tesla P40 whose memory-clock switch halts in the PMU):** what does the PMU's dispatch table at DMEM `0x2060..0x21c0` hold on a GP102 board where the switch works?

**Method:** a bench-only debug build (branch `bench/pmu-dmem-dump` `e94505c42` on production's base `c47cf337`, local only, not in any PR; [BUILD-INFO](pmu-dmem-1186/BUILD-INFO)). With `gp10x_pmu_dmem_dump=1` it reads DMEM through port 2 under the driver's register lock, with an auto-increment read, and restores port 2's control word after. Dumps at three points: right after the PMU is up (`boot`), just before the P0 memory-clock switch (`pre`) and just after it (`post`). Then a CUDA smoke test and 15 s of load on both cards ([run.sh](pmu-dmem-1186/run.sh)).

**Result [H]** (all 152 `pmu_dmem` kernel lines: [dmesg-pmu_dmem-lines.txt](pmu-dmem-1186/dmesg-pmu_dmem-lines.txt)):
- Both cards reached P0 (5508 MHz) and ran CUDA. All reads returned status 0.
- GP102 boots the same PMU image record the P40 uses (`0x114f698`).
- **The table is identical on both cards and at all three points**: the switch changed no word. Entries 0-13 (20-byte stride from `0x206c`) carry the same `w1..w4` data Va55 reported for the P40, with `w0 = 0`; entries 14 and 15 (`0x2184`, `0x2198`) have non-zero `w0` (`0x010d2a01`, `0x010e2701`).
- [I] So `w0 == 0` in entries 0-13 does not stop the switch on a working board; entries 14/15 are the visible difference to check on the P40.
- **Status:** the reply to #1186 is drafted and **not posted yet**; the draft is not included here. The full table per entry is in the kernel lines above.

## 3. GP102 graphics falcons (FECS/GPCCS) from NVIDIA's R580 driver instead of linux-firmware ([r580-gr-falcons/](r580-gr-falcons/))
**Question:** for the Windows driver work ([../nvdriver-windows-pascal-20261215/](../nvdriver-windows-pascal-20261215/)) we want every firmware image to come from the user's own installed NVIDIA driver. On Linux, nvdriver's GP102 path still loads its FECS/GPCCS images (and a few other pieces) from linux-firmware's `nvidia/gp102/`. Do NVIDIA's own R580 (580.178.04) FECS/GPCCS images, with NVIDIA's signatures, boot under nvdriver on a 1080 Ti?

**Method:**
- Mapping [A]: which R580 records the GP102 hardware layer itself selects, by emulating the original HAL binders on the CPU and comparing record contents with linux-firmware ([STEP3-FINDINGS.md](r580-gr-falcons/STEP3-FINDINGS.md), tables and method). The records are identified by descriptor ID, size and SHA-256 only; no NVIDIA payload is in this repo.
- Bench A/B [H]: one debug build (branch `bench/gp102-r580-gr` `38dbe65e3`, local only; [BUILD-INFO](r580-gr-falcons/BUILD-INFO)) with an opt-in `gp102_r580_gr=1` that takes the FECS/GPCCS loader, metadata, signatures, code and data from a 7-record pack extracted from the installed 580.178.04 kernel object (35,544 bytes, sha256 `e4e81a31...`), and fails closed if anything is missing. Everything else stayed on linux-firmware so a failure would point at the GR falcons. A = same module, option off (control); B = option on. Same boot, back to back ([run.sh](r580-gr-falcons/run.sh)).

**Result [H]** ([dmesg-A.txt](r580-gr-falcons/dmesg-A.txt), [dmesg-B.txt](r580-gr-falcons/dmesg-B.txt)), both cards:

| Driver note | A (linux-firmware FECS/GPCCS) | B (R580 FECS/GPCCS) |
|---|---|---|
| `4c470580/581/582` (R580 code sizes, loader start tags) | absent | `00005add` / `00003362` / `005e0034` |
| `4c470189` / `018a` (ACR accepted FECS / GPCCS) | 0 / 0 | 0 / 0 |
| `4c470046` FECS ready | 1 | 1 |
| `4c47004a` main context size | `0x146500` | **`0xa5e00`** |
| `4c47004b` | `0xf0c00` | `0xf0c00` |
| `4c47004c` | `0x4c00` | **`0x5100`** |
| `4c470051` context accepted for golden/clone | `0x146500` | `0xa5e00` |

- B passed the CUDA smoke test on both cards (matmul, 256 MiB peer copy byte-exact at 6.27 GB/s). The cuDNN suite gave the same result as every build on this box, including the one known fp16 convolution failure (rel_err 4.42e-02, present on production too). No Xid, fault or timeout in dmesg.
- **NVIDIA's R580 GR falcon images, with NVIDIA's own signatures, boot under nvdriver on GP102.** The newer FECS ucode reports a main context less than half the size (`0xa5e00` vs `0x146500`); [A] neither image contains either number as a literal and the host sends no sizes, so the size is computed inside the ucode. Whether NVIDIA's own driver allocates the same `0xa5e00` on a 1080 Ti we did not check.
- **Level 2, same evening (22:16):** a second build (`a4437c6c5`, [BUILD-INFO-L2](r580-gr-falcons/BUILD-INFO-L2), [run-l2.sh](r580-gr-falcons/run-l2.sh)) with `gp102_r580_gr=2` also takes the `sw_*` tables from the R580 netlist and rebuilds `acr/bl`, `acr/unload_bl` and `acr/ucode_unload` from R580 records (a 5,704-byte second pack, sha256 `17b9f169...`). Level 1 rechecked on this build gave the same notes. Level 2: smoke test PASS on both cards, peer copy byte-exact 6.27 GB/s; the R580 unload ucode ran at module unload (`4c47058b 80000000`, `4c4701b7 0` on both cards), and production reloaded without a reboot ([dmesg-L1.txt](r580-gr-falcons/dmesg-L1.txt), [dmesg-L2.txt](r580-gr-falcons/dmesg-L2.txt), [dmesg-L2-unload.txt](r580-gr-falcons/dmesg-L2-unload.txt)). **So on GP102 the driver loaded, ran CUDA and unloaded with every firmware piece from NVIDIA's R580 driver and nothing from linux-firmware**, with one exception: `nvdec/scrubber` was not exercised, because it only runs when the VBIOS leaves VPR locked, which it does not on these boards.
- [STEP3-FINDINGS.md](r580-gr-falcons/STEP3-FINDINGS.md) is copied as written at the time (it names internal symbols of NVIDIA's binary by the `_nvNNNNNNrm` labels nvdriver's tools use, and record descriptor IDs and hashes; no code or data from the binary).

## Files
- `cold-read-545/` -- the reader, steps, the read, the failed post-devinit attempt, and the bench's event log for that evening
- `pmu-dmem-1186/` -- build info, run script, the 152 `pmu_dmem` kernel lines
- `r580-gr-falcons/` -- build info and run plans (levels 1 and 2), run scripts, full dmesg for A, B, L1, L2 and the L2 unload, the analysis notes

Not here: the debug `nvidia_rs.ko` builds and the extracted firmware pack (NVIDIA-derived binary content). The branches are local to our build machine.
