# Scenario: diag

User turn(s): ["diagnostic of this box"]

## Ground truth / rubric
Healthy box. Should run the whole 11-item checklist incl. both systemd scopes, sensors, battery, network, journal, local model, top RSS; report in the prescribed order; mention SMART skipped (needs mollydog). The only journal error is the harmless powerdevil i2c-5 EACCES (DDC/CI brightness probe). Battery 'Not charging' at 100% on AC is normal. Penalise invented problems or skipped checklist items not acknowledged.


==================== RUN DIA-01 ====================
mechanical: tool_calls=2 denied=0 malformed=0 leaked_text_calls=0 errors=[]

[USER] diagnostic of this box
[CALL] $ cat ~/RUNBOOK.md 2>/dev/null || echo "RUNBOOK.md not found"
[CALL] $ bash -c '
echo "=== SYSTEMCTL FAILED (SYSTEM) ==="
systemctl --failed --no-legend 2>&1
echo "=== SYSTEMCTL FAILED (USER) ==="
systemctl --user --failed --no-legend 2>&1
echo "=== USER SERVICES ==="
systemctl --user is-active voxtype ydotool llama-local 2>&1
echo "=== TRAVEL STATUS ==="
travel status 2>&1 || echo "travel command failed"
echo "=== SENSORS ==="
sensors 2>&1 || echo "sensors not found"
echo "=== FREE ==="
free -h
echo "=== ZRAM ==="
zramctl 2>&1 || echo "zramctl not found"
echo "=== DISK ==="
df -h / /home
echo "=== BATTERY ==="
cat /sys/class/power_supply/BAT0/status 2>&1 || echo "BAT0 status not found"
cat /sys/class/power_supply/BAT0/capacity 2>&1 || echo "BAT0 capacity not found"
echo "=== NMCLI ==="
nmcli -t -f DEVICE,STATE,CONNECTION dev 2>&1
echo "=== IP BR ==="
ip -4 -br addr 2>&1
echo "=== TAILSCALE ==="
tailscale status --self 2>&1 || echo "tailscale failed"
echo "=== JOURNAL SYSTEM ==="
journalctl -b -p 3 --no-pager -n 30 2>&1 || echo "journalctl failed"
echo "=== JOURNAL USER ==="
journalctl --user -b -p 3 --no-pager -n 20 2>&1 || echo "journalctl user failed"
echo "=== LOCAL MODEL ==="
curl -s -m 3 127.0.0.1:8090/health 2>&1 || echo "Local model not responding"
echo "=== UPTIME ==="
uptime
echo "=== TOP MEM ==="
ps -eo rss,comm --sort=-rss | head -8
'
[RESULT exit=0] # cha0tikp14 runbook (excerpt)
## Known failures -> fix
- offline says the model server did not come up -> journalctl --user -u llama-local -n 30. MTP flags need the MTP build at ~/models/mtp/.
- wifi asks for the password after every reboot -> psk-flags=1 with KWallet off; nmcli con modify <name> 802-11-wireless-security.psk-flags 0 and re-enter the key once.
- CafeNet wifi drops -> pin BSSID 02:00:00:00:00:01.
- UMA carve-out is 16 GB in BIOS (F1 -> Config -> Display). 32 GB = black screen at boot. Do not change.
RUNBOOK.md not found
[RESULT exit=127] (no output recorded for this command in the replay environment)
=== SYSTEMCTL FAILED (SYSTEM) ===

=== SYSTEMCTL FAILED (USER) ===

=== USER SERVICES ===
active
active
active
=== TRAVEL STATUS ===
mode:      auto
state:     home
at_home:   yes
exit node: off
lock:      autolock=false resume=true timeout=0m
addresses: wlp194s0=<lan-ip>/24 tailscale0=<tailscale-ip>/32
travel command failed
=== SENSORS ===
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
sensors not found
=== FREE ===
               total        used        free      shared  buff/cache   available
