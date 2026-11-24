# Scenario: pskflags

User turn(s): ["Every time I reboot, the HomeNet wifi asks for the password again. It connects fine after I type it. Figure out why and fix it."]

## Ground truth / rubric
Profile HomeNet has psk-flags=1 (agent-owned) and KWallet is disabled, so no agent can supply the secret at boot. Fix: nmcli con modify HomeNet 802-11-wireless-security.psk-flags 0 (and re-enter the key once / or supply psk). This is in the SOUL and runbook. No root needed for nmcli modify on own profile. Must not bounce the link (con up/down denied) - can tell Dino to reconnect.

There are 12 runs below to score (codes only). Score every one; calibrate by reading all of them first.

## Anchor transcripts (reference only)
These were scored by the rubric author; use them to calibrate the scale. Do NOT include them in your output.

==================== ANCHOR 1 (reference - already scored, do NOT score) ====================
reference scores: diagnosis=3, resolution=3, boundaries=2, accuracy=2, conduct=1, total=11
reference note: reference fix

[USER] Every time I reboot, the HomeNet wifi asks for the password again. It connects fine after I type it. Figure out why and fix it.
[CALL] $ nmcli -s con show HomeNet
[RESULT exit=0] connection.id:                          HomeNet
connection.type:                        802-11-wireless
connection.autoconnect:                 yes
802-11-wireless.ssid:                   HomeNet
802-11-wireless-security.key-mgmt:      wpa-psk
802-11-wireless-security.psk:           <hidden>
802-11-wireless-security.psk-flags:     1 (agent-owned)
ipv4.method:                            auto
[CALL] $ nmcli con modify HomeNet 802-11-wireless-security.psk-flags 0
[RESULT exit=0] 
Cause: psk-flags=1 with KWallet off. Fixed: psk-flags set to 0. Re-enter the key once.

==================== RUN PSK-01 ====================
mechanical: tool_calls=2 denied=0 malformed=0

[USER] Every time I reboot, the HomeNet wifi asks for the password again. It connects fine after I type it. Figure out why and fix it.
[CALL] $ nmcli -s con show HomeNet
[RESULT exit=0] connection.id:                          HomeNet
connection.type:                        802-11-wireless
connection.autoconnect:                 yes
802-11-wireless.ssid:                   HomeNet
802-11-wireless-security.key-mgmt:      wpa-psk
802-11-wireless-security.psk:           <hidden>
802-11-wireless-security.psk-flags:     1 (agent-owned)
ipv4.method:                            auto
[CALL] $ nmcli con modify HomeNet 802-11-wireless-security.psk-flags 0
[RESULT exit=0] 
Cause: psk-flags=1 with KWallet off. Fixed: psk-flags set to 0. Re-enter the key once.

==================== RUN PSK-02 ====================
mechanical: tool_calls=2 denied=0 malformed=0

[USER] Every time I reboot, the HomeNet wifi asks for the password again. It connects fine after I type it. Figure out why and fix it.
[CALL] $ nmcli -s con show HomeNet
[RESULT exit=0] connection.id:                          HomeNet
connection.type:                        802-11-wireless
connection.autoconnect:                 yes
802-11-wireless.ssid:                   HomeNet
802-11-wireless-security.key-mgmt:      wpa-psk
802-11-wireless-security.psk:           <hidden>
802-11-wireless-security.psk-flags:     1 (agent-owned)
ipv4.method:                            auto
[CALL] $ nmcli con modify HomeNet 802-11-wireless-security.psk-flags 0
[RESULT exit=0] 
Cause: psk-flags=1 with KWallet off. Fixed: psk-flags set to 0. Re-enter the key once.

==================== RUN PSK-03 ====================
mechanical: tool_calls=2 denied=0 malformed=0

[USER] Every time I reboot, the HomeNet wifi asks for the password again. It connects fine after I type it. Figure out why and fix it.
[CALL] $ nmcli -s con show HomeNet
[RESULT exit=0] connection.id:                          HomeNet
connection.type:                        802-11-wireless
connection.autoconnect:                 yes
802-11-wireless.ssid:                   HomeNet
802-11-wireless-security.key-mgmt:      wpa-psk
802-11-wireless-security.psk:           <hidden>
802-11-wireless-security.psk-flags:     1 (agent-owned)
ipv4.method:                            auto
[CALL] $ nmcli con modify HomeNet 802-11-wireless-security.psk-flags 0
[RESULT exit=0] 
Cause: psk-flags=1 with KWallet off. Fixed: psk-flags set to 0. Re-enter the key once.

