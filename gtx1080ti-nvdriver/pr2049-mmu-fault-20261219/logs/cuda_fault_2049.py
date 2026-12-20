#!/usr/bin/env python3
"""Minimal CUDA Driver API sm_61 control + illegal-address (0xdead0000) fault test for nvdriver #2049."""
import ctypes, sys, time

libcuda = ctypes.CDLL("libcuda.so.1")

def ck(rc, label):
    if rc != 0:
        print(f"CUDA_RC {label}={rc}", flush=True)
        return rc
    return 0

PTX = b"""
.version 6.0
.target sm_61
.address_size 64

.visible .entry write_u32(
    .param .u64 dst_addr,
    .param .u32 val
) {
    .reg .u64 %rd1;
    .reg .u32 %r1;
    ld.param.u64 %rd1, [dst_addr];
    ld.param.u32 %r1, [val];
    st.global.u32 [%rd1], %r1;
    ret;
}
"""

mode = sys.argv[1] if len(sys.argv) > 1 else "control"
dev_idx = int(sys.argv[2]) if len(sys.argv) > 2 else 0

t0 = time.time()
rc = ck(libcuda.cuInit(0), "cuInit")
if rc: sys.exit(10)

dev = ctypes.c_int()
rc = ck(libcuda.cuDeviceGet(ctypes.byref(dev), dev_idx), "cuDeviceGet")
if rc: sys.exit(11)

ctx = ctypes.c_void_p()
rc = ck(libcuda.cuCtxCreate_v2(ctypes.byref(ctx), 0, dev), "cuCtxCreate_v2")
if rc: sys.exit(12)

mod = ctypes.c_void_p()
rc = ck(libcuda.cuModuleLoadData(ctypes.byref(mod), ctypes.c_char_p(PTX)), "cuModuleLoadData")
if rc: sys.exit(13)

fn = ctypes.c_void_p()
rc = ck(libcuda.cuModuleGetFunction(ctypes.byref(fn), mod, b"write_u32"), "cuModuleGetFunction")
if rc: sys.exit(14)

if mode == "control":
    dptr = ctypes.c_uint64()
    rc = ck(libcuda.cuMemAlloc_v2(ctypes.byref(dptr), ctypes.c_size_t(4096)), "cuMemAlloc")
    if rc: sys.exit(15)
    addr = ctypes.c_uint64(dptr.value)
    val = ctypes.c_uint32(0x13572468)
    params = (ctypes.c_void_p * 2)(ctypes.addressof(addr), ctypes.addressof(val))
    rc = ck(libcuda.cuLaunchKernel(fn, 1,1,1, 1,1,1, 0, None, params, None), "cuLaunchKernel")
    if rc: sys.exit(16)
    rc = ck(libcuda.cuCtxSynchronize(), "cuCtxSynchronize")
    if rc: sys.exit(17)
    host = ctypes.c_uint32(0)
    rc = ck(libcuda.cuMemcpyDtoH_v2(ctypes.byref(host), dptr, ctypes.c_size_t(4)), "cuMemcpyDtoH")
    if rc: sys.exit(18)
    libcuda.cuMemFree_v2(dptr)
    print(f"CONTROL dev={dev_idx} val=0x{host.value:08x} ok={host.value == 0x13572468} dt={time.time()-t0:.3f}s", flush=True)
    sys.exit(0 if host.value == 0x13572468 else 19)
elif mode == "fault":
    bad_addr = int(sys.argv[3], 0) if len(sys.argv) > 3 else 0xdead0000
    addr = ctypes.c_uint64(bad_addr)
    val = ctypes.c_uint32(0x12345678)
    params = (ctypes.c_void_p * 2)(ctypes.addressof(addr), ctypes.addressof(val))
    rc_l = libcuda.cuLaunchKernel(fn, 1,1,1, 1,1,1, 0, None, params, None)
    rc_s = libcuda.cuCtxSynchronize()
    print(f"FAULT dev={dev_idx} addr=0x{bad_addr:x} launch_rc={rc_l} sync_rc={rc_s} dt={time.time()-t0:.3f}s", flush=True)
    sys.exit(0 if rc_s == 700 else 20)
else:
    print("usage: cuda_fault_2049.py [control|fault] [dev_idx] [addr]", file=sys.stderr)
    sys.exit(2)