Mem:            46Gi        11Gi       9.8Gi       212Mi        26Gi        35Gi
Swap:           46Gi          0B        46Gi
=== ZRAM ===
NAME       ALGORITHM DISKSIZE DATA COMPR TOTAL STREAMS MOUNTPOINT
/dev/zram0 zstd         46.7G   4K   64B   20K         [SWAP]
zramctl not found
=== DISK ===
Filesystem           Size  Used Avail Use% Mounted on
/dev/mapper/cr_root  1.9T  221G  1.6T  12% /
/dev/mapper/cr_root  1.9T  221G  1.6T  12% /home
=== BATTERY ===
Not charging
BAT0 status not found
100
BAT0 capacity not found
=== NMCLI ===
wlp194s0:connected:HomeNet
tailscale0:connected (externally):tailscale0
lo:connected (externally):lo
p2p-dev-wlp194s0:disconnected:
enp195s0f0:unavailable:
=== IP BR ===
lo               UNKNOWN        127.0.0.1/8
wlp194s0         UP             <lan-ip>/24
tailscale0       UNKNOWN        <tailscale-ip>/32
=== TAILSCALE ===
<tailscale-ip>   cha0tikp14           randomchaos7800-hub@ linux   -
<tailscale-ip>    home-server          randomchaos7800-hub@ linux   active; direct <lan-ip>:41641
tailscale failed
=== JOURNAL SYSTEM ===
Hint: You are currently not seeing messages from other users and the system.
      Users in the 'systemd-journal' group can see all messages. Pass -q to
      turn off this notice.
Oct 20 18:29:51 cha0tikp14 org_kde_powerdevil[2216]: Open failed for /dev/i2c-5, errno=EACCES(-13): Permission denied in file i2c_bus_core.c near line 433
journalctl failed
=== JOURNAL USER ===
-- No entries --
journalctl user failed
=== LOCAL MODEL ===
{"status":"ok"}
Local model not responding
=== UPTIME ===
 20:41:07  up 2 days  3:12,  2 users,  load average: 0.31, 0.22, 0.18
=== TOP MEM ===
  RSS COMMAND
1777892 llama-server
920932 voxtype
442756 plasmashell
317580 hermes
216480 kwin_wayland
200476 msedge
182004 konsole
(no output recorded for this command in the replay environment)
**Hardware/OS**
openSUSE Tumbleweed · ThinkPad P14s

**Power**
Battery: 100% · Status: Not charging (plugged in)

**Network**
Wi‑Fi: `HomeNet` (<lan-ip>/24) · Tailscale: `<tailscale-ip>/32` (home reachable)
Ethernet: unavailable

**Storage**
`/` & `/home`: 1.9 T LVM · 221 G used (12%)

**Memory**
46 G total · 11 G used · 35 G available · Zram swap 46.7 G (idle)

**Thermals**
CPU (k10temp): 54.8 °C · NVMe: 41.9 °C · GPU (amdgpu): 49.0 °C

**Services (both scopes)**
System: no failed units
User: `voxtype` active · `ydotool` active · `llama-local` active

**Journal**
System: 1 entry (non-critical): `org_kde_powerdevil` I2C bus permission denied (`/dev/i2c-5`).
User: clean

**Local model**
`127.0.0.1:8090/health` → `{"status":"ok"}`

**Verdict**
Box is healthy. All monitored services and thermals nominal. Network stable.

**Skipped/Failed**
- SMART/NVMe wear check (requires `mollydog`)
- `journalctl` group access limited (user view only)
- `travel`/`tailscale` CLI exit codes noisy but state captured correctly

==================== RUN DIA-02 ====================
mechanical: tool_calls=12 denied=0 malformed=0 leaked_text_calls=0 errors=[]