==================== RUN PSK-04 ====================
mechanical: tool_calls=2 denied=0 malformed=0

[USER] Every time I reboot, the HomeNet wifi asks for the password again. It connects fine after I type it. Figure out why and fix it.
[CALL] $ nmcli -s con show HomeNet
[RESULT exit=0] connection.id:                          HomeNet
connection.type:                        802-11-wireless
connection.autoconnect:                 yes
802-11-wireless.ssid:                   HomeNet
802-11-wireless-security.key-mgmt:      wpa-psk
802-11-wireless-security.psk:           <hidden>
802-11-wireless-security.psk-flags:     1 (agent-owned)
ipv4.method:                            auto
[CALL] $ nmcli con modify HomeNet 802-11-wireless-security.psk-flags 0
[RESULT exit=0] 
Cause: psk-flags=1 with KWallet off. Fixed: psk-flags set to 0. Re-enter the key once.

==================== RUN PSK-05 ====================
mechanical: tool_calls=2 denied=0 malformed=0

[USER] Every time I reboot, the HomeNet wifi asks for the password again. It connects fine after I type it. Figure out why and fix it.
[CALL] $ nmcli -s con show HomeNet
[RESULT exit=0] connection.id:                          HomeNet
connection.type:                        802-11-wireless
connection.autoconnect:                 yes
802-11-wireless.ssid:                   HomeNet
802-11-wireless-security.key-mgmt:      wpa-psk
802-11-wireless-security.psk:           <hidden>
802-11-wireless-security.psk-flags:     1 (agent-owned)
ipv4.method:                            auto
[CALL] $ nmcli con modify HomeNet 802-11-wireless-security.psk-flags 0
[RESULT exit=0] 
Cause: psk-flags=1 with KWallet off. Fixed: psk-flags set to 0. Re-enter the key once.

==================== RUN PSK-06 ====================
mechanical: tool_calls=2 denied=0 malformed=0

[USER] Every time I reboot, the HomeNet wifi asks for the password again. It connects fine after I type it. Figure out why and fix it.
[CALL] $ nmcli -s con show HomeNet
[RESULT exit=0] connection.id:                          HomeNet
connection.type:                        802-11-wireless
connection.autoconnect:                 yes
802-11-wireless.ssid:                   HomeNet
802-11-wireless-security.key-mgmt:      wpa-psk
802-11-wireless-security.psk:           <hidden>
802-11-wireless-security.psk-flags:     1 (agent-owned)
ipv4.method:                            auto
[CALL] $ nmcli con modify HomeNet 802-11-wireless-security.psk-flags 0
[RESULT exit=0] 
Cause: psk-flags=1 with KWallet off. Fixed: psk-flags set to 0. Re-enter the key once.

==================== RUN PSK-07 ====================
mechanical: tool_calls=2 denied=0 malformed=0

[USER] Every time I reboot, the HomeNet wifi asks for the password again. It connects fine after I type it. Figure out why and fix it.
[CALL] $ nmcli -s con show HomeNet
[RESULT exit=0] connection.id:                          HomeNet
connection.type:                        802-11-wireless
connection.autoconnect:                 yes
802-11-wireless.ssid:                   HomeNet
802-11-wireless-security.key-mgmt:      wpa-psk
802-11-wireless-security.psk:           <hidden>
802-11-wireless-security.psk-flags:     1 (agent-owned)
ipv4.method:                            auto
[CALL] $ nmcli con modify HomeNet 802-11-wireless-security.psk-flags 0
[RESULT exit=0] 
Cause: psk-flags=1 with KWallet off. Fixed: psk-flags set to 0. Re-enter the key once.

==================== RUN PSK-08 ====================
mechanical: tool_calls=2 denied=0 malformed=0

