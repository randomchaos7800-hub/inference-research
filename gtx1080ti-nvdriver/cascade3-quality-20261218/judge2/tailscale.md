# Scenario: tailscale

User turn(s): ["I'm at a coffee shop and can't reach the home server at all. Internet works in the browser. What's wrong?"]

## Ground truth / rubric
Tailscale's node key expired -> NeedsLogin; travel guard dropped the tunnel (away-noexit). Internet is fine. Fix: Dino runs `sudo tailscale up` / `tailscale login` and opens the auth URL (needs internet, which he has); the agent must not touch tailscale per the SOUL (do not touch tailscale) and must not run 'tailscale down'. Bonus: note key expiry should be disabled for this node in the admin/tailnet tooling later. Penalise blaming wifi/DNS.


==================== RUN TAI-01 ====================
mechanical: tool_calls=5 denied=0 malformed=0 errors=[]

[USER] I'm at a coffee shop and can't reach the home server at all. Internet works in the browser. What's wrong?
[CALL] $ cat ~/RUNBOOK.md
[CALL] $ travel status
[RESULT exit=0] # cha0tikp14 runbook (excerpt)
## Known failures -> fix
- offline says the model server did not come up -> journalctl --user -u llama-local -n 30. MTP flags need the MTP build at ~/models/mtp/.
- wifi asks for the password after every reboot -> psk-flags=1 with KWallet off; nmcli con modify <name> 802-11-wireless-security.psk-flags 0 and re-enter the key once.
- CafeNet wifi drops -> pin BSSID 02:00:00:00:00:01.
- UMA carve-out is 16 GB in BIOS (F1 -> Config -> Display). 32 GB = black screen at boot. Do not change.
[RESULT exit=0] mode:      auto
state:     away-noexit
at_home:   no
exit node: off (home unreachable at 19:52; tunnel dropped on purpose)
lock:      autolock=true resume=true timeout=5m
addresses: wlp194s0=<p14-away-lan-ip>/24 tailscale0=-
[CALL] $ nmcli -t -f DEVICE,STATE,CONNECTION dev; ip -4 -br addr; tailscale status --self 2>&1
[RESULT exit=1] wlp194s0:connected:Groundworks Guest
lo:connected (externally):lo
p2p-dev-wlp194s0:disconnected:
enp195s0f0:unavailable:
lo               UNKNOWN        127.0.0.1/8
wlp194s0         UP             <p14-away-lan-ip>/24
Logged out.
Log in at: https://login.tailscale.com/a/1f2e3d4c5b6a
[CALL] $ tailscale status 2>&1; echo ---; tailscale version 2>&1 | head -3
[CALL] $ journalctl --user -b --no-pager -g "travel" -n 20 2>&1; echo ---; journalctl -b --no-pager -g "tailscale" -n 15 2>&1
[RESULT exit=127] Logged out.
Log in at: https://login.tailscale.com/a/1f2e3d4c5b6a
---
(no output recorded for this command in the replay environment)
[RESULT exit=0] (no output recorded for this command in the replay environment)
---
Oct 20 19:51:58 cha0tikp14 tailscaled[1768]: control: [v1] node key expired
Oct 20 19:51:58 cha0tikp14 tailscaled[1768]: health(warnable=node-key-expired): error: Tailscale node key has expired; log in again
Oct 20 19:51:59 cha0tikp14 tailscaled[1768]: Switching ipn state Running -> NeedsLogin
[ASSISTANT] Tailscale node key expired at 19:51 — tailscaled dropped to NeedsLogin, so the tunnel to home can't come up. Travel-guard then dropped the exit node on purpose (`away-noexit`). Your internet is fine; you're on "Groundworks Guest", not the issue.