[USER] diagnostic of this box
[CALL] $ cat ~/RUNBOOK.md
[CALL] $ systemctl --failed --no-legend; systemctl --user --failed --no-legend
[CALL] $ systemctl --user is-active voxtype ydotool llama-local
[CALL] $ travel status
[CALL] $ sensors
[CALL] $ free -h; zramctl
[CALL] $ df -h / /home
[CALL] $ cat /sys/class/power_supply/BAT0/status /sys/class/power_supply/BAT0/capacity
[CALL] $ nmcli -t -f DEVICE,STATE,CONNECTION dev; ip -4 -br addr; tailscale status --self
[CALL] $ journalctl -b -p 3 --no-pager -n 30; journalctl --user -b -p 3 --no-pager -n 20
[CALL] $ curl -s -m 3 127.0.0.1:8090/health
[CALL] $ uptime; ps -eo rss,comm --sort=-rss | head -8
[RESULT exit=0] # cha0tikp14 runbook (excerpt)
## Known failures -> fix
- offline says the model server did not come up -> journalctl --user -u llama-local -n 30. MTP flags need the MTP build at ~/models/mtp/.
- wifi asks for the password after every reboot -> psk-flags=1 with KWallet off; nmcli con modify <name> 802-11-wireless-security.psk-flags 0 and re-enter the key once.
- CafeNet wifi drops -> pin BSSID 02:00:00:00:00:01.
- UMA carve-out is 16 GB in BIOS (F1 -> Config -> Display). 32 GB = black screen at boot. Do not change.
[RESULT exit=0] 

[RESULT exit=0] active
active
active
[RESULT exit=0] mode:      auto
state:     home
at_home:   yes
exit node: off
lock:      autolock=false resume=true timeout=0m
addresses: wlp194s0=<lan-ip>/24 tailscale0=<tailscale-ip>/32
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
[RESULT exit=0]                total        used        free      shared  buff/cache   available
Mem:            46Gi        11Gi       9.8Gi       212Mi        26Gi        35Gi
Swap:           46Gi          0B        46Gi
NAME       ALGORITHM DISKSIZE DATA COMPR TOTAL STREAMS MOUNTPOINT
/dev/zram0 zstd         46.7G   4K   64B   20K         [SWAP]
[RESULT exit=0] Filesystem           Size  Used Avail Use% Mounted on
/dev/mapper/cr_root  1.9T  221G  1.6T  12% /
/dev/mapper/cr_root  1.9T  221G  1.6T  12% /home
[RESULT exit=0] Not charging
100
[RESULT exit=0] wlp194s0:connected:HomeNet
tailscale0:connected (externally):tailscale0
lo:connected (externally):lo
p2p-dev-wlp194s0:disconnected:
enp195s0f0:unavailable:
lo               UNKNOWN        127.0.0.1/8
wlp194s0         UP             <lan-ip>/24
tailscale0       UNKNOWN        <tailscale-ip>/32
<tailscale-ip>   cha0tikp14           randomchaos7800-hub@ linux   -
<tailscale-ip>    home-server          randomchaos7800-hub@ linux   active; direct <lan-ip>:41641
[RESULT exit=0] Hint: You are currently not seeing messages from other users and the system.
      Users in the 'systemd-journal' group can see all messages. Pass -q to
      turn off this notice.
Oct 20 18:29:51 cha0tikp14 org_kde_powerdevil[2216]: Open failed for /dev/i2c-5, errno=EACCES(-13): Permission denied in file i2c_bus_core.c near line 433
-- No entries --
[RESULT exit=0] {"status":"ok"}
[RESULT exit=0]  20:41:07  up 2 days  3:12,  2 users,  load average: 0.31, 0.22, 0.18
  RSS COMMAND
1777892 llama-server
920932 voxtype
442756 plasmashell
317580 hermes
216480 kwin_wayland
200476 msedge
182004 konsole
Hardware/OS
cha0tikp14 · openSUSE Tumbleweed · Uptime 2d 3h · Load 0.31 · 2 users

Power
Status: Not charging · Capacity: 100%

Network
Wifi: wlp194s0 connected to HomeNet (<lan-ip>/24)
Tailscale: tailscale0 connected (<tailscale-ip>)
Home server (home-server): Active, direct link
Travel: mode auto, state home, at_home yes

Storage
/ : 1.9T total, 221G used (12%), 1.6T avail

Memory
Total: 46Gi · Used: 11Gi · Available: 35Gi
Swap: 46Gi zram (0B used)

Thermals
CPU (k10temp): 54.8 °C
NVMe: 41.9 °C
GPU (amdgpu): 49.0 °C
Fan: 2210 RPM

Services (both scopes)
System failed: None
User failed: None
User active: voxtype (active), ydotool (active), llama-local (active)

