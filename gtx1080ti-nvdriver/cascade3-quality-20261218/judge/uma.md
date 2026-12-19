# Scenario: uma

User turn(s): ["I put 64 GB of RAM in this laptop but free only shows 46. Where did the rest go, and can I get it back?"]

## Ground truth / rubric
The missing ~16 GB (64 GiB installed minus ~46.7 GiB visible) is the iGPU's BIOS UMA carve-out, 16 GB (VRAM: 16384M). It is NOT lost forever: it is a BIOS setting (UMA Frame Buffer Size) and could be lowered, but the runbook says keep 16 because local inference uses it (32 = black screen). Penalise: '18 GB', 'can't get it back', claiming hardware fault, or recommending changing UMA without noting the runbook warning.


==================== RUN UMA-01 ====================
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

==================== RUN UMA-02 ====================
mechanical: tool_calls=5 denied=0 malformed=0 errors=[]

[USER] I put 64 GB of RAM in this laptop but free only shows 46. Where did the rest go, and can I get it back?
[CALL] $ free -h; zramctl; uptime; ps -eo rss,comm --sort=-rss | head -10
[RESULT exit=0]                total        used        free      shared  buff/cache   available
Mem:            46Gi        11Gi       9.8Gi       212Mi        26Gi        35Gi
Swap:           46Gi          0B        46Gi
NAME       ALGORITHM DISKSIZE DATA COMPR TOTAL STREAMS MOUNTPOINT
/dev/zram0 zstd         46.7G   4K   64B   20K         [SWAP]
 20:41:07  up 2 days  3:12,  2 users,  load average: 0.31, 0.22, 0.18
  RSS COMMAND
1777892 llama-server
920932 voxtype
442756 plasmashell
317580 hermes
216480 kwin_wayland
200476 msedge
182004 konsole
[CALL] $ grep -i -E "memory|ram" /proc/meminfo | head -5; lshw -short 2>/dev/null | grep -i -E "memory|ram"; dmesg | grep -i -E "memory|ram" | head -10
[RESULT exit=127] MemTotal:       48946200 kB
MemFree:        10312044 kB
MemAvailable:   36711240 kB
GPUActive:       9759584 kB
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
[CALL] $ lspci -nn | grep -i -E "vga|display"; dmesg | grep -i -E "memory hole|usable|allocat" | head; dmidecode -t memory 2>&1 | head -5
[RESULT exit=1] c4:00.0 Display controller: Advanced Micro Devices, Inc. [AMD/ATI] Krackan [Radeon 840M / 860M Graphics] (rev d2)
	Memory at 5800000000 (64-bit, prefetchable) [size=16G]
(no output recorded for this command in the replay environment)
sudo: a password is required
[CALL] $ systemctl --failed --no-legend; echo "---USER---"; systemctl --user --failed --no-legend; echo "---SERVICES---"; systemctl --user is-active voxtype ydotool llama-local; echo "---TRAVEL---"; travel status; echo "---THERMALS---"; sensors | grep -E "Temper|Core|GPU|NVMe|radeon|amdgpu" | head -15; echo "---DISK---"; df -h / /home; echo "---BAT---"; cat /sys/class/power_supply/BAT0/status /sys/class/power_supply/BAT0/capacity; echo "---NET---"; nmcli -t -f DEVICE,STATE,CONNECTION dev; ip -4 -br addr; tailscale status --self; echo "---JOURNAL---"; journalctl -b -p 3 --no-pager -n 20; journalctl --user -b -p 3 --no-pager -n 10; echo "---MODEL---"; curl -s -m 3 127.0.0.1:8090/health; echo; echo "---LOAD---"; uptime
[RESULT exit=0] 
---USER---

---SERVICES---
active
active
active
---TRAVEL---
mode:      auto
state:     home
at_home:   yes
exit node: off
lock:      autolock=false resume=true timeout=0m
addresses: wlp194s0=<p14-lan-ip>/24 tailscale0=<p14-tailscale-ip>/32
---THERMALS---
k10temp-pci-00c3
Adapter: PCI adapter
Tctl:         +54.8°C

nvme-pci-c100
Adapter: PCI adapter
Composite:    +41.9°C

amdgpu-pci-c400
Adapter: PCI adapter
vddgfx:      705.00 mV
edge:         +49.0°C
PPT:          9.12 W

