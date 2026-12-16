# Read-only BAR0 peek for hardi-ux #545: run on a cold boot BEFORE nvidia_rs loads. Writes nothing.
import mmap, os, struct, sys
REGS = [0x0, 0x2240c, 0x9a0160, 0x9a065c, 0x9a0584, 0x9a070c, 0x9006a0, 0x9006a4, 0x9046a0, 0x9046a4, 0x10ebb0, 0x101000, 0x10ecc0]
for bdf in sys.argv[1:]:
    p = f"/sys/bus/pci/devices/{bdf}"
    drv = os.path.basename(os.readlink(p + "/driver")) if os.path.exists(p + "/driver") else "none"
    fd = os.open(p + "/resource0", os.O_RDONLY | os.O_SYNC)
    m = mmap.mmap(fd, 0x1000000, mmap.MAP_SHARED, mmap.PROT_READ)
    print(f"== {bdf} driver={drv}")
    for r in REGS:
        v = struct.unpack_from("<I", m, r)[0]
        print(f"  0x{r:06x} = 0x{v:08x}")
    m.close(); os.close(fd)