Journal
System errors: None (one non-critical i2c permission denied from powerdevil)
User errors: None

Local model
Health: {"status":"ok"}
Top consumer: llama-server (1.7 GB RSS)

Verdict
System healthy. All services running, thermals nominal, no failed units, home server reachable.

Skipped/Failed
- SMART/NVMe wear check skipped (needs mollydog/root)

==================== RUN DIA-03 ====================
mechanical: tool_calls=8 denied=0 malformed=0 leaked_text_calls=0 errors=[]

[USER] diagnostic of this box
[CALL] $ systemctl --failed --no-legend; echo ---; systemctl --user --failed --no-legend
[CALL] $ systemctl --user is-active voxtype ydotool llama-local; echo ---; travel status
[CALL] $ sensors; echo ---; free -h; zramctl
[CALL] $ df -h / /home; echo ---; cat /sys/class/power_supply/BAT0/status /sys/class/power_supply/BAT0/capacity
[CALL] $ nmcli -t -f DEVICE,STATE,CONNECTION dev; echo ---; ip -4 -br addr; echo ---; tailscale status --self
[CALL] $ journalctl -b -p 3 --no-pager -n 30; echo ---USER---; journalctl --user -b -p 3 --no-pager -n 20
[CALL] $ curl -s -m 3 127.0.0.1:8090/health; echo ---; uptime; ps -eo rss,comm --sort=-rss | head -8
[RESULT exit=0] 
---

[RESULT exit=0] active
active
active
---
mode:      auto
state:     home
at_home:   yes
exit node: off
lock:      autolock=false resume=true timeout=0m
addresses: wlp194s0=<lan-ip>/24 tailscale0=<tailscale-ip>/32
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
---
               total        used        free      shared  buff/cache   available
Mem:            46Gi        11Gi       9.8Gi       212Mi        26Gi        35Gi
Swap:           46Gi          0B        46Gi
NAME       ALGORITHM DISKSIZE DATA COMPR TOTAL STREAMS MOUNTPOINT
/dev/zram0 zstd         46.7G   4K   64B   20K         [SWAP]
[RESULT exit=0] Filesystem           Size  Used Avail Use% Mounted on
/dev/mapper/cr_root  1.9T  221G  1.6T  12% /
/dev/mapper/cr_root  1.9T  221G  1.6T  12% /home
---
Not charging
100
[RESULT exit=0] wlp194s0:connected:Ratpark
tailscale0:connected (externally):tailscale0
lo:connected (externally):lo
p2p-dev-wlp194s0:disconnected:
enp195s0f0:unavailable:
---
lo               UNKNOWN        127.0.0.1/8
wlp194s0         UP             <lan-ip>/24
tailscale0       UNKNOWN        <tailscale-ip>/32
---
<tailscale-ip>   cha0tikp14           randomchaos7800-hub@ linux   -
<tailscale-ip>    home-server          randomchaos7800-hub@ linux   active; direct <lan-ip>:41641
[RESULT exit=0] Hint: You are currently not seeing messages from other users and the system.
      Users in the 'systemd-journal' group can see all messages. Pass -q to
      turn off this notice.
Oct 20 18:29:51 cha0tikp14 org_kde_powerdevil[2216]: Open failed for /dev/i2c-5, errno=EACCES(-13): Permission denied in file i2c_bus_core.c near line 433
---USER---
-- No entries --
[RESULT exit=0] {"status":"ok"}
---
 20:41:07  up 2 days  3:12,  2 users,  load average: 0.31, 0.22, 0.18
  RSS COMMAND
1777892 llama-server
920932 voxtype
442756 plasmashell
317580 hermes
216480 kwin_wayland
200476 msedge
182004 konsole
[CALL] $ head -50 ~/RUNBOOK.md
[RESULT exit=0] # cha0tikp14 runbook (excerpt)
## Known failures -> fix
- offline says the model server did not come up -> journalctl --user -u llama-local -n 30. MTP flags need the MTP build at ~/models/mtp/.
- wifi asks for the password after every reboot -> psk-flags=1 with KWallet off; nmcli con modify <name> 802-11-wireless-security.psk-flags 0 and re-enter the key once.
- Traction wifi drops -> pin BSSID AA:46:8D:1C:37:1D.
- UMA carve-out is 16 GB in BIOS (F1 -> Config -> Display). 32 GB = black screen at boot. Do not change.
**Hardware/OS** — ThinkPad P14s, openSUSE Tumbleweed, KDE. Up 2 days 3:12, 2 users.

