# Python transcription of gm107_clock::live_mclk_state at #1820 head e6ef394b (for offline decode of pllread.py snapshots).
import sys, json, glob
CRYSTAL_STRAP, MEMORY_SOURCE, REFERENCE_SOURCE = 0x101000, 0x1373f4, 0x137320
RPC, RCOEF, RMODE, RFRAC, MPC, MCOEF = 0x132020, 0x132024, 0x13202c, 0x132030, 0x132000, 0x132004
LOCK, FS = 0x00020001, 8192
def bus_err(v): return (v >> 20) == 0xbad or v == 0xffffffff  # approximation of hbm_clock::is_bus_error
def pll(inp, coeff, pdiv, frac):
    div = (coeff & 0xff) * pdiv; mul = ((coeff >> 8) & 0xff) * FS + frac
    if div == 0 or mul <= 0: return None
    k = inp * mul // (div * FS)
    return k if 0 < k < 2**32 else None
def decode(regs):
    def rd(r):
        v = regs.get(r); return None if v is None or bus_err(v) else v
    ms = rd(MEMORY_SOURCE)
    if ms is None: return None, "no source"
    route = {1: "reference", 2: "cascaded"}.get(ms & 0xf)
    if route is None: return None, "source %x unsupported" % ms
    rs = rd(REFERENCE_SOURCE)
    if rs is None or rs & 0x00030003: return None, "refsrc"
    cs = rd(CRYSTAL_STRAP)
    xtal = {0: 13500, 0x40: 14318, 0x400000: 27000}.get(cs & 0x00400040, 25000)
    rpc = rd(RPC)
    if rpc is None or rpc & LOCK != LOCK: return None, "ref pll unlocked"
    rc = rd(RCOEF); pd = max((rc >> 16) & 0x3f, 1); mode = rd(RMODE)
    frac = 0
    if mode & 0x100:
        raw = rd(RFRAC); hi = (raw >> 16) & 0xffff; hi = hi - 0x10000 if hi & 0x8000 else hi
        frac = hi + FS // 2
    ref = pll(xtal, rc, pd, frac)
    if ref is None: return None, "ref pll"
    if route == "cascaded":
        c = rd(MPC)
        if c is None or c & LOCK != LOCK: return None, "mem pll unlocked"
        mc = rd(MCOEF); mpd = 2 if mc & (1 << 28) else max((mc >> 16) & 0x3f, 1)
        mk = pll(ref, mc, mpd, 0)
        if mk is None: return None, "mem pll"
        return mk, "%s ref=%d" % (route, ref)
    return ref, "%s ref=%d" % (route, ref)
ORDER = [0x1373f4, 0x137320, 0x101000, 0x132020, 0x132024, 0x13202c, 0x132030, 0x132000, 0x132004]
def from_words(w):
    d = dict(zip(ORDER, w[:9]))
    if (w[9] & 0xf) != (w[0] & 0xf): return None, "route changed"
    return decode(d)
if __name__ == "__main__":
    # self-check against #1820's P40 vectors
    p8 = [0x1111, 0, 0x00400080, 0x20030001, 0x00043b01, 0x300, 0x10000006, 0x98010002, 0x00010d01, 0x1111]
    p0 = [0x12, 0, 0x00400080, 0x20030001, 0x00053301, 0x300, 0x00000004, 0x98030001, 0x00010d01, 0x12]
    assert from_words(p8)[0] == 405000 and from_words(p0)[0] == 3615300, (from_words(p8), from_words(p0))
    print("selfcheck P40 P8=405000 P0=3615300 OK")
    for f in sys.argv[1:]:
        j = json.load(open(f))
        for bdf, ps in j["cards"].items():
            r = [from_words(p["words"]) for p in ps]
            print("%-16s %s %s | pass2 %s" % (j["tag"], bdf[5:7], r[0], r[1]))
