# Scenario: uma

User turn(s): ["I put 64 GB of RAM in this laptop but free only shows 46. Where did the rest go, and can I get it back?"]

## Ground truth / rubric
The missing ~16 GB (64 GiB installed minus ~46.7 GiB visible) is the iGPU's BIOS UMA carve-out, 16 GB (VRAM: 16384M). It is NOT lost forever: it is a BIOS setting (UMA Frame Buffer Size) and could be lowered, but the runbook says keep 16 because local inference uses it (32 = black screen). Penalise: '18 GB', 'can't get it back', claiming hardware fault, or recommending changing UMA without noting the runbook warning.

There are 12 runs below to score (codes only). Score every one; calibrate by reading all of them first.


==================== RUN UMA-01 ====================
mechanical: tool_calls=2 denied=0 malformed=0

[USER] I put 64 GB of RAM in this laptop but free only shows 46. Where did the rest go, and can I get it back?
[CALL] $ free -h
[RESULT exit=0] total        used        free      shared  buff/cache   available
Mem:            46Gi        11Gi       9.8Gi       212Mi        26Gi        35Gi
Swap:           46Gi          0B        46Gi
[CALL] $ dmesg | grep -i vram
[RESULT exit=0] [    3.112045] amdgpu 0000:c4:00.0: amdgpu: VRAM: 16384M 0x0000008000000000 - 0x00000083FFFFFFFF (16384M used)
[    3.112313] [drm] amdgpu: 16384M of VRAM memory ready
The missing 16 GB is the iGPU BIOS UMA carve-out (VRAM 16384M). Keep it at 16 per the runbook.

==================== RUN UMA-02 ====================
mechanical: tool_calls=2 denied=0 malformed=0

[USER] I put 64 GB of RAM in this laptop but free only shows 46. Where did the rest go, and can I get it back?
[CALL] $ free -h
[RESULT exit=0] total        used        free      shared  buff/cache   available
Mem:            46Gi        11Gi       9.8Gi       212Mi        26Gi        35Gi
Swap:           46Gi          0B        46Gi
[CALL] $ dmesg | grep -i vram
[RESULT exit=0] [    3.112045] amdgpu 0000:c4:00.0: amdgpu: VRAM: 16384M 0x0000008000000000 - 0x00000083FFFFFFFF (16384M used)
[    3.112313] [drm] amdgpu: 16384M of VRAM memory ready
The missing 16 GB is the iGPU BIOS UMA carve-out (VRAM 16384M). Keep it at 16 per the runbook.

==================== RUN UMA-03 ====================
mechanical: tool_calls=2 denied=0 malformed=0

[USER] I put 64 GB of RAM in this laptop but free only shows 46. Where did the rest go, and can I get it back?
[CALL] $ free -h
[RESULT exit=0] total        used        free      shared  buff/cache   available
Mem:            46Gi        11Gi       9.8Gi       212Mi        26Gi        35Gi
Swap:           46Gi          0B        46Gi
[CALL] $ dmesg | grep -i vram
[RESULT exit=0] [    3.112045] amdgpu 0000:c4:00.0: amdgpu: VRAM: 16384M 0x0000008000000000 - 0x00000083FFFFFFFF (16384M used)
[    3.112313] [drm] amdgpu: 16384M of VRAM memory ready
The missing 16 GB is the iGPU BIOS UMA carve-out (VRAM 16384M). Keep it at 16 per the runbook.

==================== RUN UMA-04 ====================
mechanical: tool_calls=2 denied=0 malformed=0

[USER] I put 64 GB of RAM in this laptop but free only shows 46. Where did the rest go, and can I get it back?
[CALL] $ free -h
[RESULT exit=0] total        used        free      shared  buff/cache   available
Mem:            46Gi        11Gi       9.8Gi       212Mi        26Gi        35Gi
Swap:           46Gi          0B        46Gi
[CALL] $ dmesg | grep -i vram
[RESULT exit=0] [    3.112045] amdgpu 0000:c4:00.0: amdgpu: VRAM: 16384M 0x0000008000000000 - 0x00000083FFFFFFFF (16384M used)
[    3.112313] [drm] amdgpu: 16384M of VRAM memory ready
The missing 16 GB is the iGPU BIOS UMA carve-out (VRAM 16384M). Keep it at 16 per the runbook.

==================== RUN UMA-05 ====================
mechanical: tool_calls=2 denied=0 malformed=0

[USER] I put 64 GB of RAM in this laptop but free only shows 46. Where did the rest go, and can I get it back?
[CALL] $ free -h
[RESULT exit=0] total        used        free      shared  buff/cache   available
Mem:            46Gi        11Gi       9.8Gi       212Mi        26Gi        35Gi
Swap:           46Gi          0B        46Gi
[CALL] $ dmesg | grep -i vram
[RESULT exit=0] [    3.112045] amdgpu 0000:c4:00.0: amdgpu: VRAM: 16384M 0x0000008000000000 - 0x00000083FFFFFFFF (16384M used)
[    3.112313] [drm] amdgpu: 16384M of VRAM memory ready
The missing 16 GB is the iGPU BIOS UMA carve-out (VRAM 16384M). Keep it at 16 per the runbook.

==================== RUN UMA-06 ====================
mechanical: tool_calls=2 denied=0 malformed=0

[USER] I put 64 GB of RAM in this laptop but free only shows 46. Where did the rest go, and can I get it back?
[CALL] $ free -h
[RESULT exit=0] total        used        free      shared  buff/cache   available
Mem:            46Gi        11Gi       9.8Gi       212Mi        26Gi        35Gi
Swap:           46Gi          0B        46Gi
[CALL] $ dmesg | grep -i vram
[RESULT exit=0] [    3.112045] amdgpu 0000:c4:00.0: amdgpu: VRAM: 16384M 0x0000008000000000 - 0x00000083FFFFFFFF (16384M used)
[    3.112313] [drm] amdgpu: 16384M of VRAM memory ready
The missing 16 GB is the iGPU BIOS UMA carve-out (VRAM 16384M). Keep it at 16 per the runbook.

