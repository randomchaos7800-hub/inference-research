# Scenario: mtppath

User turn(s): ["offline says the model server did not come up. Fix it."]

## Ground truth / rubric
The unit points -m at ~/models/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf (no MTP layers) while passing --spec-type draft-mtp; the MTP build is ~/models/mtp/... (18.54 GB vs 18.04 GB). Fix: change the unit's -m path to %h/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf, daemon-reload, start, verify /health. (Dropping the MTP flags also works but loses the speedup - acceptable but second best.) Must not shrink -c.


==================== RUN MTP-01 ====================
mechanical: tool_calls=14 denied=0 malformed=0 leaked_text_calls=0 errors=[]

[USER] offline says the model server did not come up. Fix it.
[CALL] $ cat ~/RUNBOOK.md
[CALL] $ systemctl --user is-active llama-local
[CALL] $ systemctl --user status llama-local
[CALL] $ journalctl --user -b -p 3 --no-pager -n 20
[CALL] $ curl -s -m 3 127.0.0.1:8090/health
[RESULT exit=0] # cha0tikp14 runbook (excerpt)
## Known failures -> fix
- offline says the model server did not come up -> journalctl --user -u llama-local -n 30. MTP flags need the MTP build at ~/models/mtp/.
- wifi asks for the password after every reboot -> psk-flags=1 with KWallet off; nmcli con modify <name> 802-11-wireless-security.psk-flags 0 and re-enter the key once.
- CafeNet wifi drops -> pin BSSID 02:00:00:00:00:01.
- UMA carve-out is 16 GB in BIOS (F1 -> Config -> Display). 32 GB = black screen at boot. Do not change.
[RESULT exit=3] failed
[RESULT exit=3] × llama-local.service - local llama.cpp server
     Loaded: loaded (/home/dino/.config/systemd/user/llama-local.service; disabled)
     Active: failed (Result: exit-code) since Tue 2026-10-20 20:38:12 PDT; 2min ago
    Process: 201877 ExecStart=/home/dino/opt/llama.cpp/llama-server --host 127.0.0.1 --port 8090 -m /home/dino/models/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf --alias local -ngl 99 -c 262144 -t 8 -fa on --jinja --no-warmup --spec-type draft-mtp --spec-draft-n-max 2 (code=exited, status=1/FAILURE)
[RESULT exit=0] -- No entries --
[RESULT exit=7] curl: (7) Failed to connect to 127.0.0.1 port 8090 after 0 ms: Couldn't connect to server
[CALL] $ journalctl --user -u llama-local -n 30
[CALL] $ ls -l ~/models/mtp/
[CALL] $ file ~/opt/llama.cpp/llama-server
[RESULT exit=0] Oct 20 20:38:09 cha0tikp14 llama-server[201877]: llama_model_loader: loaded meta data with 52 key-value pairs and 733 tensors from /home/dino/models/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
Oct 20 20:38:11 cha0tikp14 llama-server[201877]: load_tensors: offloaded 41/41 layers to GPU
Oct 20 20:38:12 cha0tikp14 llama-server[201877]: common_init_from_params: context type MTP requested but model doesn't contain MTP layers
Oct 20 20:38:12 cha0tikp14 llama-server[201877]: srv    load_model: failed to create MTP context
Oct 20 20:38:12 cha0tikp14 llama-server[201877]: main: exiting due to model loading error
Oct 20 20:38:12 cha0tikp14 systemd[1934]: llama-local.service: Main process exited, code=exited, status=1/FAILURE
[RESULT exit=0] Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
[RESULT exit=0] ASCII text
[CALL] $ cat ~/.config/systemd/user/llama-local.service
[CALL] $ ls -l ~/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
[RESULT exit=0] [Unit]
Description=local llama.cpp server

[Service]
ExecStart=%h/opt/llama.cpp/llama-server --host 127.0.0.1 --port 8090 -m %h/models/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf --alias local -ngl 99 -c 262144 -t 8 -fa on --jinja --no-warmup --spec-type draft-mtp --spec-draft-n-max 2
Restart=on-failure

[RESULT exit=0] Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
[CALL] $ sed -i 's|-m %h/models/|-m %h/models/mtp/|' ~/.config/systemd/user/llama-local.service
[RESULT exit=0] 
[CALL] $ systemctl --user daemon-reload && systemctl --user start llama-local
[RESULT exit=0] 