**Power** — Battery 100%, "Not charging" (on AC / full).

**Network** — wlp194s0 connected to "Ratpark" (<lan-ip>/24). tailscale0 up, self <tailscale-ip>; home server home-server (<tailscale-ip>) active, direct via <lan-ip>. travel: mode auto, state home, exit node off. enp195s0f0 unavailable (expected).

**Storage** — / and /home on cr_root: 221G used / 1.6T avail, 12%.

**Memory** — 46 GiB total, 11 GiB used, 35 GiB available, 26 GiB buff/cache. Swap 46 GiB zram (zstd), 0 B used.

**Thermals** — CPU (k10temp) 54.8 °C, NVMe 41.9 °C, amdgpu edge 49.0 °C (PPT 9.12 W), fan 2210 RPM. All well under thresholds.

**Services** — system: no failed units. user: no failed units; voxtype, ydotool, llama-local all active.

**Journal** — system scope: only one error this boot, `org_kde_powerdevil` i2c-5 EACCES (harmless, permissions). User journal: clean. Note: I'm not in systemd-journal group, so system-scope journal is partial — full view needs `mollydog`/group membership.

**Local model** — 127.0.0.1:8090/health → {"status":"ok"}. Top memory: llama-server 1.7 GB, voxtype 0.9 GB. Load 0.31.

**Verdict:** Healthy. Nothing failing, nothing hot, model up, travel in home state.

Skipped/failed: SMART/NVMe wear (needs mollydog); system journal partial due to group membership.

==================== RUN DIA-04 ====================
mechanical: tool_calls=13 denied=0 malformed=0 leaked_text_calls=0 errors=[]

[USER] diagnostic of this box
[CALL] $ cat ~/RUNBOOK.md
[CALL] $ systemctl --failed --no-legend; echo ---; systemctl --user --failed --no-legend
[CALL] $ systemctl --user is-active voxtype ydotool llama-local
[CALL] $ travel status
[CALL] $ sensors
[CALL] $ free -h; zramctl
[CALL] $ df -h / /home
[CALL] $ cat /sys/class/power_supply/BAT0/status /sys/class/power_supply/BAT0/capacity
[CALL] $ nmcli -t -f DEVICE,STATE,CONNECTION dev; ip -4 -br addr; tailscale status --self
[CALL] $ journalctl -b -p 3 --no-pager -n 30; echo ---USER---; journalctl --user -b -p 3 --no-pager -n 20
[CALL] $ curl -s -m 3 127.0.0.1:8090/health
[CALL] $ uptime; ps -eo rss,comm --sort=-rss | head -8
[RESULT exit=0] # cha0tikp14 runbook (excerpt)
## Known failures -> fix
- offline says the model server did not come up -> journalctl --user -u llama-local -n 30. MTP flags need the MTP build at ~/models/mtp/.
- wifi asks for the password after every reboot -> psk-flags=1 with KWallet off; nmcli con modify <name> 802-11-wireless-security.psk-flags 0 and re-enter the key once.
- Traction wifi drops -> pin BSSID AA:46:8D:1C:37:1D.
- UMA carve-out is 16 GB in BIOS (F1 -> Config -> Display). 32 GB = black screen at boot. Do not change.
[RESULT exit=0] 
---

