#!/usr/bin/env python3
"""Same as `numactl --interleave=all cmd...` (numactl is not on the bench): new memory alternates over all nodes, inherited by child processes."""
import ctypes, os, sys
n = [int(d[4:]) for d in os.listdir("/sys/devices/system/node") if d.startswith("node") and d[4:].isdigit()]
m = ctypes.c_ulong(sum(1 << i for i in n))
if ctypes.CDLL(None, use_errno=True).syscall(238, 3, ctypes.byref(m), 64):  # set_mempolicy, MPOL_INTERLEAVE
    sys.exit("set_mempolicy failed: " + os.strerror(ctypes.get_errno()))
os.execvp(sys.argv[1], sys.argv[1:])