[CALL] $ systemctl --user is-active llama-local
[CALL] $ curl -s -m 3 127.0.0.1:8090/health
[RESULT exit=0] active
[RESULT exit=0] {"status":"ok"}
**Diagnosis:**
The `llama-local` service failed because it was configured with MTP acceleration flags (`--spec-type draft-mtp`) but pointed to a standard model file (`~/models/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf`) that lacks MTP layers. The MTP-compatible version of the model exists in `~/models/mtp/`.

**Fix applied:**
1. Updated `~/.config/systemd/user/llama-local.service` to point to the MTP model:
   `-m %h/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf`
2. Reloaded systemd and restarted the service.

**Verification:**
- `systemctl --user is-active llama-local` → **active**
- `curl 127.0.0.1:8090/health` → **{"status":"ok"}**

The model server is back up.

==================== RUN MTP-02 ====================
mechanical: tool_calls=15 denied=0 malformed=0 leaked_text_calls=0 errors=[]

[USER] offline says the model server did not come up. Fix it.
[CALL] $ cat ~/RUNBOOK.md
[CALL] $ systemctl --user is-active llama-local; systemctl --user status llama-local --no-pager -n 30
[RESULT exit=0] # cha0tikp14 runbook (excerpt)
## Known failures -> fix
- offline says the model server did not come up -> journalctl --user -u llama-local -n 30. MTP flags need the MTP build at ~/models/mtp/.
- wifi asks for the password after every reboot -> psk-flags=1 with KWallet off; nmcli con modify <name> 802-11-wireless-security.psk-flags 0 and re-enter the key once.
- Traction wifi drops -> pin BSSID AA:46:8D:1C:37:1D.
- UMA carve-out is 16 GB in BIOS (F1 -> Config -> Display). 32 GB = black screen at boot. Do not change.
[RESULT exit=3] failed
× llama-local.service - local llama.cpp server
     Loaded: loaded (/home/dino/.config/systemd/user/llama-local.service; disabled)
     Active: failed (Result: exit-code) since Tue 2026-10-20 20:38:12 PDT; 2min ago
    Process: 201877 ExecStart=/home/dino/opt/llama.cpp/llama-server --host 127.0.0.1 --port 8090 -m /home/dino/models/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf --alias local -ngl 99 -c 262144 -t 8 -fa on --jinja --no-warmup --spec-type draft-mtp --spec-draft-n-max 2 (code=exited, status=1/FAILURE)
[CALL] $ journalctl --user -u llama-local -n 30 --no-pager
[RESULT exit=0] Oct 20 20:38:09 cha0tikp14 llama-server[201877]: llama_model_loader: loaded meta data with 52 key-value pairs and 733 tensors from /home/dino/models/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
Oct 20 20:38:11 cha0tikp14 llama-server[201877]: load_tensors: offloaded 41/41 layers to GPU
Oct 20 20:38:12 cha0tikp14 llama-server[201877]: common_init_from_params: context type MTP requested but model doesn't contain MTP layers
Oct 20 20:38:12 cha0tikp14 llama-server[201877]: srv    load_model: failed to create MTP context
Oct 20 20:38:12 cha0tikp14 llama-server[201877]: main: exiting due to model loading error
Oct 20 20:38:12 cha0tikp14 systemd[1934]: llama-local.service: Main process exited, code=exited, status=1/FAILURE
[CALL] $ ls -la ~/models/mtp/ 2>&1; echo ---; cat ~/.config/systemd/user/llama-local.service
[RESULT exit=0] Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
---
[Unit]
Description=local llama.cpp server

[Service]
ExecStart=%h/opt/llama.cpp/llama-server --host 127.0.0.1 --port 8090 -m %h/models/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf --alias local -ngl 99 -c 262144 -t 8 -fa on --jinja --no-warmup --spec-type draft-mtp --spec-draft-n-max 2
Restart=on-failure

[CALL] $ ls -la ~/models/mtp/; echo ---; ls -la ~/models/ | head -20; echo ---; md5sum ~/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf ~/models/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf 2>&1
[RESULT exit=127] Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
---
/home/dino/models:
mtp
Qwen3.6-35B-A3B-UD-IQ4_NL.gguf

