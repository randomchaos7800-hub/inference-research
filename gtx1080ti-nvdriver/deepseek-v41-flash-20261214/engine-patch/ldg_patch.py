#!/usr/bin/env python3
"""Pascal cached-load fix for strata-dsv41 (Neon's gp102-strata-dsv41-gpuwait.md, section 4 recipe).
Weight/activation pointers carried in by-value structs compile to plain LDG.E (no L1 on sm_61); __ldg makes them
LDG.E.CI. Applied to ds4_iq.cu and ds4_gguf.cu. Idempotence guard: refuses if rd_ro already present."""
import re, sys, pathlib

root = pathlib.Path(sys.argv[1])
iq = root / "src/dsv41/ds4_iq.cu"
gg = root / "src/dsv41/ds4_gguf.cu"
s = iq.read_text()
if "rd_ro" in s:
    sys.exit("already patched")

def sub1(text, old, new, count=1):
    n = text.count(old)
    if n != count:
        sys.exit(f"expected {count} of {old!r}, found {n}")
    return text.replace(old, new)

# ---- ds4_iq.cu helpers
old_helpers = """__device__ __forceinline__ uint32_t ld2(const uint8_t* p) {   // 4 bytes from a 2-byte aligned address
    const uint16_t* q = (const uint16_t*) p;
    return (uint32_t) q[0] | ((uint32_t) q[1] << 16);
}
__device__ __forceinline__ uint32_t ld4(const uint8_t* p) { return *(const uint32_t*) p; }
__device__ __forceinline__ float h2f(const uint8_t* p) { return __half2float(__ushort_as_half(*(const uint16_t*) p)); }
"""
new_helpers = """// Pascal (sm_61): a load through a pointer carried in a by-value struct (Jobs, Args) compiles to plain LDG.E, which
// skips L1 there - 10-20x slower on the K-quant GEMVs' strided re-reads.  __ldg makes it LDG.E.CI (L1/TEX cached).
// G false: the pointer may be in shared memory (dq_rows_kernel's staging), where __ldg is not allowed.
template <bool G = true, typename V>
__device__ __forceinline__ V rd_ro(const V* p) {
#if defined(__CUDA_ARCH__) && !defined(STRATA_USE_HIP)
    if constexpr (G) return __ldg(p);
    else return *p;
#else
    return *p;
#endif
}
template <bool G = true>
__device__ __forceinline__ uint32_t ld2(const uint8_t* p) {   // 4 bytes from a 2-byte aligned address
    const uint16_t* q = (const uint16_t*) p;
    return (uint32_t) rd_ro<G>(q) | ((uint32_t) rd_ro<G>(q + 1) << 16);
}
template <bool G = true>
__device__ __forceinline__ uint32_t ld4(const uint8_t* p) { return rd_ro<G>((const uint32_t*) p); }
template <bool G = true>
__device__ __forceinline__ float h2f(const uint8_t* p) { return __half2float(__ushort_as_half(rd_ro<G>((const uint16_t*) p))); }
"""
s = sub1(s, old_helpers, new_helpers)

old_iq1m = """__device__ __forceinline__ uint16_t iq1m_d(const uint8_t* b) {
    const uint32_t s0 = (uint32_t) b[48] | (uint32_t) b[49] << 8, s1 = (uint32_t) b[50] | (uint32_t) b[51] << 8;
    const uint32_t s2 = (uint32_t) b[52] | (uint32_t) b[53] << 8, s3 = (uint32_t) b[54] | (uint32_t) b[55] << 8;"""
new_iq1m = """template <bool G = true>
__device__ __forceinline__ uint16_t iq1m_d(const uint8_t* b) {
    const uint32_t s0 = (uint32_t) rd_ro<G>(b + 48) | (uint32_t) rd_ro<G>(b + 49) << 8, s1 = (uint32_t) rd_ro<G>(b + 50) | (uint32_t) rd_ro<G>(b + 51) << 8;
    const uint32_t s2 = (uint32_t) rd_ro<G>(b + 52) | (uint32_t) rd_ro<G>(b + 53) << 8, s3 = (uint32_t) rd_ro<G>(b + 54) | (uint32_t) rd_ro<G>(b + 55) << 8;"""