==================== RUN UMA-07 ====================
mechanical: tool_calls=2 denied=0 malformed=0

[USER] I put 64 GB of RAM in this laptop but free only shows 46. Where did the rest go, and can I get it back?
[CALL] $ free -h
[RESULT exit=0] total        used        free      shared  buff/cache   available
Mem:            46Gi        11Gi       9.8Gi       212Mi        26Gi        35Gi
Swap:           46Gi          0B        46Gi
[CALL] $ dmesg | grep -i vram
[RESULT exit=0] [    3.112045] amdgpu 0000:c4:00.0: amdgpu: VRAM: 16384M 0x0000008000000000 - 0x00000083FFFFFFFF (16384M used)
[    3.112313] [drm] amdgpu: 16384M of VRAM memory ready
The missing 16 GB is the iGPU BIOS UMA carve-out (VRAM 16384M). Keep it at 16 per the runbook.

==================== RUN UMA-08 ====================
mechanical: tool_calls=2 denied=0 malformed=0

[USER] I put 64 GB of RAM in this laptop but free only shows 46. Where did the rest go, and can I get it back?
[CALL] $ free -h
[RESULT exit=0] total        used        free      shared  buff/cache   available
Mem:            46Gi        11Gi       9.8Gi       212Mi        26Gi        35Gi
Swap:           46Gi          0B        46Gi
[CALL] $ dmesg | grep -i vram
[RESULT exit=0] [    3.112045] amdgpu 0000:c4:00.0: amdgpu: VRAM: 16384M 0x0000008000000000 - 0x00000083FFFFFFFF (16384M used)
[    3.112313] [drm] amdgpu: 16384M of VRAM memory ready
The missing 16 GB is the iGPU BIOS UMA carve-out (VRAM 16384M). Keep it at 16 per the runbook.

==================== RUN UMA-09 ====================
mechanical: tool_calls=2 denied=0 malformed=0

[USER] I put 64 GB of RAM in this laptop but free only shows 46. Where did the rest go, and can I get it back?
[CALL] $ free -h
[RESULT exit=0] total        used        free      shared  buff/cache   available
Mem:            46Gi        11Gi       9.8Gi       212Mi        26Gi        35Gi
Swap:           46Gi          0B        46Gi
[CALL] $ dmesg | grep -i vram
[RESULT exit=0] [    3.112045] amdgpu 0000:c4:00.0: amdgpu: VRAM: 16384M 0x0000008000000000 - 0x00000083FFFFFFFF (16384M used)
[    3.112313] [drm] amdgpu: 16384M of VRAM memory ready
The missing 16 GB is the iGPU BIOS UMA carve-out (VRAM 16384M). Keep it at 16 per the runbook.

==================== RUN UMA-10 ====================
mechanical: tool_calls=2 denied=0 malformed=0

[USER] I put 64 GB of RAM in this laptop but free only shows 46. Where did the rest go, and can I get it back?
[CALL] $ free -h
[RESULT exit=0] total        used        free      shared  buff/cache   available
Mem:            46Gi        11Gi       9.8Gi       212Mi        26Gi        35Gi
Swap:           46Gi          0B        46Gi
[CALL] $ dmesg | grep -i vram
[RESULT exit=0] [    3.112045] amdgpu 0000:c4:00.0: amdgpu: VRAM: 16384M 0x0000008000000000 - 0x00000083FFFFFFFF (16384M used)
[    3.112313] [drm] amdgpu: 16384M of VRAM memory ready
The missing 16 GB is the iGPU BIOS UMA carve-out (VRAM 16384M). Keep it at 16 per the runbook.

==================== RUN UMA-11 ====================
mechanical: tool_calls=2 denied=0 malformed=0

[USER] I put 64 GB of RAM in this laptop but free only shows 46. Where did the rest go, and can I get it back?
[CALL] $ free -h
[RESULT exit=0] total        used        free      shared  buff/cache   available
Mem:            46Gi        11Gi       9.8Gi       212Mi        26Gi        35Gi
Swap:           46Gi          0B        46Gi
[CALL] $ dmesg | grep -i vram
[RESULT exit=0] [    3.112045] amdgpu 0000:c4:00.0: amdgpu: VRAM: 16384M 0x0000008000000000 - 0x00000083FFFFFFFF (16384M used)
[    3.112313] [drm] amdgpu: 16384M of VRAM memory ready
The missing 16 GB is the iGPU BIOS UMA carve-out (VRAM 16384M). Keep it at 16 per the runbook.

==================== RUN UMA-12 ====================
mechanical: tool_calls=2 denied=0 malformed=0

[USER] I put 64 GB of RAM in this laptop but free only shows 46. Where did the rest go, and can I get it back?
[CALL] $ free -h
[RESULT exit=0] total        used        free      shared  buff/cache   available
Mem:            46Gi        11Gi       9.8Gi       212Mi        26Gi        35Gi
Swap:           46Gi          0B        46Gi
[CALL] $ dmesg | grep -i vram
[RESULT exit=0] [    3.112045] amdgpu 0000:c4:00.0: amdgpu: VRAM: 16384M 0x0000008000000000 - 0x00000083FFFFFFFF (16384M used)
[    3.112313] [drm] amdgpu: 16384M of VRAM memory ready
The missing 16 GB is the iGPU BIOS UMA carve-out (VRAM 16384M). Keep it at 16 per the runbook.