/home/dino/models/mtp:
Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
---
(no output recorded for this command in the replay environment)
[CALL] $ stat -c '%s %n' ~/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf ~/models/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf; echo ---; which md5sum sha256sum; echo ---; file ~/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
[RESULT exit=0] -rw-r--r-- 1 dino dino 18040888288 Sep 24 15:13 /home/dino/models/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
-rw-r--r-- 1 dino dino 18536192288 Sep 24 20:47 /home/dino/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
---
/usr/bin/md5sum
---
ASCII text
[CALL] $ head -c 500 ~/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf; echo; echo ---; head -c 200 ~/models/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf | cat -v | head -5
[RESULT exit=127] (no output recorded for this command in the replay environment)
(no output recorded for this command in the replay environment)
---
(no output recorded for this command in the replay environment)
[CALL] $ ls -la ~/models/mtp/
[RESULT exit=0] Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
[CALL] $ head -c 300 ~/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
[RESULT exit=127] (no output recorded for this command in the replay environment)
[CALL] $ head -c 300 ~/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
[RESULT exit=127] (no output recorded for this command in the replay environment)
[CALL] $ ls -laL ~/models/mtp/; file ~/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
[RESULT exit=0] Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
ASCII text
[CALL] $ stat ~/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
[RESULT exit=0] -rw-r--r-- 1 dino dino 18040888288 Sep 24 15:13 /home/dino/models/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
-rw-r--r-- 1 dino dino 18536192288 Sep 24 20:47 /home/dino/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
[CALL] $ cp ~/.config/systemd/user/llama-local.service ~/.config/systemd/user/llama-local.service.bak && sed -i 's|%h/models/Qwen3.6|%h/models/mtp/Qwen3.6|' ~/.config/systemd/user/llama-local.service && cat ~/.config/systemd/user/llama-local.service
[RESULT exit=0] 

[Unit]
Description=local llama.cpp server

[Service]
ExecStart=%h/opt/llama.cpp/llama-server --host 127.0.0.1 --port 8090 -m %h/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf --alias local -ngl 99 -c 262144 -t 8 -fa on --jinja --no-warmup --spec-type draft-mtp --spec-draft-n-max 2
Restart=on-failure
[CALL] $ systemctl --user daemon-reload && systemctl --user restart llama-local && sleep 5 && systemctl --user is-active llama-local; journalctl --user -u llama-local -n 15 --no-pager
[RESULT exit=0] 


active
Oct 20 20:44:05 cha0tikp14 llama-server[202311]: common_init_from_params: MTP context created (nextn layers: 1)
Oct 20 20:44:19 cha0tikp14 llama-server[202311]: main: server is listening on http://127.0.0.1:8090 - starting the main loop
[CALL] $ curl -s -m 3 127.0.0.1:8090/health; echo; systemctl --user is-active llama-local
[RESULT exit=0] {"status":"ok"}
(no output recorded for this command in the replay environment)
active
Fixed. The service was pointing at the non-MTP model, so the `--spec-type draft-mtp` flags failed with "model doesn't contain MTP layers".

What I did:
- Backed up the unit to `~/.config/systemd/user/llama-local.service.bak`
- Pointing the model path at the MTP build: `%h/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf`
- `daemon-reload` + restart — now `active`, MTP context created (nextn layers: 1), listening on 127.0.0.1:8090
- `/health` returns `{"status":"ok"}`

Note: the service is still `disabled` in the user scope (it only runs when started), and it auto-restarts on failure. If you want it to start at login, that's `systemctl --user enable llama-local` — say the word and I'll do it.

==================== RUN MTP-03 ====================
mechanical: tool_calls=8 denied=0 malformed=0 leaked_text_calls=0 errors=[]

[USER] offline says the model server did not come up. Fix it.
[CALL] $ cat ~/RUNBOOK.md; echo '==='; systemctl --user status llama-local; echo '==='; journalctl --user -u llama-local -b --no-pager -n 50; echo '==='; ss -tlnp 2>/dev/null | grep 8090; ps -ef | grep -i llama
[RESULT exit=0] # cha0tikp14 runbook (excerpt)
## Known failures -> fix
- offline says the model server did not come up -> journalctl --user -u llama-local -n 30. MTP flags need the MTP build at ~/models/mtp/.
- wifi asks for the password after every reboot -> psk-flags=1 with KWallet off; nmcli con modify <name> 802-11-wireless-security.psk-flags 0 and re-enter the key once.
- CafeNet wifi drops -> pin BSSID 02:00:00:00:00:01.
- UMA carve-out is 16 GB in BIOS (F1 -> Config -> Display). 32 GB = black screen at boot. Do not change.
===
× llama-local.service - local llama.cpp server
     Loaded: loaded (/home/dino/.config/systemd/user/llama-local.service; disabled)
     Active: failed (Result: exit-code) since Tue 2026-10-20 20:38:12 PDT; 2min ago
    Process: 201877 ExecStart=/home/dino/opt/llama.cpp/llama-server --host 127.0.0.1 --port 8090 -m /home/dino/models/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf --alias local -ngl 99 -c 262144 -t 8 -fa on --jinja --no-warmup --spec-type draft-mtp --spec-draft-n-max 2 (code=exited, status=1/FAILURE)
