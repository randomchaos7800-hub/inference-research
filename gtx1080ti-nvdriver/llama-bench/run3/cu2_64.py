import ctypes,sys,struct,array,time
c=ctypes.CDLL("libcuda.so.1")
def chk(n,r):
    print(n,"->",r); sys.stdout.flush()
    if r: sys.exit(1)
PTX=b"""
.version 6.0
.target sm_50
.address_size 64
.visible .entry vadd(.param .u64 a, .param .u64 b, .param .u64 c, .param .u32 n)
{
  .reg .u64 %ra,%rb,%rc,%off;
  .reg .u32 %t,%bid,%bdim,%idx,%n;
  .reg .f32 %x,%y;
  .reg .pred %p;
  ld.param.u64 %ra,[a];
  ld.param.u64 %rb,[b];
  ld.param.u64 %rc,[c];
  ld.param.u32 %n,[n];
  mov.u32 %t,%tid.x;
  mov.u32 %bid,%ctaid.x;
  mov.u32 %bdim,%ntid.x;
  mad.lo.u32 %idx,%bid,%bdim,%t;
  setp.ge.u32 %p,%idx,%n;
  @%p bra done;
  cvt.u64.u32 %off,%idx;
  shl.b64 %off,%off,2;
  add.u64 %ra,%ra,%off;
  add.u64 %rb,%rb,%off;
  add.u64 %rc,%rc,%off;
  ld.global.f32 %x,[%ra];
  ld.global.f32 %y,[%rb];
  add.f32 %x,%x,%y;
  st.global.f32 [%rc],%x;
done:
  ret;
}
\0"""
N=1<<20
chk("cuInit",c.cuInit(0))
d=ctypes.c_int(); chk("cuDeviceGet",c.cuDeviceGet(ctypes.byref(d),0))
tot=ctypes.c_size_t(); c.cuDeviceTotalMem_v2(ctypes.byref(tot),d); print("totalmem",tot.value)
ctx=ctypes.c_void_p(); chk("cuCtxCreate",c.cuCtxCreate_v2(ctypes.byref(ctx),0,d))
fr=ctypes.c_size_t(); c.cuMemGetInfo_v2(ctypes.byref(fr),ctypes.byref(tot)); print("free/total",fr.value,tot.value)
mod=ctypes.c_void_p(); chk("cuModuleLoadData",c.cuModuleLoadData(ctypes.byref(mod),PTX))
fn=ctypes.c_void_p(); chk("cuModuleGetFunction",c.cuModuleGetFunction(ctypes.byref(fn),mod,b"vadd"))
a=array.array("f",[float(i%1000) for i in range(N)]); b=array.array("f",[2.0*(i%777) for i in range(N)])
pa,pb,pc=ctypes.c_uint64(),ctypes.c_uint64(),ctypes.c_uint64()
for p in (pa,pb,pc): chk("cuMemAlloc",c.cuMemAlloc_v2(ctypes.byref(p),4*N))
ab=(ctypes.c_char*(4*N)).from_buffer(a); bb=(ctypes.c_char*(4*N)).from_buffer(b)
chk("HtoD a",c.cuMemcpyHtoD_v2(pa,ab,4*N)); chk("HtoD b",c.cuMemcpyHtoD_v2(pb,bb,4*N))
n=ctypes.c_uint32(N)
args=(ctypes.c_void_p*4)(ctypes.addressof(pa),ctypes.addressof(pb),ctypes.addressof(pc),ctypes.addressof(n))
t=time.time()
chk("cuLaunchKernel",c.cuLaunchKernel(fn,N//256,1,1,256,1,1,0,None,args,None))
chk("cuCtxSynchronize",c.cuCtxSynchronize()); print("kernel+sync s",time.time()-t)
out=array.array("f",[0.0]*N); ob=(ctypes.c_char*(4*N)).from_buffer(out)
chk("DtoH",c.cuMemcpyDtoH_v2(ob,pc,4*N))
bad=sum(1 for i in range(N) if out[i]!=a[i]+b[i])
print("vector add mismatches",bad,"of",N, "sample",out[1],out[12345])
big=ctypes.c_uint64(); r=c.cuMemAlloc_v2(ctypes.byref(big),ctypes.c_size_t(6<<30)); print("cuMemAlloc 6GiB ->",r)
if r==0:
    r=c.cuMemsetD8_v2(big,0x5a,ctypes.c_size_t(6<<30)); print("cuMemsetD8 6GiB ->",r, "sync",c.cuCtxSynchronize())
    tail=(ctypes.c_ubyte*4096)(); r=c.cuMemcpyDtoH_v2(tail,ctypes.c_uint64(big.value+(6<<30)-4096),ctypes.c_size_t(4096)); print("DtoH tail ->",r,"ok",all(x==0x5a for x in tail))
    c.cuMemFree_v2(big)
chk("cuCtxDestroy",c.cuCtxDestroy_v2(ctx))
