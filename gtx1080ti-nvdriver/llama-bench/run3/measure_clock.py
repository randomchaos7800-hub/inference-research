import ctypes, sys
c = ctypes.CDLL("libcuda.so.1")
def chk(n, r):
    if r != 0:
        print(n, "FAILED ->", r)
        sys.exit(1)
PTX = b"""
.version 6.0
.target sm_61
.address_size 64
.visible .entry measure_clock(.param .u64 destination) {
  .reg .u64 addr, time_start, cycles_start, elapsed, cycles, answer;
  .reg .u32 remaining;
  .reg .pred done;
  ld.param.u64 addr, [destination];
  mov.u32 remaining, 1048576;
  mov.u64 time_start, %globaltimer;
  mov.u64 cycles_start, %clock64;
sample:
  mov.u64 elapsed, %globaltimer;
  sub.u64 elapsed, elapsed, time_start;
  setp.ge.u64 done, elapsed, 4000000;
  @done bra finish;
  sub.u32 remaining, remaining, 1;
  setp.eq.u32 done, remaining, 0;
  @!done bra sample;
finish:
  mov.u64 cycles, %clock64;
  sub.u64 cycles, cycles, cycles_start;
  mov.u64 answer, 42;
  st.global.u64 [addr], cycles;
  st.global.u64 [addr+8], elapsed;
  st.global.u64 [addr+16], answer;
  ret;
}
\0"""
chk("cuInit", c.cuInit(0))
d = ctypes.c_int()
chk("cuDeviceGet", c.cuDeviceGet(ctypes.byref(d), 0))
ctx = ctypes.c_void_p()
chk("cuCtxCreate", c.cuCtxCreate_v2(ctypes.byref(ctx), 0, d))
mod = ctypes.c_void_p()
chk("cuModuleLoadData", c.cuModuleLoadData(ctypes.byref(mod), PTX))
fn = ctypes.c_void_p()
chk("cuModuleGetFunction", c.cuModuleGetFunction(ctypes.byref(fn), mod, b"measure_clock"))
dst = ctypes.c_uint64()
chk("cuMemAlloc", c.cuMemAlloc_v2(ctypes.byref(dst), 24))
args = (ctypes.c_void_p * 1)(ctypes.addressof(dst))
buf = (ctypes.c_uint64 * 3)()
for i in range(5):
    chk("cuMemsetD8", c.cuMemsetD8_v2(dst, 0, 24))
    chk("cuLaunchKernel", c.cuLaunchKernel(fn, 1, 1, 1, 1, 1, 1, 0, None, args, None))
    chk("cuCtxSynchronize", c.cuCtxSynchronize())
    chk("cuMemcpyDtoH", c.cuMemcpyDtoH_v2(buf, dst, 24))
    mhz = buf[0] * 1000.0 / buf[1] if buf[1] else 0.0
    print(f"sample {i+1}: cycles={buf[0]} ns={buf[1]} MHz={mhz:.3f} ans={buf[2]}")
c.cuMemFree_v2(dst)
c.cuModuleUnload(mod)
c.cuCtxDestroy_v2(ctx)