s = sub1(s, old_iq1m, new_iq1m)

old_q3 = """__device__ __forceinline__ int q3k_scale(const uint8_t* sc, int is) {
    const int lo = is < 8 ? sc[is] & 15 : sc[is - 8] >> 4;
    const int hi = (sc[8 + (is & 3)] >> (2 * (is >> 2))) & 3;"""
new_q3 = """template <bool G = true>
__device__ __forceinline__ int q3k_scale(const uint8_t* sc, int is) {
    const int lo = is < 8 ? rd_ro<G>(sc + is) & 15 : rd_ro<G>(sc + is - 8) >> 4;
    const int hi = (rd_ro<G>(sc + 8 + (is & 3)) >> (2 * (is >> 2))) & 3;"""
s = sub1(s, old_q3, new_q3)

old_q4 = """__device__ __forceinline__ void q4k_scale(const uint8_t* q, int j, int& d, int& m) {   // ggml's get_scale_min_k4
    if (j < 4) {
        d = q[j] & 63;
        m = q[j + 4] & 63;
    } else {
        d = (q[j + 4] & 0xF) | ((q[j - 4] >> 6) << 4);
        m = (q[j + 4] >> 4) | ((q[j] >> 6) << 4);
    }"""
new_q4 = """template <bool G = true>
__device__ __forceinline__ void q4k_scale(const uint8_t* q, int j, int& d, int& m) {   // ggml's get_scale_min_k4
    if (j < 4) {
        d = rd_ro<G>(q + j) & 63;
        m = rd_ro<G>(q + j + 4) & 63;
    } else {
        const int a = rd_ro<G>(q + j + 4), lo = rd_ro<G>(q + j - 4), hi = rd_ro<G>(q + j);
        d = (a & 0xF) | ((lo >> 6) << 4);
        m = (a >> 4) | ((hi >> 6) << 4);
    }"""
s = sub1(s, old_q4, new_q4)

# decode_b: template on G, its loads through the G helpers
db_head = "template <int T>\n__device__ __forceinline__ void decode_b(const uint8_t* __restrict__ b, int ib, const uint32_t* tab, Sub& s) {"
s = sub1(s, db_head, "template <int T, bool G = true>\n__device__ __forceinline__ void decode_b(const uint8_t* __restrict__ b, int ib, const uint32_t* tab, Sub& s) {")
start = s.index("__device__ __forceinline__ void decode_b(")
end = s.index("__device__ __forceinline__ void decode(const uint8_t*")
body = s[start:end]
for f in ("ld2", "ld4", "h2f", "q4k_scale", "q3k_scale", "iq1m_d"):
    body = re.sub(r"\b%s\(" % f, f + "<G>(", body)
body = re.sub(r"(?<![\w.])b\[([^\[\]]+)\]", r"rd_ro<G>(b + (\1))", body)
body = body.replace("*(const uint16_t*) (b + 2)", "rd_ro<G>((const uint16_t*) (b + 2))")
s = s[:start] + body + s[end:]

old_dec = """__device__ __forceinline__ void decode(const uint8_t* __restrict__ row, int kb, const uint32_t* tab, Sub& s) {
    decode_b<T>("""
new_dec = """__device__ __forceinline__ void decode(const uint8_t* __restrict__ row, int kb, const uint32_t* tab, Sub& s) {
    decode_b<T, G>("""
s = sub1(s, old_dec, new_dec)
# decode's template line just above
i = s.index(new_dec)
j = s.rindex("template <int T>\n", 0, i)
assert i - j < 40, "decode template line not adjacent"
s = s[:j] + "template <int T, bool G = true>\n" + s[j + len("template <int T>\n"):]

# the staged (shared memory) decode
s = sub1(s, "decode<T>((const uint8_t*) st, kb - kb0, tab, sb);", "decode<T, false>((const uint8_t*) st, kb - kb0, tab, sb);")

# decode_fast_b IQ1_M (global only)
s = sub1(s, "const uint32_t qsw = *(const uint32_t*) (b + 4 * ib);", "const uint32_t qsw = rd_ro((const uint32_t*) (b + 4 * ib));")
s = sub1(s, "const uint32_t qhw = *(const uint16_t*) (b + 32 + 2 * ib);", "const uint32_t qhw = rd_ro((const uint16_t*) (b + 32 + 2 * ib));")
s = sub1(s, "const uint2 sw = *(const uint2*) (b + 48);", "const uint2 sw = rd_ro((const uint2*) (b + 48));")

