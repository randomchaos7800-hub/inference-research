import ctypes, sys, time

c = ctypes.CDLL("libcuda.so.1")
c.cuInit.argtypes = [ctypes.c_uint]
c.cuDeviceGet.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.c_int]
c.cuCtxCreate_v2.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_uint, ctypes.c_int]
c.cuMemAlloc_v2.argtypes = [ctypes.POINTER(ctypes.c_uint64), ctypes.c_size_t]
c.cuMemFree_v2.argtypes = [ctypes.c_uint64]
c.cuMemcpyHtoD_v2.argtypes = [ctypes.c_uint64, ctypes.c_void_p, ctypes.c_size_t]
c.cuMemcpyDtoH_v2.argtypes = [ctypes.c_void_p, ctypes.c_uint64, ctypes.c_size_t]
c.cuMemcpyDtoD_v2.argtypes = [ctypes.c_uint64, ctypes.c_uint64, ctypes.c_size_t]
c.cuCtxSynchronize.argtypes = []
c.cuCtxDestroy_v2.argtypes = [ctypes.c_void_p]

def chk(n, r):
    if r != 0:
        print(f"{n} FAILED -> {r}")
        sys.exit(1)

chk("cuInit", c.cuInit(0))
dev = ctypes.c_int()
chk("cuDeviceGet", c.cuDeviceGet(ctypes.byref(dev), 0))
ctx = ctypes.c_void_p()
chk("cuCtxCreate", c.cuCtxCreate_v2(ctypes.byref(ctx), 0, dev))

size = 64 * 1024 * 1024  # 64 MiB
src = ctypes.c_uint64()
dst = ctypes.c_uint64()
chk("cuMemAlloc src", c.cuMemAlloc_v2(ctypes.byref(src), size))
chk("cuMemAlloc dst", c.cuMemAlloc_v2(ctypes.byref(dst), size))

# Fill pattern and verify data correctness
pat = bytes((i * 131 + 17) & 0xff for i in range(4096)) * (size // 4096)
chk("HtoD", c.cuMemcpyHtoD_v2(src, pat, size))
chk("DtoD warmup", c.cuMemcpyDtoD_v2(dst, src, size))
chk("sync", c.cuCtxSynchronize())

out = ctypes.create_string_buffer(size)
chk("DtoH", c.cuMemcpyDtoH_v2(out, dst, size))
if out.raw != pat:
    print("DATA VERIFICATION FAILED!")
    sys.exit(2)
print(f"Data verification PASSED ({size // (1024*1024)} MiB)")

iters = 10
t0 = time.monotonic()
for _ in range(iters):
    chk("DtoD", c.cuMemcpyDtoD_v2(dst, src, size))
chk("sync", c.cuCtxSynchronize())
dt = time.monotonic() - t0
# DtoD reads `size` and writes `size` -> 2 * size bytes of DRAM traffic per copy
bw_rw_gbs = (2.0 * size * iters) / dt / 1e9
bw_1x_gbs = (1.0 * size * iters) / dt / 1e9
print(f"DtoD {size//(1024*1024)} MiB x {iters} in {dt:.4f}s: effective R+W = {bw_rw_gbs:.2f} GB/s (one-way = {bw_1x_gbs:.2f} GB/s)")

c.cuMemFree_v2(dst)
c.cuMemFree_v2(src)
c.cuCtxDestroy_v2(ctx)
