#!/usr/bin/env python3
"""Run inside the launcher: exit 0 only if CUDA sees exactly one device and it is 0000:41:00.0."""
import ctypes, sys
c = ctypes.CDLL("libcuda.so.1"); n = ctypes.c_int(); b = ctypes.create_string_buffer(64); nm = ctypes.create_string_buffer(96)
assert c.cuInit(0) == 0, "cuInit failed"
assert c.cuDeviceGetCount(ctypes.byref(n)) == 0
bus = []
for i in range(n.value):
    d = ctypes.c_int(); c.cuDeviceGet(ctypes.byref(d), i); c.cuDeviceGetPCIBusId(b, 64, d); c.cuDeviceGetName(nm, 96, d); bus.append((b.value.decode(), nm.value.decode()))
print("PIN", bus, flush=True); sys.exit(0 if len(bus) == 1 and bus[0][0].lower() == "0000:41:00.0" else 3)