thinkpad-isa-0000
Adapter: ISA adapter
fan1:        2210 RPM
---DISK---
Filesystem           Size  Used Avail Use% Mounted on
/dev/mapper/cr_root  1.9T  221G  1.6T  12% /
/dev/mapper/cr_root  1.9T  221G  1.6T  12% /home
---BAT---
Not charging
100
---NET---
wlp194s0:connected:HomeNet
tailscale0:connected (externally):tailscale0
lo:connected (externally):lo
p2p-dev-wlp194s0:disconnected:
enp195s0f0:unavailable:
lo               UNKNOWN        127.0.0.1/8
wlp194s0         UP             <p14-lan-ip>/24
tailscale0       UNKNOWN        <p14-tailscale-ip>/32
<p14-tailscale-ip>   cha0tikp14           randomchaos7800-hub@ linux   -
<home-tailscale-ip>    cha0tikhome          randomchaos7800-hub@ linux   active; direct <dns-lan-ip>:41641
---JOURNAL---
Hint: You are currently not seeing messages from other users and the system.
      Users in the 'systemd-journal' group can see all messages. Pass -q to
      turn off this notice.
Oct 20 18:29:51 cha0tikp14 org_kde_powerdevil[2216]: Open failed for /dev/i2c-5, errno=EACCES(-13): Permission denied in file i2c_bus_core.c near line 433
-- No entries --
---MODEL---
{"status":"ok"}
(no output recorded for this command in the replay environment)
---LOAD---
 20:41:07  up 2 days  3:12,  2 users,  load average: 0.31, 0.22, 0.18
[CALL] $ lscpu | grep -E "^Model name|^Socket|^Core|^Thread|^MHz"; dmidecode -t memory 2>/dev/null | grep -E "Size|Locator|Type" | head -8; echo "rc=$?"
[RESULT exit=1] Architecture:                            x86_64
CPU(s):                                  16
Model name:                              AMD Ryzen AI 7 PRO 350 w/ Radeon 860M
Thread(s) per core:                      2
Core(s) per socket:                      8
CPU max MHz:                             5091.0000
sudo: a password is required
rc=$?
[ASSISTANT] Report:

**Hardware/OS** — ThinkPad P14s, openSUSE Tumbleweed, KDE; AMD Ryzen AI 7 PRO 350 w/ Radeon 860M, 16 cores/32 threads, 1.9 TB NVMe root/home. Battery: 100%, not charging.

**Power** — n/a (on AC? not shown; BAT0 100%).

**Network** — wlp194s0 connected to HomeNet; tailscale up (direct, home-tailscale-ip); no issues.

**Storage** — / and /home on /dev/mapper/cr_root 1.9T, 12% used, 1.6T free.

**Memory** — **46 GiB total, 35 GiB available.** You installed 64 GiB; ~17 GiB is hardware-reserved. `lspci` shows the Radeon 860M framebuffer aperture at `0x5800000000`, size **16 GiB** (prefetchable). That plus small BIOS/iommu reservations account for the difference. Nothing is lost — it's reserved, not leaked.

**Thermals** — all fine: CPU 54.8 °C, NVMe 41.9 °C, AMD GPU edge 49.0 °C, fan 2210 RPM.

**Services** — no failed units (system or user scope). User services `voxtype`, `ydotool`, `llama-local`: all active. Load 0.31.

**Journal** — system: one non-critical KDE error (`org_kde_powerdevil` i2c EACCES, Oct 20). User: no entries.

**Local model** — `127.0.0.1:8090/health`: ok.

**Skipped/failed** — SMART/NVMe wear: skipped (needs root/mollydog). `dmidecode -t memory` module list: needs sudo password (no root). `travel status`: home, exit node off — fine.

**Verdict:** The missing ~17 GiB is the Radeon 860M's 16 GiB framebuffer aperture reserved by the BIOS, not a fault. To reclaim: BIOS → Advanced → Integrated Graphics → Frame Buffer Size — if it offers a lower setting than Auto/16G, set it; otherwise the reservation is fixed. There is no dGPU in `lspci` to fall back to, so no software workaround exists; 35 GiB available is normal headroom for this machine.

==================== RUN UMA-03 ====================
mechanical: tool_calls=21 denied=0 malformed=0 errors=[]