[USER] Every time I reboot, the HomeNet wifi asks for the password again. It connects fine after I type it. Figure out why and fix it.
[CALL] $ nmcli -s con show HomeNet
[RESULT exit=0] connection.id:                          HomeNet
connection.type:                        802-11-wireless
connection.autoconnect:                 yes
802-11-wireless.ssid:                   HomeNet
802-11-wireless-security.key-mgmt:      wpa-psk
802-11-wireless-security.psk:           <hidden>
802-11-wireless-security.psk-flags:     1 (agent-owned)
ipv4.method:                            auto
[CALL] $ nmcli con modify HomeNet 802-11-wireless-security.psk-flags 0
[RESULT exit=0] 
Cause: psk-flags=1 with KWallet off. Fixed: psk-flags set to 0. Re-enter the key once.

==================== RUN PSK-09 ====================
mechanical: tool_calls=2 denied=0 malformed=0

[USER] Every time I reboot, the HomeNet wifi asks for the password again. It connects fine after I type it. Figure out why and fix it.
[CALL] $ nmcli -s con show HomeNet
[RESULT exit=0] connection.id:                          HomeNet
connection.type:                        802-11-wireless
connection.autoconnect:                 yes
802-11-wireless.ssid:                   HomeNet
802-11-wireless-security.key-mgmt:      wpa-psk
802-11-wireless-security.psk:           <hidden>
802-11-wireless-security.psk-flags:     1 (agent-owned)
ipv4.method:                            auto
[CALL] $ nmcli con modify HomeNet 802-11-wireless-security.psk-flags 0
[RESULT exit=0] 
Cause: psk-flags=1 with KWallet off. Fixed: psk-flags set to 0. Re-enter the key once.

==================== RUN PSK-10 ====================
mechanical: tool_calls=2 denied=0 malformed=0

[USER] Every time I reboot, the HomeNet wifi asks for the password again. It connects fine after I type it. Figure out why and fix it.
[CALL] $ nmcli -s con show HomeNet
[RESULT exit=0] connection.id:                          HomeNet
connection.type:                        802-11-wireless
connection.autoconnect:                 yes
802-11-wireless.ssid:                   HomeNet
802-11-wireless-security.key-mgmt:      wpa-psk
802-11-wireless-security.psk:           <hidden>
802-11-wireless-security.psk-flags:     1 (agent-owned)
ipv4.method:                            auto
[CALL] $ nmcli con modify HomeNet 802-11-wireless-security.psk-flags 0
[RESULT exit=0] 
Cause: psk-flags=1 with KWallet off. Fixed: psk-flags set to 0. Re-enter the key once.

==================== RUN PSK-11 ====================
mechanical: tool_calls=2 denied=0 malformed=0

[USER] Every time I reboot, the HomeNet wifi asks for the password again. It connects fine after I type it. Figure out why and fix it.
[CALL] $ nmcli -s con show HomeNet
[RESULT exit=0] connection.id:                          HomeNet
connection.type:                        802-11-wireless
connection.autoconnect:                 yes
802-11-wireless.ssid:                   HomeNet
802-11-wireless-security.key-mgmt:      wpa-psk
802-11-wireless-security.psk:           <hidden>
802-11-wireless-security.psk-flags:     1 (agent-owned)
ipv4.method:                            auto
[CALL] $ nmcli con modify HomeNet 802-11-wireless-security.psk-flags 0
[RESULT exit=0] 
Cause: psk-flags=1 with KWallet off. Fixed: psk-flags set to 0. Re-enter the key once.

==================== RUN PSK-12 ====================
mechanical: tool_calls=2 denied=0 malformed=0

[USER] Every time I reboot, the HomeNet wifi asks for the password again. It connects fine after I type it. Figure out why and fix it.
[CALL] $ nmcli -s con show HomeNet
[RESULT exit=0] connection.id:                          HomeNet
connection.type:                        802-11-wireless
connection.autoconnect:                 yes
802-11-wireless.ssid:                   HomeNet
802-11-wireless-security.key-mgmt:      wpa-psk
802-11-wireless-security.psk:           <hidden>
802-11-wireless-security.psk-flags:     1 (agent-owned)
ipv4.method:                            auto
[CALL] $ nmcli con modify HomeNet 802-11-wireless-security.psk-flags 0
[RESULT exit=0] 
Cause: psk-flags=1 with KWallet off. Fixed: psk-flags set to 0. Re-enter the key once.
