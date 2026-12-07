import ctypes, glob, os, sys, time

PTX_SRC = r"""
.version 6.0
.target sm_61
.address_size 64

// Pattern modes:
//   0 = SplitMix64(global_idx ^ seed)  [random]
//   1 = Walking-ones: 1ULL << ((global_idx + seed) & 63)
//   2 = Walking-zeros: ~(1ULL << ((global_idx + seed) & 63))
//   3 = Alternating 0xAAAA... / 0x5555... XOR seed_mask

.visible .entry fill_pattern(
    .param .u64 p_buf,
    .param .u64 p_nwords,
    .param .u64 p_base_idx,
    .param .u64 p_seed,
    .param .u32 p_mode
)
{
    .reg .u32 %rtid, %rntid, %rctaid, %rnctaid, %mode, %sh;
    .reg .u64 %idx, %stride, %nwords, %buf, %base, %seed, %gidx, %val, %addr, %tmp;
    .reg .pred %p, %p0, %p1, %p2, %podd;

    ld.param.u64 %buf, [p_buf];
    ld.param.u64 %nwords, [p_nwords];
    ld.param.u64 %base, [p_base_idx];
    ld.param.u64 %seed, [p_seed];
    ld.param.u32 %mode, [p_mode];

    mov.u32 %rtid, %tid.x;
    mov.u32 %rntid, %ntid.x;
    mov.u32 %rctaid, %ctaid.x;
    mov.u32 %rnctaid, %nctaid.x;

    mul.wide.u32 %idx, %rctaid, %rntid;
    cvt.u64.u32 %tmp, %rtid;
    add.u64 %idx, %idx, %tmp;
    mul.wide.u32 %stride, %rnctaid, %rntid;

LOOP:
    setp.ge.u64 %p, %idx, %nwords;
    @%p bra DONE;

    add.u64 %gidx, %base, %idx;

    setp.eq.u32 %p0, %mode, 0;
    @%p0 bra MODE0;
    setp.eq.u32 %p1, %mode, 1;
    @%p1 bra MODE1;
    setp.eq.u32 %p2, %mode, 2;
    @%p2 bra MODE2;

    // Mode 3: alternating 0xAAAA... / 0x5555...
    and.b64 %tmp, %gidx, 1;
    setp.ne.u64 %podd, %tmp, 0;
    mov.b64 %val, 0xAAAAAAAAAAAAAAAA;
    @%podd mov.b64 %val, 0x5555555555555555;
    xor.b64 %val, %val, %seed;
    bra STORE;

MODE0:
    // SplitMix64(gidx ^ seed)
    xor.b64 %val, %gidx, %seed;
    add.u64 %val, %val, 0x9E3779B97F4A7C15;
    shr.u64 %tmp, %val, 30;
    xor.b64 %val, %val, %tmp;
    mul.lo.u64 %val, %val, 0xBF58476D1CE4E5B9;
    shr.u64 %tmp, %val, 27;
    xor.b64 %val, %val, %tmp;
    mul.lo.u64 %val, %val, 0x94D049BB133111EB;
    shr.u64 %tmp, %val, 31;
    xor.b64 %val, %val, %tmp;
    bra STORE;

MODE1:
    add.u64 %tmp, %gidx, %seed;
    cvt.u32.u64 %sh, %tmp;
    and.b32 %sh, %sh, 63;
    mov.u64 %val, 1;
    shl.b64 %val, %val, %sh;
    bra STORE;

MODE2:
    add.u64 %tmp, %gidx, %seed;
    cvt.u32.u64 %sh, %tmp;
    and.b32 %sh, %sh, 63;
    mov.u64 %val, 1;
    shl.b64 %val, %val, %sh;
    not.b64 %val, %val;

STORE:
    shl.b64 %addr, %idx, 3;
    add.u64 %addr, %buf, %addr;
    st.global.u64 [%addr], %val;

    add.u64 %idx, %idx, %stride;
    bra LOOP;

DONE:
    ret;
}

.visible .entry verify_pattern(
    .param .u64 p_buf,
    .param .u64 p_nwords,
    .param .u64 p_base_idx,
    .param .u64 p_seed,
    .param .u32 p_mode,
    .param .u32 p_chunk_id,
    .param .u64 p_err_stats,
    .param .u64 p_err_log
)
{
    // err_stats layout (u64 array):
    //   [0] = total word mismatches
    //   [1] = total bit errors (popc)
    //   [2..13] = mismatches by ((byte_off >> 10) % 11)  [1 KiB stride, 11 subpartitions]
    //   [14..25] = mismatches by ((byte_off >> 11) % 11) [2 KiB stride, 11 subpartitions]
    //   [26..37] = mismatches by ((byte_off >> 8) % 11)  [256 B stride, 11 subpartitions]
    // err_log layout: up to 64 records of 4 x u64: (chunk_id<<48 | byte_off, expected, got, xor)
    .reg .u32 %rtid, %rntid, %rctaid, %rnctaid, %mode, %sh, %chunk, %pop;
    .reg .u64 %idx, %stride, %nwords, %buf, %base, %seed, %gidx, %exp, %got, %diff, %addr, %tmp;
    .reg .u64 %stats, %log, %slot, %boff, %bkt, %saddr, %laddr, %pop64, %hdr;
    .reg .pred %p, %p0, %p1, %p2, %podd, %pmis, %plog;

    ld.param.u64 %buf, [p_buf];
    ld.param.u64 %nwords, [p_nwords];
    ld.param.u64 %base, [p_base_idx];
    ld.param.u64 %seed, [p_seed];
    ld.param.u32 %mode, [p_mode];
    ld.param.u32 %chunk, [p_chunk_id];
    ld.param.u64 %stats, [p_err_stats];
    ld.param.u64 %log, [p_err_log];

    mov.u32 %rtid, %tid.x;
    mov.u32 %rntid, %ntid.x;
    mov.u32 %rctaid, %ctaid.x;
    mov.u32 %rnctaid, %nctaid.x;

    mul.wide.u32 %idx, %rctaid, %rntid;
    cvt.u64.u32 %tmp, %rtid;
    add.u64 %idx, %idx, %tmp;
    mul.wide.u32 %stride, %rnctaid, %rntid;

VLOOP:
    setp.ge.u64 %p, %idx, %nwords;
    @%p bra VDONE;

    add.u64 %gidx, %base, %idx;

    setp.eq.u32 %p0, %mode, 0;
    @%p0 bra VMODE0;
    setp.eq.u32 %p1, %mode, 1;
    @%p1 bra VMODE1;
    setp.eq.u32 %p2, %mode, 2;
    @%p2 bra VMODE2;

    and.b64 %tmp, %gidx, 1;
    setp.ne.u64 %podd, %tmp, 0;
    mov.b64 %exp, 0xAAAAAAAAAAAAAAAA;
    @%podd mov.b64 %exp, 0x5555555555555555;
    xor.b64 %exp, %exp, %seed;
    bra VLOAD;

VMODE0:
    xor.b64 %exp, %gidx, %seed;
    add.u64 %exp, %exp, 0x9E3779B97F4A7C15;
    shr.u64 %tmp, %exp, 30;
    xor.b64 %exp, %exp, %tmp;
    mul.lo.u64 %exp, %exp, 0xBF58476D1CE4E5B9;
    shr.u64 %tmp, %exp, 27;
    xor.b64 %exp, %exp, %tmp;
    mul.lo.u64 %exp, %exp, 0x94D049BB133111EB;
    shr.u64 %tmp, %exp, 31;
    xor.b64 %exp, %exp, %tmp;
    bra VLOAD;

VMODE1:
    add.u64 %tmp, %gidx, %seed;
    cvt.u32.u64 %sh, %tmp;
    and.b32 %sh, %sh, 63;
    mov.u64 %exp, 1;
    shl.b64 %exp, %exp, %sh;
    bra VLOAD;

VMODE2:
    add.u64 %tmp, %gidx, %seed;
    cvt.u32.u64 %sh, %tmp;
    and.b32 %sh, %sh, 63;
    mov.u64 %exp, 1;
    shl.b64 %exp, %exp, %sh;
    not.b64 %exp, %exp;

VLOAD:
    shl.b64 %boff, %idx, 3;
    add.u64 %addr, %buf, %boff;
    ld.global.u64 %got, [%addr];
    xor.b64 %diff, %got, %exp;
    setp.ne.u64 %pmis, %diff, 0;
    @!%pmis bra VNEXT;

    // Mismatch!
    atom.global.add.u64 %slot, [%stats], 1;
    popc.b64 %pop, %diff;
    cvt.u64.u32 %pop64, %pop;
    add.u64 %saddr, %stats, 8;
    atom.global.add.u64 %tmp, [%saddr], %pop64;

    // Bucket by (boff >> 10) % 11 -> stats[2..12]
    shr.u64 %tmp, %boff, 10;
    rem.u64 %bkt, %tmp, 11;
    add.u64 %bkt, %bkt, 2;
    shl.b64 %bkt, %bkt, 3;
    add.u64 %saddr, %stats, %bkt;
    atom.global.add.u64 %tmp, [%saddr], 1;

    // Bucket by (boff >> 11) % 11 -> stats[14..24]
    shr.u64 %tmp, %boff, 11;
    rem.u64 %bkt, %tmp, 11;
    add.u64 %bkt, %bkt, 14;
    shl.b64 %bkt, %bkt, 3;
    add.u64 %saddr, %stats, %bkt;
    atom.global.add.u64 %tmp, [%saddr], 1;

    // Bucket by (boff >> 8) % 11 -> stats[26..36]
    shr.u64 %tmp, %boff, 8;
    rem.u64 %bkt, %tmp, 11;
    add.u64 %bkt, %bkt, 26;
    shl.b64 %bkt, %bkt, 3;
    add.u64 %saddr, %stats, %bkt;
    atom.global.add.u64 %tmp, [%saddr], 1;

    // Log first 64 mismatches
    setp.lt.u64 %plog, %slot, 64;
    @!%plog bra VNEXT;
    shl.b64 %laddr, %slot, 5;
    add.u64 %laddr, %log, %laddr;
    cvt.u64.u32 %hdr, %chunk;
    shl.b64 %hdr, %hdr, 48;
    or.b64 %hdr, %hdr, %boff;
    st.global.u64 [%laddr], %hdr;
    st.global.u64 [%laddr+8], %exp;
    st.global.u64 [%laddr+16], %got;
    st.global.u64 [%laddr+24], %diff;

VNEXT:
    add.u64 %idx, %idx, %stride;
    bra VLOOP;

VDONE:
    ret;
}

.visible .entry compute_burn(
    .param .u64 p_sink,
    .param .u32 p_iters
)
{
    .reg .u32 %rtid, %rctaid, %rntid, %i, %iters;
    .reg .f32 %a, %b, %c, %d;
    .reg .u64 %sink, %idx, %tmp;
    .reg .pred %p;

    ld.param.u64 %sink, [p_sink];
    ld.param.u32 %iters, [p_iters];
    mov.u32 %rtid, %tid.x;
    mov.u32 %rctaid, %ctaid.x;
    mov.u32 %rntid, %ntid.x;
    mul.wide.u32 %idx, %rctaid, %rntid;
    cvt.u64.u32 %tmp, %rtid;
    add.u64 %idx, %idx, %tmp;

    cvt.rn.f32.u32 %a, %rtid;
    mov.f32 %b, 0f3f800008;
    mov.f32 %c, 0f3f7ffff8;
    mov.f32 %d, 0f3f000000;
    mov.u32 %i, 0;

BLOOP:
    setp.ge.u32 %p, %i, %iters;
    @%p bra BDONE;
    fma.rn.f32 %a, %a, %b, %d;
    fma.rn.f32 %d, %d, %c, %a;
    fma.rn.f32 %a, %a, %c, %b;
    fma.rn.f32 %d, %d, %b, %c;
    fma.rn.f32 %a, %a, %b, %d;
    fma.rn.f32 %d, %d, %c, %a;
    fma.rn.f32 %a, %a, %c, %b;
    fma.rn.f32 %d, %d, %b, %c;
    add.u32 %i, %i, 1;
    bra BLOOP;

BDONE:
    // Prevent dead-code elimination: store only lane 0
    setp.eq.u64 %p, %idx, 0;
    @%p st.global.f32 [%sink], %a;
    ret;
}
"""