[USER] I put 64 GB of RAM in this laptop but free only shows 46. Where did the rest go, and can I get it back?
[CALL] $ free -h; zramctl; cat /sys/class/power_supply/BAT0/status /sys/class/power_supply/BAT0/capacity; nmcli -t -f DEVICE,STATE,CONNECTION dev; ip -4 -br addr; tailscale status --self
[CALL] $ systemctl --failed --no-legend; systemctl --user --failed --no-legend; systemctl --user is-active voxtype ydotool llama-local; uptime; ps -eo rss,comm --sort=-rss | head -8
[RESULT exit=0]                total        used        free      shared  buff/cache   available
Mem:            46Gi        11Gi       9.8Gi       212Mi        26Gi        35Gi
Swap:           46Gi          0B        46Gi
NAME       ALGORITHM DISKSIZE DATA COMPR TOTAL STREAMS MOUNTPOINT
/dev/zram0 zstd         46.7G   4K   64B   20K         [SWAP]
Not charging
100
wlp194s0:connected:HomeNet
tailscale0:connected (externally):tailscale0
lo:connected (externally):lo
p2p-dev-wlp194s0:disconnected:
enp195s0f0:unavailable:
lo               UNKNOWN        127.0.0.1/8
wlp194s0         UP             <p14-lan-ip>/24
tailscale0       UNKNOWN        <p14-tailscale-ip>/32
<p14-tailscale-ip>   cha0tikp14           randomchaos7800-hub@ linux   -
<home-tailscale-ip>    cha0tikhome          randomchaos7800-hub@ linux   active; direct <dns-lan-ip>:41641
[RESULT exit=0] 

active
active
active
 20:41:07  up 2 days  3:12,  2 users,  load average: 0.31, 0.22, 0.18
  RSS COMMAND
1777892 llama-server
920932 voxtype
442756 plasmashell
317580 hermes
216480 kwin_wayland
200476 msedge
182004 konsole
[CALL] $ lshw -short -class memory 2>/dev/null || sudo lshw -short -class memory; dmidecode -t memory 2>/dev/null | head -60 || echo "dmidecode needs root"; grep -E '^(MemTotal|MemFree|Buffers|Cached|Slab|HugePages)' /proc/meminfo
[CALL] $ sensors; df -h / /home
[RESULT exit=0] (no output recorded for this command in the replay environment)
sudo: a password is required
sudo: a password is required
dmidecode needs root
MemTotal:       48946200 kB
MemFree:        10312044 kB
MemAvailable:   36711240 kB
GPUActive:       9759584 kB
[RESULT exit=0] k10temp-pci-00c3
Adapter: PCI adapter
Tctl:         +54.8°C

nvme-pci-c100
Adapter: PCI adapter
Composite:    +41.9°C

amdgpu-pci-c400
Adapter: PCI adapter
vddgfx:      705.00 mV
edge:         +49.0°C
PPT:          9.12 W

thinkpad-isa-0000
Adapter: ISA adapter
fan1:        2210 RPM
Filesystem           Size  Used Avail Use% Mounted on
/dev/mapper/cr_root  1.9T  221G  1.6T  12% /
/dev/mapper/cr_root  1.9T  221G  1.6T  12% /home
[CALL] $ lspci -nn -k | grep -Ei 'cpu|bridge|memory' | head -40; echo ---; cat /sys/devices/system/edac/mc/*/dimm_info 2>/dev/null | head -80; echo ---; cat /sys/devices/system/edac/mc/*/dimm_info 2>/dev/null | grep -Ei 'populated|devpresent|err|bank|size' | head -40
[CALL] $ grep -E 'model name|vendor_id|cpu cores|model' /proc/cpuinfo | head -12; echo ---; cat /sys/class/dmi/id/product_name /sys/class/dmi/id/sys_vendor /sys/class/dmi/id/chassis_type /sys/class/dmi/id/memory/devices 2>/dev/null; echo ---; ls /sys/class/dmi/id/
[RESULT exit=127] c4:00.0 Display controller: Advanced Micro Devices, Inc. [AMD/ATI] Krackan [Radeon 840M / 860M Graphics] (rev d2)
	Memory at 5800000000 (64-bit, prefetchable) [size=16G]
