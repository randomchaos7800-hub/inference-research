# Read-only BAR0 read of the nine words gm107_clock::live_mclk_state reads (#1820), in its order,
# plus PMC_BOOT_0 before/after and 0x1373f0/0x132034 for comparison with #1186. Two passes.
# Usage: sudo python3 -I pllread.py TAG   (PROT_READ mmap of resource0; no writes)
import mmap, os, struct, sys, json, time
ORDER = [0x1373f4, 0x137320, 0x101000, 0x132020, 0x132024, 0x13202c, 0x132030, 0x132000, 0x132004, 0x1373f4]
EXTRA = [0x1373f0, 0x132034]
out = {"tag": sys.argv[1], "t": time.strftime("%F %T"), "cards": {}}
for bdf in ("0000:01:00.0", "0000:02:00.0"):
    fd = os.open("/sys/bus/pci/devices/%s/resource0" % bdf, os.O_RDONLY)
    m = mmap.mmap(fd, 0x1000000, mmap.MAP_SHARED, mmap.PROT_READ)
    rd = lambda r: struct.unpack_from("<I", m, r)[0]
    passes = []
    for p in range(2):
        b0 = rd(0)
        words = [rd(r) for r in ORDER]
        extra = [rd(r) for r in EXTRA]
        b1 = rd(0)
        passes.append({"boot0": [b0, b1], "words": words, "extra": extra})
    m.close(); os.close(fd)
    out["cards"][bdf] = passes
    w = passes[0]["words"]; w2 = passes[1]["words"]
    print("%s %s boot0=%08x/%08x %s | 1373f0=%08x 132034=%08x | pass2 %s" % (
        sys.argv[1], bdf[5:7], passes[0]["boot0"][0], passes[1]["boot0"][1],
        " ".join("%x=%08x" % (r, v) for r, v in zip(ORDER, w)), passes[0]["extra"][0], passes[0]["extra"][1],
        "same" if w == w2 else "DIFF " + " ".join("%08x" % v for v in w2)))
with open("regs-%s.json" % sys.argv[1], "w") as f:
    json.dump(out, f)
