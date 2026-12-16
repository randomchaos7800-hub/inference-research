# Step 1 (fail-closed StartDevice): disposable VFIO Windows VM A/B on a GTX 1080 Ti

Pre-run record, written before the GPU was touched (AGENTS.md section 2, item 4).

- Date: 2026-12-15, cha0tikbench (i7 Coffee Lake, ASUS PRIME Z390-A, `intel_iommu=on iommu=pt`).
- Card under test: GTX 1080 Ti GP102 `10de:1b06` at host 02:00.0 (+ HDMI audio 02:00.1), passed through on a
  pcie-root-port. Both 1080 Tis and both audio functions sit in IOMMU group 2, so all four go to vfio-pci.
- Guest: Windows 11 Enterprise eval 24H2 (build 26100), QEMU/KVM q35 + OVMF (Secure Boot off), swtpm, 4 vCPU, 8 GB,
  `-vga std` fallback display. testsigning Yes; CrashDumpEnabled=2 (kernel dump), AutoReboot=0;
  ExcludeWUDriversInQualityUpdate=1, DriverSearching SearchOrderConfig=0.
- Throwaway disk: `~/vm/win11-step1/win11.qcow2`, a qcow2 overlay backed read-only by `~/vm/win11/win11.qcow2`
  (copies of OVMF_VARS and swtpm-state; `run.sh` copied unmodified). The real VM disk is not written by the test.
- No KDNET attached (no second NIC/bridge on this host yet); evidence is `nvwin_klog.txt`, PnP status and MEMORY.DMP.

| Build | Commit | Unsigned `.sys` SHA-256 (validate_all) | Signed package `.sys` SHA-256 |
|---|---|---|---|
| A (main) | `1bf0733` | `8873661842a799e61eee1300117f6b94630f1a0eacc71881e2579c2871fe372b` | `7630c4a4d6cd72750fad005f9d96e25aa3e017bb666bb4c216cd5b2e90c51448` |
| B (step 1) | `1b6018b` (tree identical to branch head `67e9372`) | `52e9ab2f03047dcee4b0c5e63f8cd3af7ece5030fb04d9312e363dbf3ee617a1` | `3ec20f83583d795778370a2ffea6711ef9ac01afa039debe8edf2f7bde1c5d56` |

Packages: guest `C:\src\pkgA`, `C:\src\pkgB` (INF `DriverVer 12/14/2026,20.0.16.2296` in both; test cert
`CN=nvdriver-windows Test Signing`).

## Expected
- A: StartDevice returns SUCCESS on GP102 after NOT_SUPPORTED from try_start_live and a GspFlr attempt; expect
  0x7E in VidMm (as #55) or a hang.
- B: StartDevice returns STATUS_NOT_SUPPORTED; expect Code 43 (or Code 10), no bugcheck, klog `StartUnsup` naming GP102.

## Log
- 15:37:44 `bench-gpu take claude "nvdriver-windows step1 VFIO test"` (llama-qwen4 stopped). A loop-variable bug in my
  hand-off script made the explicit per-card `nvidia_rs` unbind target the audio function and fail; the trap ran a
  no-op restore and the script went on to `rmmod nvidia_rs` (rc=0 in 10 s), which unbinds both cards through the
  driver's own remove path. All four functions then bound to vfio-pci at 15:37:54. Host dmesg clean (no DMAR/VFIO
  faults). Script fixed (`local b`) before the restore step.
- 15:41 First VM launch with the card failed twice on host setup (`/dev/vfio/2` root-only; 8 MiB memlock limit).
  Fixed for this session only: `chown dino /dev/vfio/2`, `prlimit --memlock=unlimited` on the launching shell.
  QEMU then reset 02:00.0/.1 through vfio and booted (guest boot 15:41:39).
- 15:43 Baseline (no nvdriver package installed): guest sees `PCI\VEN_10DE&DEV_1B06&SUBSYS_63933842&REV_A1` on
  inbox `display.inf` (Microsoft Basic Display Adapter) with Code 10 `CM_PROB_FAILED_START`, problem status
  `0xC01E0438`; HDMI audio `10de:10ef` OK on `hdaudbus.inf`. No MEMORY.DMP, no klog file.