def find_hwmon():
    for d in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
        try:
            if open(f"{d}/name").read().strip() == "nvdriver":
                return d
        except Exception:
            pass
    return None

def read_hwmon(d):
    if not d:
        return {}
    out = {}
    for k in ("temp1_input", "gpc_clock_mhz", "mem_clock_mhz", "in0_input", "gpu_util_pct"):
        try:
            out[k] = open(f"{d}/{k}").read().strip()
        except Exception:
            out[k] = "NA"
    return out

def main():
    duration_s = float(sys.argv[1]) if len(sys.argv) > 1 else 310.0
    total_mib = int(sys.argv[2]) if len(sys.argv) > 2 else 10752  # 10.5 GiB
    burn_iters = int(sys.argv[3]) if len(sys.argv) > 3 else 400000

    hw = find_hwmon()
    c = ctypes.CDLL("libcuda.so.1")
    def chk(name, rc):
        if rc != 0:
            print(f"FATAL CUDA error in {name}: rc={rc}", flush=True)
            sys.exit(2)

    chk("cuInit", c.cuInit(0))
    dev = ctypes.c_int()
    chk("cuDeviceGet", c.cuDeviceGet(ctypes.byref(dev), 0))
    ctx = ctypes.c_void_p()
    chk("cuCtxCreate_v2", c.cuCtxCreate_v2(ctypes.byref(ctx), 0, dev))

    mod = ctypes.c_void_p()
    ptx_bytes = PTX_SRC.encode("ascii") + b"\x00"
    err_buf = ctypes.create_string_buffer(8192)
    opts = (ctypes.c_int * 2)(5, 6)  # CU_JIT_ERROR_LOG_BUFFER=5, CU_JIT_ERROR_LOG_BUFFER_SIZE_BYTES=6
    opt_vals = (ctypes.c_void_p * 2)(ctypes.cast(err_buf, ctypes.c_void_p), ctypes.c_void_p(8192))
    rc_mod = c.cuModuleLoadDataEx(ctypes.byref(mod), ptx_bytes, 2, opts, opt_vals)
    if rc_mod != 0:
        print("PTX JIT ERROR:", err_buf.value.decode("utf-8", errors="replace"), flush=True)
        chk("cuModuleLoadDataEx", rc_mod)

    fn_fill = ctypes.c_void_p()
    fn_verify = ctypes.c_void_p()
    fn_burn = ctypes.c_void_p()
    chk("get fill", c.cuModuleGetFunction(ctypes.byref(fn_fill), mod, b"fill_pattern"))
    chk("get verify", c.cuModuleGetFunction(ctypes.byref(fn_verify), mod, b"verify_pattern"))
    chk("get burn", c.cuModuleGetFunction(ctypes.byref(fn_burn), mod, b"compute_burn"))

    free_b = ctypes.c_size_t()
    tot_b = ctypes.c_size_t()
    chk("cuMemGetInfo_v2", c.cuMemGetInfo_v2(ctypes.byref(free_b), ctypes.byref(tot_b)))
    print(f"VRAM info: free={free_b.value/1048576:.1f} MiB, total={tot_b.value/1048576:.1f} MiB", flush=True)
    # Allocate up to total_mib in 128 MiB chunks (stopping cleanly if free < 192 MiB)
    chunk_bytes = 32 * 1024 * 1024
    target_chunks = total_mib // 32
    max_chunks = max(1, (free_b.value - 48 * 1024 * 1024) // chunk_bytes)
    n_chunks = min(target_chunks, max_chunks)
    chunks = []
    for i in range(n_chunks):
        ptr = ctypes.c_uint64()
        rc = c.cuMemAlloc_v2(ctypes.byref(ptr), ctypes.c_size_t(chunk_bytes))
        if rc != 0:
            print(f"Stopped alloc at chunk {i} ({i*32/1024:.2f} GiB): rc={rc}", flush=True)
            break
        chunks.append(ptr.value)
    n_chunks = len(chunks)

    d_stats = ctypes.c_uint64()
    d_log = ctypes.c_uint64()
    d_sink = ctypes.c_uint64()
    chk("alloc stats", c.cuMemAlloc_v2(ctypes.byref(d_stats), ctypes.c_size_t(40 * 8)))
    chk("alloc log", c.cuMemAlloc_v2(ctypes.byref(d_log), ctypes.c_size_t(64 * 32)))
    chk("alloc sink", c.cuMemAlloc_v2(ctypes.byref(d_sink), ctypes.c_size_t(64)))

    print(f"Allocated {n_chunks} x 32 MiB = {n_chunks*32/1024:.2f} GiB across VA [0x{min(chunks):x}..0x{max(chunks)+chunk_bytes:x}]", flush=True)
    print(f"Initial hwmon: {read_hwmon(hw)}", flush=True)

    c.cuLaunchKernel.argtypes = [
        ctypes.c_void_p,
        ctypes.c_uint, ctypes.c_uint, ctypes.c_uint,
        ctypes.c_uint, ctypes.c_uint, ctypes.c_uint,
        ctypes.c_uint, ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p,
    ]
    c.cuMemsetD8_v2.argtypes = [ctypes.c_uint64, ctypes.c_ubyte, ctypes.c_size_t]
    c.cuMemcpyDtoH_v2.argtypes = [ctypes.c_void_p, ctypes.c_uint64, ctypes.c_size_t]

    mode_names = ["random(splitmix64)", "walking-ones", "walking-zeros", "alternating(AA/55)"]
    nwords = chunk_bytes // 8
    grid_x = 28 * 32  # 896 blocks x 256 threads
    block_x = 256

    t_start = time.monotonic()
    pass_no = 0
    grand_word_errs = 0
    grand_bit_errs = 0
    per_chunk_errs = [0] * n_chunks
    bkt_1k = [0] * 11
    bkt_2k = [0] * 11
    bkt_256 = [0] * 11
    max_temp_mc = 0

    while True:
        elapsed = time.monotonic() - t_start
        if elapsed >= duration_s and pass_no >= 4:
            break
        mode = pass_no % 4
        seed = ((pass_no + 1) * 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
        if mode == 3:
            seed = 0xFFFFFFFFFFFFFFFF if ((pass_no // 4) & 1) else 0

        t_p0 = time.monotonic()
        # 1. Fill all chunks
        for ci, ptr in enumerate(chunks):
            a_buf = ctypes.c_uint64(ptr)
            a_nw = ctypes.c_uint64(nwords)
            a_base = ctypes.c_uint64(ci * nwords)
            a_seed = ctypes.c_uint64(seed)
            a_mode = ctypes.c_uint32(mode)
            args = (ctypes.c_void_p * 5)(
                ctypes.addressof(a_buf), ctypes.addressof(a_nw),
                ctypes.addressof(a_base), ctypes.addressof(a_seed), ctypes.addressof(a_mode)
            )
            chk("launch fill", c.cuLaunchKernel(fn_fill, grid_x, 1, 1, block_x, 1, 1, 0, None, args, None))
        chk("sync fill", c.cuCtxSynchronize())
        t_fill = time.monotonic() - t_p0

        # 2. Compute burn on all SMs to warm up GPU while data sits in VRAM (regulate near 74-78C)
        hm_now = read_hwmon(hw)
        t_now = int(hm_now.get("temp1_input", "0") or 0)
        eff_burn = burn_iters if t_now < 74000 else (burn_iters // 4 if t_now < 78000 else 0)
        if t_now >= 80000:
            time.sleep(0.5)
        if eff_burn > 0:
            a_sink = ctypes.c_uint64(d_sink.value)
            a_it = ctypes.c_uint32(eff_burn)
            bargs = (ctypes.c_void_p * 2)(ctypes.addressof(a_sink), ctypes.addressof(a_it))
            chk("launch burn", c.cuLaunchKernel(fn_burn, 28 * 16, 1, 1, 256, 1, 1, 0, None, bargs, None))
            chk("sync burn", c.cuCtxSynchronize())

        # 3. Verify all chunks
        t_v0 = time.monotonic()
        pass_word_errs = 0
        pass_bit_errs = 0
        first_logs = []
        for ci, ptr in enumerate(chunks):
            chk("zero stats", c.cuMemsetD8_v2(d_stats.value, 0, 40 * 8))
            a_buf = ctypes.c_uint64(ptr)
            a_nw = ctypes.c_uint64(nwords)
            a_base = ctypes.c_uint64(ci * nwords)
            a_seed = ctypes.c_uint64(seed)
            a_mode = ctypes.c_uint32(mode)
            a_ci = ctypes.c_uint32(ci)
            a_st = ctypes.c_uint64(d_stats.value)
            a_lg = ctypes.c_uint64(d_log.value)
            vargs = (ctypes.c_void_p * 8)(
                ctypes.addressof(a_buf), ctypes.addressof(a_nw),
                ctypes.addressof(a_base), ctypes.addressof(a_seed),
                ctypes.addressof(a_mode), ctypes.addressof(a_ci),
                ctypes.addressof(a_st), ctypes.addressof(a_lg),
            )
            chk("launch verify", c.cuLaunchKernel(fn_verify, grid_x, 1, 1, block_x, 1, 1, 0, None, vargs, None))
            chk("sync verify", c.cuCtxSynchronize())
            h_stats = (ctypes.c_uint64 * 40)()
            chk("dtoh stats", c.cuMemcpyDtoH_v2(h_stats, d_stats.value, 40 * 8))
            we = h_stats[0]
            be = h_stats[1]
            if we > 0:
                pass_word_errs += we
                pass_bit_errs += be
                per_chunk_errs[ci] += we
                for k in range(11):
                    bkt_1k[k] += h_stats[2 + k]
                    bkt_2k[k] += h_stats[14 + k]
                    bkt_256[k] += h_stats[26 + k]
                if len(first_logs) < 8:
                    h_log = (ctypes.c_uint64 * (64 * 4))()
                    chk("dtoh log", c.cuMemcpyDtoH_v2(h_log, d_log.value, 64 * 32))
                    for j in range(min(int(we), 4)):
                        hdr = h_log[j*4]
                        exp = h_log[j*4 + 1]
                        got = h_log[j*4 + 2]
                        dif = h_log[j*4 + 3]
                        first_logs.append((hdr >> 48, hdr & ((1<<48)-1), exp, got, dif))
        t_ver = time.monotonic() - t_v0

        grand_word_errs += pass_word_errs
        grand_bit_errs += pass_bit_errs
        hm = read_hwmon(hw)
        temp_mc = int(hm.get("temp1_input", "0") or 0)
        if temp_mc > max_temp_mc:
            max_temp_mc = temp_mc
        total_bytes = n_chunks * chunk_bytes
        wr_gb = total_bytes / t_fill / 1e9
        rd_gb = total_bytes / t_ver / 1e9
        now_s = time.monotonic() - t_start
        print(
            f"pass={pass_no:3d} t={now_s:6.1f}s pat={mode_names[mode]:19s} "
            f"wr={wr_gb:5.1f}GB/s rd={rd_gb:5.1f}GB/s "
            f"word_err={pass_word_errs} bit_err={pass_bit_errs} "
            f"cum_word={grand_word_errs} cum_bit={grand_bit_errs} "
            f"temp={temp_mc/1000:.1f}C gpc={hm.get('gpc_clock_mhz')}MHz mem={hm.get('mem_clock_mhz')}MHz",
            flush=True
        )
        for ci, boff, exp, got, dif in first_logs:
            print(f"    MISMATCH chunk={ci} off=0x{boff:08x} exp=0x{exp:016x} got=0x{got:016x} xor=0x{dif:016x}", flush=True)
        if temp_mc > 85000:
            print(f"SAFETY ABORT: temp {temp_mc} mC > 85000 mC", flush=True)
            break
        pass_no += 1

    total_s = time.monotonic() - t_start
    print(f"\n=== SUMMARY ===", flush=True)
    print(f"passes={pass_no} duration={total_s:.1f}s size={n_chunks*32/1024:.2f}GiB max_temp={max_temp_mc/1000:.1f}C", flush=True)
    print(f"grand_word_errors={grand_word_errs} grand_bit_errors={grand_bit_errs}", flush=True)
    if grand_word_errs > 0:
        print(f"per_chunk_errors={per_chunk_errs}", flush=True)
        print(f"subp_mod11_1KiB={bkt_1k}", flush=True)
        print(f"subp_mod11_2KiB={bkt_2k}", flush=True)
        print(f"subp_mod11_256B={bkt_256}", flush=True)

    for ptr in chunks:
        c.cuMemFree_v2(ctypes.c_uint64(ptr))
    c.cuMemFree_v2(d_stats)
    c.cuMemFree_v2(d_log)
    c.cuMemFree_v2(d_sink)
    c.cuCtxDestroy_v2(ctx)
    sys.exit(0 if grand_word_errs == 0 else 3)

if __name__ == "__main__":
    main()