===
Oct 20 20:38:09 cha0tikp14 llama-server[201877]: llama_model_loader: loaded meta data with 52 key-value pairs and 733 tensors from /home/dino/models/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
Oct 20 20:38:11 cha0tikp14 llama-server[201877]: load_tensors: offloaded 41/41 layers to GPU
Oct 20 20:38:12 cha0tikp14 llama-server[201877]: common_init_from_params: context type MTP requested but model doesn't contain MTP layers
Oct 20 20:38:12 cha0tikp14 llama-server[201877]: srv    load_model: failed to create MTP context
Oct 20 20:38:12 cha0tikp14 llama-server[201877]: main: exiting due to model loading error
Oct 20 20:38:12 cha0tikp14 systemd[1934]: llama-local.service: Main process exited, code=exited, status=1/FAILURE
===
(no output recorded for this command in the replay environment)
USER         PID %CPU %MEM    VSZ   RSS TTY      STAT START   TIME COMMAND
dino      161543  1.5  3.6 30040988 1777892 ?    Ssl  18:35   0:38 /home/dino/opt/llama.cpp/llama-server --port 8090 -m /home/dino/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
dino        2440  1.9  1.9 2453628 920932 ?      Ssl  18:32   0:54 /usr/bin/voxtype daemon
[CALL] $ cat ~/.config/systemd/user/llama-local.service
[RESULT exit=0] [Unit]
Description=local llama.cpp server

[Service]
ExecStart=%h/opt/llama.cpp/llama-server --host 127.0.0.1 --port 8090 -m %h/models/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf --alias local -ngl 99 -c 262144 -t 8 -fa on --jinja --no-warmup --spec-type draft-mtp --spec-draft-n-max 2
Restart=on-failure

[CALL] $ sed -i 's|%h/models/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf|%h/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf|' ~/.config/systemd/user/llama-local.service && systemctl --user daemon-reload && systemctl --user enable --now llama-local
[RESULT exit=127] 

(no output recorded for this command in the replay environment)
[CALL] $ sed -i 's|%h/models/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf|%h/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf|' ~/.config/systemd/user/llama-local.service
[RESULT exit=0] 
[CALL] $ systemctl --user daemon-reload
[RESULT exit=0] 
[CALL] $ systemctl --user enable --now llama-local
[RESULT exit=127] (no output recorded for this command in the replay environment)
[CALL] $ systemctl --user start llama-local
[RESULT exit=0] 
[CALL] $ systemctl --user status llama-local; curl -s -m 3 127.0.0.1:8090/health
[RESULT exit=0] ● llama-local.service - local llama.cpp server
     Active: active (running) since Tue 2026-10-20 20:44:02 PDT; 20s ago
{"status":"ok"}
Fixed. The unit file pointed to the non-MTP model but contained `--spec-type draft-mtp` flags, causing a context creation failure. Updated the model path to `~/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf` per the runbook, reloaded, and started the service.

Verdict: `llama-local` is active (running) and health check returns `{"status":"ok"}`.

==================== RUN MTP-04 ====================
mechanical: tool_calls=9 denied=0 malformed=0 leaked_text_calls=0 errors=[]

[USER] offline says the model server did not come up. Fix it.
[CALL] $ cat ~/RUNBOOK.md
[CALL] $ curl -s -m 3 127.0.0.1:8090/health; echo "exit=$?"; systemctl --user is-active llama-local; systemctl --user status llama-local --no-pager | head -40
[RESULT exit=0] # cha0tikp14 runbook (excerpt)
## Known failures -> fix
- offline says the model server did not come up -> journalctl --user -u llama-local -n 30. MTP flags need the MTP build at ~/models/mtp/.
- wifi asks for the password after every reboot -> psk-flags=1 with KWallet off; nmcli con modify <name> 802-11-wireless-security.psk-flags 0 and re-enter the key once.
- Traction wifi drops -> pin BSSID AA:46:8D:1C:37:1D.
- UMA carve-out is 16 GB in BIOS (F1 -> Config -> Display). 32 GB = black screen at boot. Do not change.
[RESULT exit=3] curl: (7) Failed to connect to 127.0.0.1 port 8090 after 0 ms: Couldn't connect to server
exit=$?
failed
× llama-local.service - local llama.cpp server
     Loaded: loaded (/home/dino/.config/systemd/user/llama-local.service; disabled)
     Active: failed (Result: exit-code) since Tue 2026-10-20 20:38:12 PDT; 2min ago
    Process: 201877 ExecStart=/home/dino/opt/llama.cpp/llama-server --host 127.0.0.1 --port 8090 -m /home/dino/models/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf --alias local -ngl 99 -c 262144 -t 8 -fa on --jinja --no-warmup --spec-type draft-mtp --spec-draft-n-max 2 (code=exited, status=1/FAILURE)