## Run A: main `1bf0733` (package `C:\src\pkgA`, installed as `oem14.inf`)
- 15:44:03 `tools\install_driver.ps1 -PackageDir C:\src\pkgA`: pnputil installed on the GP102; StartDevice returned
  success. Device Manager: Status OK, problem code 0, service `nvdriver_wddm` RUNNING.
- klog (`C:\Windows\Temp\nvwin_klog.txt`), identical on the install start and after a guest reboot (15:44:37):
  ```
  ProbeOK a=0x132000a1 b=0x132a1000 c=0x00000132 d=0x00000002   (BOOT_0, BOOT_42, chip_id GP102, family Pascal)
  GspFlr  a=0x00000001                                          (try_start_live failed -> FLR/SBR retry)
  FlrQry  a=0x00000000 b=0x00000002 c=0x00000000 d=0x00000001
  FlrBus  a=0x00000000 b=0x00000001 c=0x00000010 d=0x00000000
  Bar1Cfg a=0xbadf1100 b=0xbadf1100                             (BAR0 PRI reads fail after the reset)
  GspDone a=0x00000000 b=0x00000056 c=0x00000001 d=0xbadf1100   (ready=0, NV_ERR_NOT_SUPPORTED, bus 1)
  ```
- No bugcheck in this guest (no MEMORY.DMP, no BugCheck 1001 event) across the install, one reboot and a dxdiag run.
  dxdiag lists "NVIDIA GeForce GTX 1080 Ti (nvdriver-windows)", WDDM 2.6, 256 MB dedicated, no feature levels,
  "Device Problem Code: No Problem". So on this guest the half-started adapter is admitted and reported healthy,
  with the GPU never brought up and its registers reading 0xbadf1100; the #55 `0x7E` was not reproduced here
  (#55 was Server 2022 under Hyper-V DDA on GA106; this is Win11 26100 under QEMU/VFIO on GP102).

## Run B: step 1 `1b6018b` (package `C:\src\pkgB`, overlay reverted to the prepared state first)
- 15:46:32 `tools\install_driver.ps1 -PackageDir C:\src\pkgB`: package installed on the GP102, StartDevice failed.
  Device Manager / `pnputil /enum-devices /problem`: `Problem Code: 43 (0x2B) [CM_PROB_FAILED_POST_START]`;
  service `nvdriver_wddm` STOPPED (`WIN32_EXIT_CODE 1077`); the guest kept running on the `-vga std` adapter.
- klog, identical on the install start and after a guest reboot (15:46:53):
  ```
  ProbeOK    a=0x132000a1 b=0x132a1000 c=0x00000132 d=0x00000002
  StartUnsup a=0x00000132 b=0x00000002 c=0x00000001 d=0xc00000bb   (chip_id, Pascal, NoPreGspStartPath, STATUS_NOT_SUPPORTED)
  StartUnsup Pascal GP102 (chip_id 0x132) not yet supported: no pre-GSP StartDevice path; failing StartDevice
  RemoveDevice
  Unload
  ```
  No `GspFlr`/`FlrQry`/`FlrBus` (no reset of the card), no StopDevice, dxgkrnl went straight to RemoveDevice and
  DriverUnload. No bugcheck, no MEMORY.DMP, no BugCheck event.

## Cards given back
- 15:47:40 VM powered off; all four functions unbound from vfio-pci, `driver_override` cleared, vfio modules unloaded;
  audio back on snd_hda_intel; `modprobe nvidia_rs` (production build-id `3cc7b59e2148b303a0916675ad0eb4ac8737725b`),
  `nvdriver-bind-dev-nodes`. Host dmesg: no DMAR or VFIO faults.
- CUDA: `total_memory=11710496768` on card0 and card1; `smoke.py` matmul PASS on both, peer copy 6.27 GB/s
  byte-exact, `SMOKE PASS`.
- 15:48:15 `bench-gpu free --resume`; llama-qwen4 healthy at `http://<lan-ip>:8040/health` (`"loaded": true`).
- Base disk `~/vm/win11/win11.qcow2` mtime/size unchanged (the test wrote only the overlay). `win11-vm.service`
  disabled and inactive. Failsafe auto-restore timer disarmed.

Raw captures: `~/work/nvdriver-windows-pascal/step1-vfio/` (A1/A2/B1/B2 status + klog, dxdiag A, host.log).