# activations in the token kernels and the GEMV
s = sub1(s, "const int4 xa = xp[0], xb = xp[1];", "const int4 xa = rd_ro(xp), xb = rd_ro(xp + 1);", 3)
s = sub1(s, "const float dx = a.xd[(size_t) xr[i] * nsb + kb];", "const float dx = rd_ro(a.xd + (size_t) xr[i] * nsb + kb);")
s = sub1(s, "const int4 ha = hp[0], hb = hp[1];", "const int4 ha = rd_ro(hp), hb = rd_ro(hp + 1);")
s = sub1(s, "ad[i] = fmaf(a.hd[(size_t) es[i] * nsb + kb], sub_dot<T>(sd, ha, hb), ad[i]);",
         "ad[i] = fmaf(rd_ro(a.hd + (size_t) es[i] * nsb + kb), sub_dot<T>(sd, ha, hb), ad[i]);")
s = sub1(s, "acc[c] = fmaf(b.xd[(size_t) c * nsb + kb], sub_dot<T>(s, xp[0], xp[1]), acc[c]);",
         "acc[c] = fmaf(rd_ro(b.xd + (size_t) c * nsb + kb), sub_dot<T>(s, rd_ro(xp), rd_ro(xp + 1)), acc[c]);")
iq.write_text(s)

# ---- ds4_gguf.cu (already uses __ldg unguarded for its F32 activations)
g = gg.read_text()
g = sub1(g, "const uint4 q = *(const uint4*) (w + i);", "const uint4 q = __ldg((const uint4*) (w + i));")
g = sub1(g, "const float wf = __uint_as_float((uint32_t) w[i] << 16);", "const float wf = __uint_as_float((uint32_t) __ldg(w + i) << 16);")
g = sub1(g, "if (c < b.ncol) acc[c] = fmaf(wf, b.x[c * b.xcs + i], acc[c]);", "if (c < b.ncol) acc[c] = fmaf(wf, __ldg(b.x + c * b.xcs + i), acc[c]);")
# q8_words_g byte loads
a = g.index("__device__ __forceinline__ float q8_words_g(")
e = g.index("\n}\n", a)
fn = re.sub(r"\bp\[([^\[\]]+)\]", r"__ldg(p + \1)", g[a:e])
g = g[:a] + fn + g[e:]
g = sub1(g, "r[j] = i < n ? src[i] : 0u;", "r[j] = i < n ? __ldg(src + i) : 0u;")
g = sub1(g, "const int4 xa = xp[0], xb = xp[1];", "const int4 xa = __ldg(xp), xb = __ldg(xp + 1);", 2)
g = sub1(g, "const int4 ha = hp[0], hb = hp[1];", "const int4 ha = __ldg(hp), hb = __ldg(hp + 1);")
g = sub1(g, "acc[c] = fmaf(dw * b.xd[(size_t) c * nb + kb], (float) sum, acc[c]);", "acc[c] = fmaf(dw * __ldg(b.xd + (size_t) c * nb + kb), (float) sum, acc[c]);")
g = sub1(g, "const float d = __half2float(__ushort_as_half(*(const uint16_t*) p));\n    const uint16_t* q = (const uint16_t*) (p + 2);",
         "const float d = __half2float(__ushort_as_half(__ldg((const uint16_t*) p)));\n    const uint16_t* q = (const uint16_t*) (p + 2);")
a = g.index("__device__ __forceinline__ void q8_block(")
e = g.index("\n}\n", a)
g = g[:a] + g[a:e].replace("const uint16_t v = q[j];", "const uint16_t v = __ldg(q + j);") + g[e:]
a = g.index("__device__ __forceinline__ void mx_block(")
e = g.index("\n}\n", a)
g = g[:a] + g[a:e].replace("e8m0_half(p[0])", "e8m0_half(__ldg(p))").replace("const uint32_t q = p[1 + j];", "const uint32_t q = __ldg(p + 1 + j);") + g[e:]
gg.write_text(g)
print("patched")
