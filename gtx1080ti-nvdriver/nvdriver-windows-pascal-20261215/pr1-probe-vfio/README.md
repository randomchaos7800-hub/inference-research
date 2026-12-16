# PR-1 (read-only pre-GSP probe): disposable VFIO Windows VM run on a GTX 1080 Ti

Pre-run record, written before the GPU was touched (AGENTS.md section 2, item 4).

- Date: 2026-12-15 ~23:00, cha0tikbench (i7 Coffee Lake, ASUS PRIME Z390-A, `intel_iommu=on iommu=pt`), host RAM now 64 GB DDR4-2933.
- Card under test: GTX 1080 Ti GP102 `10de:1b06` at host 02:00.0 (+ HDMI audio 02:00.1) on a pcie-root-port; IOMMU group 2 holds both cards and both audio functions, so all four go to vfio-pci (both cards leave the host driver).
- Guest: same Windows 11 24H2 (26100) image as step 1, QEMU/KVM q35 + OVMF (Secure Boot off), swtpm, 4 vCPU, 8 GB, `-vga std`. Fresh throwaway overlay `~/vm/win11-pr1/win11.qcow2` backed read-only by `~/vm/win11/win11.qcow2` (new overlay: the step-1 overlay is invalid because the base was used for builds since). Copies of OVMF_VARS and swtpm-state.
- Build: branch `pascal-readonly-probe` `a8f615d` (stacked on #88 `a59a848`), validate_all 6/6 in the build VM, unsigned `.sys` SHA-256 `fec191a0b144d3cf2a9459d2d0828c6a41da7659870ee0460dfb9c1da5a7485d`; signed package `C:\src\pkgPR1` (`.sys` `a22d4588de761300601c61dcb950a0f5574da6e7b3e1a3d9b86a1183b34877db`).
- No KDNET; evidence: `nvwin_klog.txt`, PnP status, MEMORY.DMP presence.

## Expected
- StartDevice refuses as step 1 (STATUS_NOT_SUPPORTED, Code 43, clean unload) and the klog gains two `PreGspProbe` lines. Under VFIO, OVMF does not run the GP102 option ROM by default, so expect `posted=no` (0x2240c bit 1 clear) and FB-side registers unreadable (`0xbadf...`), like the host cold read; zero writes by construction.

## Log