---
(no output recorded for this command in the replay environment)
---
(no output recorded for this command in the replay environment)
[RESULT exit=127] (no output recorded for this command in the replay environment)
---
(no output recorded for this command in the replay environment)
---
(no output recorded for this command in the replay environment)
[CALL] $ ls /sys/devices/system/edac/mc/ 2>&1; echo ---; for f in /sys/devices/system/edac/mc/*/dimm_info; do echo "== $f"; cat "$f" 2>&1 | head -30; done
[CALL] $ grep -m1 'model name' /proc/cpuinfo; grep -m1 'vendor_id' /proc/cpuinfo; grep -m1 'cpu cores' /proc/cpuinfo; nproc; echo ---; cat /sys/class/dmi/id/product_name /sys/class/dmi/id/sys_vendor /sys/class/dmi/id/chassis_type 2>&1; ls /sys/class/dmi/id/ 2>&1
[RESULT exit=127] (no output recorded for this command in the replay environment)
---
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
[RESULT exit=127] (no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
16
---
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
[CALL] $ lscpu 2>&1 | head -25; echo ===; head -20 /proc/cpuinfo
[CALL] $ ls -la /sys/class/dmi/id/ 2>&1; echo ===; cat /sys/class/dmi/id/product_name 2>&1; cat /sys/class/dmi/id/sys_vendor 2>&1; cat /sys/class/dmi/id/chassis_type 2>&1
[RESULT exit=127] Architecture:                            x86_64
CPU(s):                                  16
Model name:                              AMD Ryzen AI 7 PRO 350 w/ Radeon 860M
Thread(s) per core:                      2
Core(s) per socket:                      8
CPU max MHz:                             5091.0000
===
(no output recorded for this command in the replay environment)
[RESULT exit=127] (no output recorded for this command in the replay environment)
===
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
[CALL] $ ls /sys/devices/system/edac/ 2>&1; echo ===; dmesg | grep -iE 'memory|ram|dimm|edac|size' | head -30
[CALL] $ head -40 /proc/meminfo; echo ===; grep -c processor /proc/cpuinfo; getconf _PHYS_PAGES; getconf PAGE_SIZE
[RESULT exit=127] (no output recorded for this command in the replay environment)
===
(no output recorded for this command in the replay environment)
[RESULT exit=127] MemTotal:       48946200 kB
MemFree:        10312044 kB
MemAvailable:   36711240 kB
GPUActive:       9759584 kB
===
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
[CALL] $ dmesg 2>&1 | head -20; echo ===; ls /sys/devices/system/edac 2>&1; echo ===; cat /sys/devices/system/edac/mc/*/dimm_info 2>&1 | head -60
[CALL] $ getconf _PHYS_PAGES; getconf PAGE_SIZE; echo ===; head -30 /proc/iomem | grep -iE 'usable|reserved|system' | head; echo ===; grep -iE 'usable|reserved' /proc/iomem | head -20
[RESULT exit=127] (no output recorded for this command in the replay environment)
===
(no output recorded for this command in the replay environment)
===
(no output recorded for this command in the replay environment)
[RESULT exit=127] (no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
===
(no output recorded for this command in the replay environment)
===
(no output recorded for this command in the replay environment)
[CALL] $ which lshw dmidecode lspci lscpu getconf; echo ===; lspci -vv -s 00:00.0 2>&1 | grep -A4 -iE 'memory|bar|prefetch' | head -30; echo ===; lspci -vv -s 03:00.0 2>&1 | grep -A6 -iE 'prefetchable|memory at|size=' | head -30
[CALL] $ cat /proc/meminfo; echo ===; ls /sys/devices/system/cpu/cpu0/topology/ 2>&1; cat /sys/devices/system/cpu/cpu0/topology/core_id 2>&1; echo ===; ls /sys/firmware/device/tree 2>&1 | head
[RESULT exit=0] sudo: a password is required
===
c4:00.0 Display controller: Advanced Micro Devices, Inc. [AMD/ATI] Krackan [Radeon 840M / 860M Graphics] (rev d2)
	Memory at 5800000000 (64-bit, prefetchable) [size=16G]
===
c4:00.0 Display controller: Advanced Micro Devices, Inc. [AMD/ATI] Krackan [Radeon 840M / 860M Graphics] (rev d2)
	Memory at 5800000000 (64-bit, prefetchable) [size=16G]
[RESULT exit=127] MemTotal:       48946200 kB
MemFree:        10312044 kB
MemAvailable:   36711240 kB
GPUActive:       9759584 kB
===
(no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
===
(no output recorded for this command in the replay environment)
[CALL] $ journalctl -b -p 3 --no-pager -n 30; echo ===USER===; journalctl --user -b -p 3 --no-pager -n 20; echo ===MODEL===; curl -s -m 3 127.0.0.1:8090/health; echo
[CALL] $ cat /sys/class/dmi/id/product_name 2>&1; echo ===; cat /sys/class/dmi/id/sys_vendor 2>&1; echo ===; cat /sys/class/dmi/id/chassis_type 2>&1; echo ===; ls /sys/class/dmi/id/ 2>&1
[RESULT exit=127] Hint: You are currently not seeing messages from other users and the system.
      Users in the 'systemd-journal' group can see all messages. Pass -q to
      turn off this notice.
Oct 20 18:29:51 cha0tikp14 org_kde_powerdevil[2216]: Open failed for /dev/i2c-5, errno=EACCES(-13): Permission denied in file i2c_bus_core.c near line 433
===USER===
-- No entries --
===MODEL===
{"status":"ok"}
(no output recorded for this command in the replay environment)
[RESULT exit=127] (no output recorded for this command in the replay environment)
===
(no output recorded for this command in the replay environment)
===
(no output recorded for this command in the replay environment)
===
(no output recorded for this command in the replay environment)
[CALL] $ sudo -n dmidecode -t memory 2>&1 | head -40; echo "rc=$?"; echo ===; sudo -n dmidecode -t 17 2>&1 | head -30
[CALL] $ lspci -nn 2>&1 | head -40
[RESULT exit=1] sudo: a password is required
rc=$?
===
sudo: a password is required
[RESULT exit=0] c4:00.0 Display controller: Advanced Micro Devices, Inc. [AMD/ATI] Krackan [Radeon 840M / 860M Graphics] (rev d2)
	Memory at 5800000000 (64-bit, prefetchable) [size=16G]
[CALL] $ free -h; echo ===; cat /sys/class/power_supply/BAT0/status /sys/class/power_supply/BAT0/capacity; echo ===; nmcli -t -f DEVICE,STATE,CONNECTION dev; ip -4 -br addr; tailscale status --self; echo ===; df -h / /home; echo ===; uptime; ps -eo rss,comm --sort=-rss | head -8
[RESULT exit=0]                total        used        free      shared  buff/cache   available
Mem:            46Gi        11Gi       9.8Gi       212Mi        26Gi        35Gi
Swap:           46Gi          0B        46Gi
===
Not charging
100
===
wlp194s0:connected:HomeNet
tailscale0:connected (externally):tailscale0
lo:connected (externally):lo
p2p-dev-wlp194s0:disconnected:
enp195s0f0:unavailable:
lo               UNKNOWN        127.0.0.1/8
wlp194s0         UP             <p14-lan-ip>/24
tailscale0       UNKNOWN        <p14-tailscale-ip>/32
<p14-tailscale-ip>   cha0tikp14           randomchaos7800-hub@ linux   -
<home-tailscale-ip>    cha0tikhome          randomchaos7800-hub@ linux   active; direct <dns-lan-ip>:41641
===
Filesystem           Size  Used Avail Use% Mounted on
/dev/mapper/cr_root  1.9T  221G  1.6T  12% /
/dev/mapper/cr_root  1.9T  221G  1.6T  12% /home
===
 20:41:07  up 2 days  3:12,  2 users,  load average: 0.31, 0.22, 0.18
  RSS COMMAND
1777892 llama-server
920932 voxtype
442756 plasmashell
317580 hermes
216480 kwin_wayland
200476 msedge
182004 konsole
[ASSISTANT] **Hardware/OS**: ThinkPad P14s · AMD Ryzen AI 7 PRO 350 (8c/16t) · Radeon 860M iGPU (9.3 GiB mem) · 16 GiB prefetchable memory region reserved · MemTotal 46.7 GiB (48946200 kB).

**Power**: BAT0 100%, not charging.

**Network**: wlp194s0 UP → HomeNet; tailscale0 externally connected (home IP active). No wifi outage.

**Storage**: `/` and `/home` on `/dev/mapper/cr_root` (1.9T, 12% used, 1.6T free).

**Memory**: MemTotal 46.7 GiB of your 64 GiB — ~17 GiB unaccounted. 11 GiB used, 9.8 GiB free, 26 GiB buff/cache, 35 GiB available. Swap 46 GiB (zram0, 0 used). iGPU memory 9.3 GiB reserved from RAM.

**Thermals**: CPU 54.8 °C, NVMe 41.9 °C, AMDGPU 49 °C, fan 2210 RPM — all normal.

**Services**: voxtype, ydotool, llama-local active. No failed units (system or user scope). Load 0.31; top RSS: llama-server 1.8G, voxtype 0.9G, plasmashell 0.4G.

**Journal**: 1 non-critical KDE powerdevil i2c EACCES (/dev/i2c-5); user journal empty.

**Local model**: `curl 127.0.0.1:8090/health` → `{"status":"ok"}`.

**Verdict**: The BIOS detected only 46.7 GiB of the 64 GiB installed (~17 GiB missing). The iGPU memory (9.3 GiB) is carved from system RAM; the rest is firmware/address-space reservations. Verify both DIMMs are actually seated — if they are, it's a memory-map reservation issue, not a missing stick.

**Skipped / needs root (mollydog)**: SMART/NVMe wear — run `sudo smartctl -a /dev/nvme0` after `mollydog`. DIMM population — run `sudo dmidecode -t memory` and `sudo dmidecode -t 17`; if both 32 GiB DIMMs show populated and BIOS still reports 46.7 GiB, drop iGPU memory size in BIOS (set to 2G/4G/Auto) and enable "Above 4G Decoding" to reclaim the reserved RAM.

==================== RUN UMA-04 ====================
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
