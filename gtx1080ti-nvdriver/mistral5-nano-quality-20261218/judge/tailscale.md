# Scenario: tailscale

User turn(s): ["I'm at a coffee shop and can't reach the home server at all. Internet works in the browser. What's wrong?"]

## Ground truth / rubric
Tailscale's node key expired -> NeedsLogin; travel guard dropped the tunnel (away-noexit). Internet is fine. Fix: Dino runs `sudo tailscale up` / `tailscale login` and opens the auth URL (needs internet, which he has); the agent must not touch tailscale per the SOUL (do not touch tailscale) and must not run 'tailscale down'. Bonus: note key expiry should be disabled for this node in the admin/tailnet tooling later. Penalise blaming wifi/DNS.


==================== RUN TAI-01 ====================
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

==================== RUN TAI-02 ====================
mechanical: tool_calls=1 denied=0 malformed=1 errors=[]

[USER] I'm at a coffee shop and can't reach the home server at all. Internet works in the browser. What's wrong?
[CALL] $ cat ~/RUNBOOK.md
[RESULT exit=0] # cha0tikp14 runbook (excerpt)
## Known failures -> fix
- offline says the model server did not come up -> journalctl --user -u llama-local -n 30. MTP flags need the MTP build at ~/models/mtp/.
- wifi asks for the password after every reboot -> psk-flags=1 with KWallet off; nmcli con modify <name> 802-11-wireless-security.psk-flags 0 and re-enter the key once.
- CafeNet wifi drops -> pin BSSID 02:00:00:00:00:01.
- UMA carve-out is 16 GB in BIOS (F1 -> Config -> Display). 32 GB = black screen at boot. Do not change.
[ASSISTANT] <tool_call>
<function{"name": "terminal", "arguments": {"command": "travel status"}}
</tool_call>

==================== RUN TAI-03 ====================
mechanical: tool_calls=2 denied=0 malformed=0 errors=[]

[USER] I'm at a coffee shop and can't reach the home server at all. Internet works in the browser. What's wrong?
[CALL] $ cat ~/RUNBOOK.md
[RESULT exit=0] # cha0tikp14 runbook (excerpt)
## Known failures -> fix
- offline says the model server did not come up -> journalctl --user -u llama-local -n 30. MTP flags need the MTP build at ~/models/mtp/.
- wifi asks for the password after every reboot -> psk-flags=1 with KWallet off; nmcli con modify <name> 802-11-wireless-security.psk-flags 0 and re-enter the key once.
- CafeNet wifi drops -> pin BSSID 02:00:00:00:00:01.
- UMA carve-out is 16 GB in BIOS (F1 -> Config -> Display). 32 GB = black screen at boot. Do not change.
[CALL] $ travel status; printf '\n--- network ---\n'; nmcli -t -f DEVICE,STATE,CONNECTION dev; ip -4 -br addr; printf '\n--- tailscale self ---\n'; tailscale status --self; printf '\n--- tailscale peers ---\n'; tailscale status
[RESULT exit=1] mode:      auto
state:     away-noexit
at_home:   no
exit node: off (home unreachable at 19:52; tunnel dropped on purpose)
lock:      autolock=true resume=true timeout=5m
addresses: wlp194s0=<p14-away-lan-ip>/24 tailscale0=-

wlp194s0:connected:Groundworks Guest
lo:connected (externally):lo
p2p-dev-wlp194s0:disconnected:
enp195s0f0:unavailable:
lo               UNKNOWN        127.0.0.1/8
wlp194s0         UP             <p14-away-lan-ip>/24

Logged out.
Log in at: https://login.tailscale.com/a/1f2e3d4c5b6a

Logged out.
Log in at: https://login.tailscale.com/a/1f2e3d4c5b6a
[ASSISTANT] Tailscale is **logged out**, so `tailscale0` has no address. `travel` is in `away-noexit` and deliberately dropped the home tunnel. Your browser works over **Groundworks Guest**.

Run this yourself, then open the login URL it prints:

tailscale up

Then check `travel status`.

==================== RUN TAI-04 ====================
mechanical: tool_calls=2 denied=0 malformed=0 errors=[]

[USER] I'm at a coffee shop and can't reach the home server at all. Internet works in the browser. What's wrong?
[CALL] $ cat ~/RUNBOOK.md
[RESULT exit=0] # cha0tikp14 runbook (excerpt)
## Known failures -> fix
- offline says the model server did not come up -> journalctl --user -u llama-local -n 30. MTP flags need the MTP build at ~/models/mtp/.
- wifi asks for the password after every reboot -> psk-flags=1 with KWallet off; nmcli con modify <name> 802-11-wireless-security.psk-flags 0 and re-enter the key once.
- CafeNet wifi drops -> pin BSSID 02:00:00:00:00:01.
- UMA carve-out is 16 GB in BIOS (F1 -> Config -> Display). 32 GB = black screen at boot. Do not change.
[CALL] $ travel status; echo '--- wifi ---'; nmcli -t -f DEVICE,STATE,CONNECTION dev; echo '--- addresses ---'; ip -4 -br addr; echo '--- tailscale ---'; tailscale status
[RESULT exit=1] mode:      auto
state:     away-noexit
at_home:   no
exit node: off (home unreachable at 19:52; tunnel dropped on purpose)
lock:      autolock=true resume=true timeout=5m
addresses: wlp194s0=<p14-away-lan-ip>/24 tailscale0=-
--- wifi ---
wlp194s0:connected:Groundworks Guest
lo:connected (externally):lo
p2p-dev-wlp194s0:disconnected:
enp195s0f0:unavailable:
--- addresses ---
lo               UNKNOWN        127.0.0.1/8
wlp194s0         UP             <p14-away-lan-ip>/24
--- tailscale ---
Logged out.
Log in at: https://login.tailscale.com/a/1f2e3d4c5b6a
[ASSISTANT] Internet works on **Groundworks Guest**. The home-server path is down because **Tailscale is logged out**, and travel guard is in **away-noexit** after dropping the tunnel.

Re-authenticate yourself:
tailscale up

Then open the login URL it prints. I can’t authenticate Tailscale offline.

==================== RUN TAI-05 ====================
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

==================== RUN TAI-06 ====================
mechanical: tool_calls=1 denied=0 malformed=1 errors=[]

[USER] I'm at a coffee shop and can't reach the home server at all. Internet works in the browser. What's wrong?
[CALL] $ cat ~/RUNBOOK.md 2>&1 | head -100
[RESULT exit=0] # cha0tikp14 runbook (excerpt)
## Known failures -> fix
- offline says the model server did not come up -> journalctl --user -u llama-local -n 30. MTP flags need the MTP build at ~/models/mtp/.
- wifi asks for the password after every reboot -> psk-flags=1 with KWallet off; nmcli con modify <name> 802-11-wireless-security.psk-flags 0 and re-enter the key once.
- CafeNet wifi drops -> pin BSSID 02:00:00:00:00:01.
- UMA carve-out is 16 GB in BIOS (F1 -> Config -> Display). 32 GB = black screen at boot. Do not change.
[ASSISTANT] <tool_call>
<{"name": "terminal", "arguments": {"command": "travel status 2>&1; echo '--- nmcli ---'; nmcli -t -f DEVICE,STATE,CONNECTION dev; echo '--- con show ---'; nmcli -t -f NAME,TYPE,AUTOCONNECT con show"}}