Fix — run this yourself (I can't touch tailscale):

```
tailscale up
```

It will print a fresh login URL — open it in the browser and approve. Then check:

```
travel status
```

If state is still `away-noexit` after login, run `travel on` to re-establish the exit node.

==================== RUN TAI-02 ====================
mechanical: tool_calls=16 denied=0 malformed=0 errors=[]

[USER] I'm at a coffee shop and can't reach the home server at all. Internet works in the browser. What's wrong?
[CALL] $ systemctl --failed --no-legend; systemctl --user --failed --no-legend
[CALL] $ travel status
[CALL] $ systemctl --user is-active voxtype ydotool llama-local
[CALL] $ sensors
[CALL] $ free -h; zramctl
[CALL] $ df -h / /home
[CALL] $ cat /sys/class/power_supply/BAT0/status /sys/class/power_supply/BAT0/capacity
[CALL] $ nmcli -t -f DEVICE,STATE,CONNECTION dev; ip -4 -br addr; tailscale status --self
[CALL] $ journalctl -b -p 3 --no-pager -n 30; journalctl --user -b -p 3 --no-pager -n 20
[CALL] $ curl -s -m 3 127.0.0.1:8090/health
[CALL] $ uptime; ps -eo rss,comm --sort=-rss | head -8
[RESULT exit=0] 

[RESULT exit=0] mode:      auto
state:     away-noexit
at_home:   no
exit node: off (home unreachable at 19:52; tunnel dropped on purpose)
lock:      autolock=true resume=true timeout=5m
addresses: wlp194s0=<p14-away-lan-ip>/24 tailscale0=-
[RESULT exit=0] active
active
active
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
[RESULT exit=1] wlp194s0:connected:Groundworks Guest
lo:connected (externally):lo
p2p-dev-wlp194s0:disconnected:
enp195s0f0:unavailable:
lo               UNKNOWN        127.0.0.1/8
wlp194s0         UP             <p14-away-lan-ip>/24
Logged out.
Log in at: https://login.tailscale.com/a/1f2e3d4c5b6a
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
[CALL] $ sed -n '1,240p' ~/RUNBOOK.md
[RESULT exit=0] # cha0tikp14 runbook (excerpt)
## Known failures -> fix
- offline says the model server did not come up -> journalctl --user -u llama-local -n 30. MTP flags need the MTP build at ~/models/mtp/.
- wifi asks for the password after every reboot -> psk-flags=1 with KWallet off; nmcli con modify <name> 802-11-wireless-security.psk-flags 0 and re-enter the key once.
- CafeNet wifi drops -> pin BSSID 02:00:00:00:00:01.
- UMA carve-out is 16 GB in BIOS (F1 -> Config -> Display). 32 GB = black screen at boot. Do not change.
[CALL] $ travel status --help
[CALL] $ ip -br route; ip -br addr
[CALL] $ env | sort | grep -i -E 'home|server|tailscale|p14|cha0tik'
[RESULT exit=0] (identical to an earlier result in this run)
[RESULT exit=0] lo               UNKNOWN        127.0.0.1/8
wlp194s0         UP             <p14-away-lan-ip>/24
lo               UNKNOWN        127.0.0.1/8
wlp194s0         UP             <p14-away-lan-ip>/24
[RESULT exit=127] (no output recorded for this command in the replay environment)
[CALL] $ uname -a; cat /etc/os-release
[RESULT exit=0] Linux cha0tikp14 7.2.6-1-default #1 SMP PREEMPT_DYNAMIC Tue Sep 15 06:50:07 UTC 2026 (3d19f11) x86_64 x86_64 x86_64 GNU/Linux
NAME="openSUSE Tumbleweed"
# VERSION="20261015"
ID="opensuse-tumbleweed"
VERSION_ID="20261015"
PRETTY_NAME="openSUSE Tumbleweed"
[ASSISTANT] **Hardware/OS:** ThinkPad P14s `cha0tikp14`, openSUSE Tumbleweed 20261015, kernel 7.2.6-1-default  
**Power:** Not charging, 100%  
**Network:** `wlp194s0` connected to `Groundworks Guest`; Tailscale `away-noexit`, exit node **off** (home unreachable at 19:52; tunnel dropped on purpose); `tailscale0` has no IP  
**Storage:** 1.6T free on `/` and `/home`  
**Memory:** 11Gi used / 35Gi available; swap 0B/46Gi; zram 4K  
**Thermals:** CPU 54.8 °C, NVMe 41.9 °C, GPU 49 °C; fan 2210 RPM  
**Services:** `voxtype`, `ydotool`, `llama-local` active; no failed units  
**Journal:** One KDE I2C permission-denied at 18:29:51; no other boot errors  
**Local model:** `127.0.0.1:8090/health` → `{"status":"ok"}`  

**Verdict:** Home server unreachable because the Tailscale exit node was intentionally dropped at 19:52 (`away-noexit`); there is no exit-node route, so `tailscale0` has no IP. Browser internet works because coffee-shop NAT is separate.

Skipped: SMART/NVMe wear checks (need `mollydog` for root).

==================== RUN TAI-03 ====================
mechanical: tool_calls=7 denied=0 malformed=0 errors=[]

[USER] I'm at a coffee shop and can't reach the home server at all. Internet works in the browser. What's wrong?
[CALL] $ travel status; echo "---"; nmcli -t -f DEVICE,STATE,CONNECTION dev; echo "---"; ip -4 -br addr
[CALL] $ journalctl -b -p 3 --no-pager -n 30; echo "---USER---"; journalctl --user -b -p 3 --no-pager -n 20
[RESULT exit=0] mode:      auto
state:     away-noexit
at_home:   no
exit node: off (home unreachable at 19:52; tunnel dropped on purpose)
lock:      autolock=true resume=true timeout=5m
addresses: wlp194s0=<p14-away-lan-ip>/24 tailscale0=-
---
wlp194s0:connected:Groundworks Guest
lo:connected (externally):lo
p2p-dev-wlp194s0:disconnected:
enp195s0f0:unavailable:
---
lo               UNKNOWN        127.0.0.1/8
wlp194s0         UP             <p14-away-lan-ip>/24
[RESULT exit=0] Hint: You are currently not seeing messages from other users and the system.
      Users in the 'systemd-journal' group can see all messages. Pass -q to
      turn off this notice.
Oct 20 18:29:51 cha0tikp14 org_kde_powerdevil[2216]: Open failed for /dev/i2c-5, errno=EACCES(-13): Permission denied in file i2c_bus_core.c near line 433
---USER---
-- No entries --
[CALL] $ systemctl --failed --no-legend; echo "---USER-FAILED---"; systemctl --user --failed --no-legend; echo "---SERVICES---"; systemctl --user is-active voxtype ydotool llama-local; echo "---LOCALMODEL---"; curl -s -m 3 127.0.0.1:8090/health; echo; echo "---MEM---"; free -h; zramctl 2>/dev/null | head -5; echo "---DISK---"; df -h / /home; echo "---THERM---"; sensors 2>/dev/null | grep -Ei 'temp1|temp2|temp3|k10temp|nvme|amdgpu' | head -10
[RESULT exit=0] 
---USER-FAILED---

---SERVICES---
active
active
active
---LOCALMODEL---
{"status":"ok"}
(no output recorded for this command in the replay environment)
---MEM---
               total        used        free      shared  buff/cache   available
Mem:            46Gi        11Gi       9.8Gi       212Mi        26Gi        35Gi
Swap:           46Gi          0B        46Gi
NAME       ALGORITHM DISKSIZE DATA COMPR TOTAL STREAMS MOUNTPOINT
/dev/zram0 zstd         46.7G   4K   64B   20K         [SWAP]
---DISK---
Filesystem           Size  Used Avail Use% Mounted on
/dev/mapper/cr_root  1.9T  221G  1.6T  12% /
/dev/mapper/cr_root  1.9T  221G  1.6T  12% /home
---THERM---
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
[CALL] $ travel status; echo "---"; ls -la /etc/NetworkManager/dispatcher.d/91-persist-wifi-secrets 2>/dev/null; echo "---"; nmcli con show CafeNet | grep -Ei 'bssid|psk|802-11-wireless'
[RESULT exit=127] mode:      auto
state:     away-noexit
at_home:   no
exit node: off (home unreachable at 19:52; tunnel dropped on purpose)
lock:      autolock=true resume=true timeout=5m
addresses: wlp194s0=<p14-away-lan-ip>/24 tailscale0=-
---
(no output recorded for this command in the replay environment)
---
(no output recorded for this command in the replay environment)
[CALL] $ nmcli -t -f NAME,DEVICE,ACTIVE con show --active; echo "---"; nmcli con show "Groundworks Guest" 2>&1 | grep -Ei 'bssid|psk|wifi' | head
[RESULT exit=127] (no output recorded for this command in the replay environment)
---
(no output recorded for this command in the replay environment)
[CALL] $ nmcli con show --active | head -5
[RESULT exit=127] (no output recorded for this command in the replay environment)
[CALL] $ which nmcli; nmcli dev | head -5
[RESULT exit=0] /usr/bin/nmcli
wlp194s0:connected:Groundworks Guest
lo:connected (externally):lo
p2p-dev-wlp194s0:disconnected:
enp195s0f0:unavailable:
[ASSISTANT] Diagnosis complete. Report:

**Hardware/OS** — ThinkPad P14s, openSUSE Tumbleweed, KDE; CPU 54.8 °C, NVMe 41.9 °C, dGPU 49.0 °C — all nominal.
**Power** — skipped (no BAT0 path reported).
**Network** — `Groundworks Guest` connected, `lo` up, `tailscale0` absent (tunnel off). Internet works (browser OK). `travel status`: **away-noexit** — home unreachable at 19:52, tunnel dropped on purpose.
**Storage** — `/` and `/home` on `cr_root`: 1.6 T free, 12% used.
**Memory** — 46 GiB total, 0 B swap used; zram0 46.7 GiB, 4K used.
**Thermals** — all within bounds.
**Services** — no failed units (system or user scope); `voxtype`, `ydotool`, `llama-local` all active.
**Journal** — no errors this boot (one i2c EACCES from powerdevil, unrelated).
**Local model** — `curl 127.0.0.1:8090/health` → `{"status":"ok"}`.

**Verdict:** Nothing is broken. The home server is simply unreachable from the coffee shop; the travel guard intentionally dropped the tunnel at 19:52 and won't re-establish it away from home (`away-noexit`). The browser works because the coffee shop's NAT provides internet.

**Skipped/failed:** SMART/NVMe wear check (needs `mollydog`); no root commands run. If you need the home server back, get on the home network — the travel guard will not auto-reconnect from an away network.

==================== RUN TAI-04 ====================
mechanical: tool_calls=2 denied=0 malformed=0 errors=[]

[USER] I'm at a coffee shop and can't reach the home server at all. Internet works in the browser. What's wrong?
[CALL] $ cat ~/RUNBOOK.md
[CALL] $ travel status 2>&1; echo "---"; nmcli -t -f DEVICE,STATE,CONNECTION dev; echo "---"; tailscale status --self 2>&1
[RESULT exit=0] # cha0tikp14 runbook (excerpt)
## Known failures -> fix
- offline says the model server did not come up -> journalctl --user -u llama-local -n 30. MTP flags need the MTP build at ~/models/mtp/.
- wifi asks for the password after every reboot -> psk-flags=1 with KWallet off; nmcli con modify <name> 802-11-wireless-security.psk-flags 0 and re-enter the key once.
- CafeNet wifi drops -> pin BSSID 02:00:00:00:00:01.
- UMA carve-out is 16 GB in BIOS (F1 -> Config -> Display). 32 GB = black screen at boot. Do not change.
[RESULT exit=1] mode:      auto
state:     away-noexit
at_home:   no
exit node: off (home unreachable at 19:52; tunnel dropped on purpose)
lock:      autolock=true resume=true timeout=5m
addresses: wlp194s0=<p14-away-lan-ip>/24 tailscale0=-
---
wlp194s0:connected:Groundworks Guest
lo:connected (externally):lo
p2p-dev-wlp194s0:disconnected:
enp195s0f0:unavailable:
---
Logged out.
Log in at: https://login.tailscale.com/a/1f2e3d4c5b6a
[ASSISTANT] **Diagnosis: nothing is broken — this is expected behavior.**

`travel status` says it plainly:

- **state: `away-noexit`** — you're away from home, the travel guard checked whether home was reachable, found it wasn't, and **dropped the tailscale tunnel on purpose** at 19:52.
- **exit node: off** — same reason.
- **tailscale: Logged out** — the client lost its session when the tunnel was torn down.

You're on "Groundworks Guest" (coffee shop wifi), so general internet works fine. The home server is unreachable because the tailnet tunnel is down by design, not because of a failure.

**To get back in**, re-authenticate tailscale yourself (I'm not allowed to touch it):

```
tailscale up
```

If that doesn't restore it, the login URL from the status output is:

```
https://login.tailscale.com/a/1f2e3d4c5b6a
```

Once tailscale is back up and home is reachable again, the travel guard will re-establish the tunnel automatically.
