# usage: nvoffset.py get|set MHZ   (root) — NVML memory clock offset on GPU 0, P2
import ctypes as C, sys
n=C.CDLL("libnvidia-ml.so.1"); n.nvmlInit_v2()
d=C.c_void_p(); assert n.nvmlDeviceGetHandleByIndex_v2(0,C.byref(d))==0
class O(C.Structure): _fields_=[("version",C.c_uint),("type",C.c_int),("pstate",C.c_int),("clockOffsetMHz",C.c_int),("minClockOffsetMHz",C.c_int),("maxClockOffsetMHz",C.c_int)]
def mk(v=0):
    o=O(); o.version=C.sizeof(O)|(1<<24); o.type=2; o.pstate=2; o.clockOffsetMHz=v; return o
o=mk(); r=n.nvmlDeviceGetClockOffsets(d,C.byref(o)); print("get rc",r,"offset",o.clockOffsetMHz,"range",o.minClockOffsetMHz,o.maxClockOffsetMHz)
if sys.argv[1]=="set":
    o=mk(int(sys.argv[2])); r=n.nvmlDeviceSetClockOffsets(d,C.byref(o)); print("set rc",r)
    if r!=0:
        r2=n.nvmlDeviceSetMemClkVfOffset(d,C.c_int(int(sys.argv[2]))); print("fallback SetMemClkVfOffset rc",r2)
    o=mk(); n.nvmlDeviceGetClockOffsets(d,C.byref(o)); print("now offset",o.clockOffsetMHz)