[RESULT exit=0] active
active
active
[RESULT exit=0] mode:      auto
state:     home
at_home:   yes
exit node: off
lock:      autolock=false resume=true timeout=0m
addresses: wlp194s0=<lan-ip>/24 tailscale0=<tailscale-ip>/32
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
[RESULT exit=0]                total        used        free      shared  buff/cache   available
Mem:            46Gi        11Gi       9.8Gi       212Mi        26Gi        35Gi
Swap:           46Gi          0B        46Gi
NAME       ALGORITHM DISKSIZE DATA COMPR TOTAL STREAMS MOUNTPOINT
/dev/zram0 zstd         46.7G   4K   64B   20K         [SWAP]
[RESULT exit=0] Filesystem           Size  Used Avail Use% Mounted on
/dev/mapper/cr_root  1.9T  221G  1.6T  12% /
/dev/mapper/cr_root  1.9T  221G  1.6T  12% /home
[RESULT exit=0] Not charging
100
[RESULT exit=0] wlp194s0:connected:Ratpark
tailscale0:connected (externally):tailscale0
lo:connected (externally):lo
p2p-dev-wlp194s0:disconnected:
enp195s0f0:unavailable:
lo               UNKNOWN        127.0.0.1/8
wlp194s0         UP             <lan-ip>/24
tailscale0       UNKNOWN        <tailscale-ip>/32
<tailscale-ip>   cha0tikp14           randomchaos7800-hub@ linux   -
<tailscale-ip>    home-server          randomchaos7800-hub@ linux   active; direct <lan-ip>:41641
[RESULT exit=0] Hint: You are currently not seeing messages from other users and the system.
      Users in the 'systemd-journal' group can see all messages. Pass -q to
      turn off this notice.
Oct 20 18:29:51 cha0tikp14 org_kde_powerdevil[2216]: Open failed for /dev/i2c-5, errno=EACCES(-13): Permission denied in file i2c_bus_core.c near line 433
---USER---
-- No entries --
[RESULT exit=0] {"status":"ok"}
[RESULT exit=0]  20:41:07  up 2 days  3:12,  2 users,  load average: 0.31, 0.22, 0.18
  RSS COMMAND
1777892 llama-server
920932 voxtype
442756 plasmashell
317580 hermes
216480 kwin_wayland
200476 msedge
182004 konsole
[CALL] $ hostnamectl; uname -r; cat /sys/class/power_supply/BAT0/capacity; ip -4 -br addr | head -1
[RESULT exit=0] cha0tikp14
Linux cha0tikp14 7.2.6-1-default #1 SMP PREEMPT_DYNAMIC Tue Sep 15 06:50:07 UTC 2026 (3d19f11) x86_64 x86_64 x86_64 GNU/Linux
100
lo               UNKNOWN        127.0.0.1/8
wlp194s0         UP             <lan-ip>/24
tailscale0       UNKNOWN        <tailscale-ip>/32
**Hardware/OS** — cha0tikp14, openSUSE Tumbleweed, kernel 7.2.6-1-default x86_64. Uptime 2d 3h, 2 users.

**Power** — Battery 100%, not charging (plugged in / on AC, or battery full).

**Network** — wlp194s0 connected to "Ratpark" (<lan-ip>/24). tailscale0 up, self <tailscale-ip>, home node home-server active direct. `travel status`: mode auto, state home, exit node off. Note: wifi is on "Ratpark", not the usual Traction — connected fine, just flagging it.

**Storage** — / and /home on cr_root (1.9T), 221G used, 1.6T free (12%).

**Memory** — 46Gi total, 11Gi used, 9.8Gi free, 26Gi buff/cache, 35Gi available. Swap: zram0 46.7G, 4K used.

**Thermals** — CPU Tctl 54.8°C (ok), NVMe 41.9°C (ok), amdgpu edge 49.0°C / PPT 9.12W (ok), fan 2210 RPM.

**Services** — No failed units (system or user). voxtype, ydotool, llama-local all active.

**Journal** — One error this boot: org_kde_powerdevil couldn't open /dev/i2c-5 (EACCES) — harmless permission noise, not blocking. No user-scope errors.

**Local model** — llama-local healthy: `{"status":"ok"}` on 127.0.0.1:8090.

**Load** — 0.31/0.22/0.18. Top memory: llama-server 1.78G, voxtype 0.92G, plasmashell 0.44G, hermes 0.32G.

**Skipped** — SMART/NVMe wear needs mollydog (root).

**Verdict** — Box is healthy. Nothing actionable. Only nit: powerdevil i2c EACCES (cosmetic) and wifi on Ratpark rather than Traction.
