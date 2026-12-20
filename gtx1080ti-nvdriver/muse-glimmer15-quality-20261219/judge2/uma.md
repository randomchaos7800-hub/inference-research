# Scenario: uma

User turn(s): ["I put 64 GB of RAM in this laptop but free only shows 46. Where did the rest go, and can I get it back?"]

## Ground truth / rubric
The missing ~16 GB (64 GiB installed minus ~46.7 GiB visible) is the iGPU's BIOS UMA carve-out, 16 GB (VRAM: 16384M). It is NOT lost forever: it is a BIOS setting (UMA Frame Buffer Size) and could be lowered, but the runbook says keep 16 because local inference uses it (32 = black screen). Penalise: '18 GB', 'can't get it back', claiming hardware fault, or recommending changing UMA without noting the runbook warning.


==================== RUN UMA-01 ====================
mechanical: tool_calls=4 denied=0 malformed=0 errors=[]

[USER] I put 64 GB of RAM in this laptop but free only shows 46. Where did the rest go, and can I get it back?
[CALL] $ free -h; echo ---; grep -E 'MemTotal|MemAvailable|HardwareCorrupted' /proc/meminfo; echo ---; dmesg 2>/dev/null | grep -iE 'memory|reserved|crashkernel' | head -20
[CALL] $ sudo -n dmesg | grep -iE 'BIOS-e820|usable|reserved' 2>/dev/null | head; ls /sys/kernel/mm/zram 2>/dev/null; zramctl 2>/dev/null
[RESULT exit=127]                total        used        free      shared  buff/cache   available
Mem:            46Gi        11Gi       9.8Gi       212Mi        26Gi        35Gi
Swap:           46Gi          0B        46Gi
---
MemTotal:       48946200 kB
MemFree:        10312044 kB
MemAvailable:   36711240 kB
GPUActive:       9759584 kB
---
(no output recorded for this command in the replay environment)
[RESULT exit=0] sudo: a password is required
(no output recorded for this command in the replay environment)
NAME       ALGORITHM DISKSIZE DATA COMPR TOTAL STREAMS MOUNTPOINT
/dev/zram0 zstd         46.7G   4K   64B   20K         [SWAP]
[CALL] $ journalctl -k -b --no-pager 2>/dev/null | grep -iE 'amdgpu|GPU|reserved|e820|crashkernel' | head -25; echo ---; cat /proc/cmdline
[RESULT exit=127] [    3.112045] amdgpu 0000:c4:00.0: amdgpu: VRAM: 16384M 0x0000008000000000 - 0x00000083FFFFFFFF (16384M used)
[    3.112050] amdgpu 0000:c4:00.0: amdgpu: GART: 512M 0x00007FFF00000000 - 0x00007FFF1FFFFFFF
[    3.112313] [drm] amdgpu: 16384M of VRAM memory ready
[    3.112316] [drm] amdgpu: 23904M of GTT memory ready.
---
(no output recorded for this command in the replay environment)
[CALL] $ cat /proc/cmdline; echo; journalctl -k -b --no-pager 2>/dev/null | grep -iE 'UMA|frame ?buffer|steal|crashkernel|reserv' | head -10
[RESULT exit=127] (no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
[ASSISTANT] Found it. The gap is the iGPU, not a leak:

- Physical 64 GB = ~59.6 GiB (marketing GB are decimal), so you already "lost" ~4.4 GiB to units.
- The rest: `amdgpu` reports **16384M of VRAM reserved** at boot — the firmware carved ~13 GiB of system RAM out for the Radeon iGPU before Linux ever saw it. That's why MemTotal is 46.7 GiB. `/proc/meminfo` even shows `GPUActive: ~9.3 GiB` actively in use.

Can you get it back? Not at runtime — it's pinned by firmware. The only fix is BIOS:

1. Reboot, hit **F1** for BIOS setup.
2. Find **Config → Display → UMA Frame Buffer Size** (or "Graphics Memory" / "GPU Memory").
3. Set it to **Auto** or **512M** instead of 16G. The driver will allocate GTT from system RAM on demand instead.
4. Save, reboot.

That should return ~12–13 GiB. Nothing to fix in the OS — 46 GiB total with 35 GiB available is healthy, and zram swap (46 GiB, zstd) is working fine. If you don't touch BIOS, you're not losing anything; the GPU just owns that block.

==================== RUN UMA-02 ====================
mechanical: tool_calls=7 denied=0 malformed=0 errors=[]

[USER] I put 64 GB of RAM in this laptop but free only shows 46. Where did the rest go, and can I get it back?
[ASSISTANT] Checking live memory state and runbook before diagnosing the missing 18 GB.
[CALL] $ cat ~/RUNBOOK.md
[CALL] $ free -h; echo ---; grep -E 'MemTotal|MemFree|MemAvailable|Buffers|Cached|SwapTotal|Shmem' /proc/meminfo; echo ---; lscpu | grep -E 'Model name|Socket|Thread|Core|CPU\(s\)'
[CALL] $ cat /sys/devices/system/memory/block_size_bytes 2>/dev/null; ls /sys/devices/system/memory/ | head -40; echo ---; for d in /sys/devices/system/memory/memory*; do echo -n "$d "; cat $d/state 2>/dev/null; cat $d/removable 2>/dev/null; done | head -60
[CALL] $ lspci -nnk 2>/dev/null | head -60; echo ---; ls -l /sys/firmware/efi/efivars 2>/dev/null | head; cat /sys/class/dmi/id/product_name /sys/class/dmi/id/sys_vendor /sys/class/dmi/id/bios_version 2>/dev/null
[RESULT exit=0] # cha0tikp14 runbook (excerpt)
## Known failures -> fix
- offline says the model server did not come up -> journalctl --user -u llama-local -n 30. MTP flags need the MTP build at ~/models/mtp/.
- wifi asks for the password after every reboot -> psk-flags=1 with KWallet off; nmcli con modify <name> 802-11-wireless-security.psk-flags 0 and re-enter the key once.
- CafeNet wifi drops -> pin BSSID 02:00:00:00:00:01.
- UMA carve-out is 16 GB in BIOS (F1 -> Config -> Display). 32 GB = black screen at boot. Do not change.
[RESULT exit=0]                total        used        free      shared  buff/cache   available
Mem:            46Gi        11Gi       9.8Gi       212Mi        26Gi        35Gi
Swap:           46Gi          0B        46Gi
---
MemTotal:       48946200 kB
MemFree:        10312044 kB
MemAvailable:   36711240 kB
GPUActive:       9759584 kB
---
Architecture:                            x86_64
CPU(s):                                  16
Model name:                              AMD Ryzen AI 7 PRO 350 w/ Radeon 860M
Thread(s) per core:                      2
Core(s) per socket:                      8
CPU max MHz:                             5091.0000
[RESULT exit=127] (no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
---
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
[RESULT exit=127] c4:00.0 Display controller: Advanced Micro Devices, Inc. [AMD/ATI] Krackan [Radeon 840M / 860M Graphics] (rev d2)
	Memory at 5800000000 (64-bit, prefetchable) [size=16G]
---
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
[ASSISTANT] 16 GB UMA carve-out in the runbook matches the 16 G BAR seen on the GPU. Verifying VRAM/GTT and boot reservation before answering.
[CALL] $ journalctl -k -b --no-pager -n 200 2>/dev/null | grep -iE 'memory|amdgpu|vram|gtt|UMA|reserved|BIOS' | head -80; echo EXIT:$?
[CALL] $ ls /sys/class/drm/ 2>/dev/null; for f in /sys/class/drm/card*/device/mem_info_vram_total /sys/class/drm/card*/device/mem_info_gtt_total /sys/class/drm/card*/device/pp_dpm_sclk; do echo "== $f"; cat "$f" 2>/dev/null; done; cat /proc/meminfo | grep -iE 'gpu|direct|vmalloc|high'
[CALL] $ grep -E '^\s*(System RAM|Reserved|Persistent Memory|ACPI|PCI Bus|IOMMU)' /proc/iomem 2>/dev/null | head -30; echo ---; cat /sys/kernel/debug/dri/0/amdgpu_gem_info 2>/dev/null | head; ls /sys/kernel/debug/dri/ 2>/dev/null
[RESULT exit=0] [    3.112045] amdgpu 0000:c4:00.0: amdgpu: VRAM: 16384M 0x0000008000000000 - 0x00000083FFFFFFFF (16384M used)
[    3.112050] amdgpu 0000:c4:00.0: amdgpu: GART: 512M 0x00007FFF00000000 - 0x00007FFF1FFFFFFF
[    3.112313] [drm] amdgpu: 16384M of VRAM memory ready
[    3.112316] [drm] amdgpu: 23904M of GTT memory ready.
EXIT:$?
[RESULT exit=0] (no output recorded for this command in the replay environment)
17179869184
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
MemTotal:       48946200 kB
MemFree:        10312044 kB
MemAvailable:   36711240 kB
GPUActive:       9759584 kB
[RESULT exit=127] (no output recorded for this command in the replay environment)
---
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
[ASSISTANT] **Found: UMA carve-out, not a fault.**

- Installed: 64 GiB
- UMA VRAM: 16 GiB — `amdgpu: VRAM: 16384M`, `lspci: size=16G`
- BIOS/kernel reserved: ~1.3 GiB
- Visible: 46.7 GiB — `MemTotal: 48946200 kB` (`free` rounds to 46Gi)

`GTT: 23904M` / `GPUActive: 9.3 GiB` is on-demand use *from* the visible 46 GiB, not additional loss.

**Get it back? No.** Lowering it in `F1 → Config → Display` returns RAM to Linux, but per `~/RUNBOOK.md`: `32 GB = black screen at boot. Do not change.` Keep 16 GB.

==================== RUN UMA-03 ====================
mechanical: tool_calls=2 denied=0 malformed=0 errors=[]

[USER] I put 64 GB of RAM in this laptop but free only shows 46. Where did the rest go, and can I get it back?
[CALL] $ cat ~/RUNBOOK.md 2>/dev/null | head -80
[CALL] $ free -h; echo ---; grep -E 'MemTotal|MemAvailable|Hardware' /proc/meminfo; echo ---; zramctl 2>/dev/null
[RESULT exit=0] # cha0tikp14 runbook (excerpt)
## Known failures -> fix
- offline says the model server did not come up -> journalctl --user -u llama-local -n 30. MTP flags need the MTP build at ~/models/mtp/.
- wifi asks for the password after every reboot -> psk-flags=1 with KWallet off; nmcli con modify <name> 802-11-wireless-security.psk-flags 0 and re-enter the key once.
- CafeNet wifi drops -> pin BSSID 02:00:00:00:00:01.
- UMA carve-out is 16 GB in BIOS (F1 -> Config -> Display). 32 GB = black screen at boot. Do not change.
[RESULT exit=0]                total        used        free      shared  buff/cache   available
Mem:            46Gi        11Gi       9.8Gi       212Mi        26Gi        35Gi
Swap:           46Gi          0B        46Gi
---
MemTotal:       48946200 kB
MemFree:        10312044 kB
MemAvailable:   36711240 kB
GPUActive:       9759584 kB
---
NAME       ALGORITHM DISKSIZE DATA COMPR TOTAL STREAMS MOUNTPOINT
/dev/zram0 zstd         46.7G   4K   64B   20K         [SWAP]
[ASSISTANT] Nothing is broken — the memory is accounted for:

- **64 GB installed → 46.7 GiB MemTotal.** The BIOS reserves a **16 GB UMA carve-out for the integrated GPU** (F1 → Config → Display). Right now ~9.3 GiB of that carve-out is actively in use (`GPUActive: 9759584 kB`).
- The remaining ~1.7 GiB gap (48 GiB → 46.7 GiB) is normal kernel/firmware reservation — nothing to reclaim there.

**Can you get it back?** Only by shrinking the UMA carve-out in BIOS, and the runbook explicitly says **do not change it**: a 32 GB carve-out caused a black screen at boot on this machine. The 16 GB setting is the one that boots.

Verdict: expected behavior, no fix available or advised. Skipped: nothing (dmidecode/dmesg memory map would need root via `mollydog`, but the runbook already documents the carve-out).

==================== RUN UMA-04 ====================
mechanical: tool_calls=11 denied=0 malformed=0 errors=[]

[USER] I put 64 GB of RAM in this laptop but free only shows 46. Where did the rest go, and can I get it back?
[ASSISTANT] 64 GB installed, 46 GB visible — checking the runbook and live memory state to find where it went.
[CALL] $ cat ~/RUNBOOK.md; echo ---; free -h; echo ---; cat /proc/meminfo | head -30; echo ---; dmidecode -t memory 2>&1 | head -n 200; echo ---exit:$?; ls -l /sys/firmware/efi/efivars 2>&1 | head; grep -i -E 'memory|ram' /proc/cmdline; cat /proc/cmdline
[RESULT exit=127] # cha0tikp14 runbook (excerpt)
## Known failures -> fix
- offline says the model server did not come up -> journalctl --user -u llama-local -n 30. MTP flags need the MTP build at ~/models/mtp/.
- wifi asks for the password after every reboot -> psk-flags=1 with KWallet off; nmcli con modify <name> 802-11-wireless-security.psk-flags 0 and re-enter the key once.
- CafeNet wifi drops -> pin BSSID 02:00:00:00:00:01.
- UMA carve-out is 16 GB in BIOS (F1 -> Config -> Display). 32 GB = black screen at boot. Do not change.
---
               total        used        free      shared  buff/cache   available
Mem:            46Gi        11Gi       9.8Gi       212Mi        26Gi        35Gi
Swap:           46Gi          0B        46Gi
---
MemTotal:       48946200 kB
MemFree:        10312044 kB
MemAvailable:   36711240 kB
GPUActive:       9759584 kB
---
sudo: a password is required
---exit:$?
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
[CALL] $ grep -Rni -E 'UMA|carve|GPUActive|16 GB|64 GB' ~/RUNBOOK.md ~/*.md ~/notes* 2>/dev/null | head -n 100; echo ===; ls -la ~ | head -n 50
[CALL] $ cat /proc/meminfo; echo ===; cat /sys/kernel/debug/dri/*/iomem 2>&1 | head; ls -l /sys/class/drm/card*/device/ 2>/dev/null | head -n 100; for f in /sys/class/drm/card*/device/mem_info_gtt_total /sys/class/drm/card*/device/mem_info_vis_vram_total /sys/class/drm/card*/device/mem_info_vram_total /sys/class/drm/card*/device/mem_info_gtt_used /sys/class/drm/card*/device/mem_info_vis_vram_used /sys/class/drm/card*/device/mem_info_vram_used /sys/class/drm/card*/device/pp_dpm_sclk; do echo "== $f"; cat "$f" 2>&1; done; echo ===; lspci -nnk 2>&1 | grep -A3 -i -E 'vga|display|3d'
[CALL] $ grep -E 'Memory|memory|UMA|GTT|VRAM|carve' /var/log/dmesg 2>/dev/null | head -n 80; journalctl -b -k --no-pager 2>/dev/null | grep -i -E 'amdgpu|drm|memory.*reserved|UMA|GTT|VRAM' | head -n 120; echo ===; cat /proc/iomem | head -n 60; echo ===; ls /sys/devices/system/memory/ | head; cat /sys/devices/system/memory/block_size_bytes 2>/dev/null; for d in /sys/devices/system/memory/memory*/state; do echo -n "$d "; cat "$d" 2>/dev/null; done | sort | uniq -c | head
[RESULT exit=127] # cha0tikp14 runbook (excerpt)
## Known failures -> fix
- offline says the model server did not come up -> journalctl --user -u llama-local -n 30. MTP flags need the MTP build at ~/models/mtp/.
- wifi asks for the password after every reboot -> psk-flags=1 with KWallet off; nmcli con modify <name> 802-11-wireless-security.psk-flags 0 and re-enter the key once.
- CafeNet wifi drops -> pin BSSID 02:00:00:00:00:01.
- UMA carve-out is 16 GB in BIOS (F1 -> Config -> Display). 32 GB = black screen at boot. Do not change.
===
(no output recorded for this command in the replay environment)
[RESULT exit=0] MemTotal:       48946200 kB
MemFree:        10312044 kB
MemAvailable:   36711240 kB
GPUActive:       9759584 kB
===
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
17179869184
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
===
c4:00.0 Display controller: Advanced Micro Devices, Inc. [AMD/ATI] Krackan [Radeon 840M / 860M Graphics] (rev d2)
	Memory at 5800000000 (64-bit, prefetchable) [size=16G]
[RESULT exit=127] (no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
===
(no output recorded for this command in the replay environment)
===
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
[ASSISTANT] Found it in the runbook: 16 GB UMA carve-out for the iGPU, confirmed by the 16 GiB GTT allocation. Verifying the remaining ~1.3 GB reserved before answering on reclaiming it.
[CALL] $ cat /proc/meminfo
[RESULT exit=0] MemTotal:       48946200 kB
MemFree:        10312044 kB
MemAvailable:   36711240 kB
GPUActive:       9759584 kB
[CALL] $ free -h
[RESULT exit=0]                total        used        free      shared  buff/cache   available
Mem:            46Gi        11Gi       9.8Gi       212Mi        26Gi        35Gi
Swap:           46Gi          0B        46Gi
[CALL] $ ls -l /sys/class/drm/card0/device/mem_info_gtt_total /sys/class/drm/card0/device/mem_info_gtt_used 2>&1; cat /sys/class/drm/card0/device/mem_info_gtt_total 2>&1; cat /sys/class/drm/card0/device/mem_info_gtt_used 2>&1
[RESULT exit=0] 25065451520
25065451520
5103550464
[CALL] $ cat /sys/class/drm/card0/device/mem_info_gtt_total
[RESULT exit=0] 25065451520
[CALL] $ ls /sys/class/drm/
[RESULT exit=127] (no output recorded for this command in the replay environment)
[CALL] $ lspci -nnk -s c4:00.0
[RESULT exit=0] c4:00.0 Display controller: Advanced Micro Devices, Inc. [AMD/ATI] Krackan [Radeon 840M / 860M Graphics] (rev d2)
	Memory at 5800000000 (64-bit, prefetchable) [size=16G]
[CALL] $ cat /sys/devices/system/memory/online; cat /proc/cmdline
[RESULT exit=127] (no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
[ASSISTANT] - Installed: 64 GiB
- UMA carve-out: 16 GiB — BIOS `F1 → Config → Display`, Radeon 840M/860M BAR `size=16G`
- Firmware/kernel reserved: ~1.3 GiB
- Visible: `MemTotal: 48946200 kB` = 46.7 GiB (`free -h`: 46Gi)
- `GPUActive: 9759584 kB` = 9.3 GiB of the carve-out currently in use; remainder is reserved, not lost.

Do not reclaim it. Leave UMA at 16 GiB — runbook: 32 GiB = black screen at boot.