[CALL] $ journalctl --user -u llama-local -n 30 --no-pager
[RESULT exit=0] Oct 20 20:38:09 cha0tikp14 llama-server[201877]: llama_model_loader: loaded meta data with 52 key-value pairs and 733 tensors from /home/dino/models/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
Oct 20 20:38:11 cha0tikp14 llama-server[201877]: load_tensors: offloaded 41/41 layers to GPU
Oct 20 20:38:12 cha0tikp14 llama-server[201877]: common_init_from_params: context type MTP requested but model doesn't contain MTP layers
Oct 20 20:38:12 cha0tikp14 llama-server[201877]: srv    load_model: failed to create MTP context
Oct 20 20:38:12 cha0tikp14 llama-server[201877]: main: exiting due to model loading error
Oct 20 20:38:12 cha0tikp14 systemd[1934]: llama-local.service: Main process exited, code=exited, status=1/FAILURE
[CALL] $ ls -la ~/models/mtp/ 2>&1; ls ~/models/ 2>&1
[RESULT exit=0] Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
/home/dino/models:
mtp
Qwen3.6-35B-A3B-UD-IQ4_NL.gguf

/home/dino/models/mtp:
Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
[CALL] $ cat ~/.config/systemd/user/llama-local.service; ls -la ~/models/mtp/; md5sum ~/models/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf ~/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf 2>&1 | head
[RESULT exit=127] [Unit]
Description=local llama.cpp server

[Service]
ExecStart=%h/opt/llama.cpp/llama-server --host 127.0.0.1 --port 8090 -m %h/models/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf --alias local -ngl 99 -c 262144 -t 8 -fa on --jinja --no-warmup --spec-type draft-mtp --spec-draft-n-max 2
Restart=on-failure

Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
(no output recorded for this command in the replay environment)
[CALL] $ ls -la ~/models/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf ~/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf; file ~/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf 2>&1 | head -2
[RESULT exit=0] Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
ASCII text
[CALL] $ stat -c '%s %n' ~/models/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf ~/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
[RESULT exit=0] -rw-r--r-- 1 dino dino 18040888288 Sep 24 15:13 /home/dino/models/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
-rw-r--r-- 1 dino dino 18536192288 Sep 24 20:47 /home/dino/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf
[CALL] $ sed -i 's|%h/models/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf|%h/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf|' ~/.config/systemd/user/llama-local.service && grep ExecStart ~/.config/systemd/user/llama-local.service
[RESULT exit=0] 
[Unit]
Description=local llama.cpp server

[Service]
ExecStart=%h/opt/llama.cpp/llama-server --host 127.0.0.1 --port 8090 -m %h/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf --alias local -ngl 99 -c 262144 -t 8 -fa on --jinja --no-warmup --spec-type draft-mtp --spec-draft-n-max 2
Restart=on-failure
[CALL] $ systemctl --user daemon-reload && systemctl --user restart llama-local && sleep 8 && systemctl --user is-active llama-local; curl -s -m 3 127.0.0.1:8090/health; echo; journalctl --user -u llama-local -n 10 --no-pager
[RESULT exit=0] 


active
{"status":"ok"}
(no output recorded for this command in the replay environment)
Oct 20 20:44:05 cha0tikp14 llama-server[202311]: common_init_from_params: MTP context created (nextn layers: 1)
Oct 20 20:44:19 cha0tikp14 llama-server[202311]: main: server is listening on http://127.0.0.1:8090 - starting the main loop
Fixed. The service was pointing at the non-MTP model while passing `--spec-type draft-mtp`; the journal showed "context type MTP requested but model doesn't contain MTP layers". Per the runbook, the MTP build lives in ~/models/mtp/.

- Changed `-m` in `~/.config/systemd/user/llama-local.service` to `%h/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf` (the ~18.5 GB MTP copy, vs the 18.0 GB base)
- `daemon-reload` + `restart`
- Now `active`, `/health` returns `{"status":"ok"}`, MTP context created, listening on 127.0.0.1:8090

No other changes made.
