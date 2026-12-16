// tests/dsv41/stq_gpu_bench.cu - STQ-Trellis PAIR1 single-token expert matvec on a Pascal GPU (sm_61, CUDA cores, no
// tensor cores, no FP16 arithmetic): our own kernel, not Basalt's (Basalt's GPU kernels need sm_80+ MMA).  Decodes the
// pair-major tiles (Basalt/Sushi PAIR1 format, MIT) and multiplies by an H-rotated F32 activation.  Two decodes:
//   cvt: the two FP16 halves converted (F2F) and added in F32 - the halves' exact sum, as Basalt's CPU kernels;
//   int: the same exact sum with integer ops only (Basalt's half_signed_from_raw) and one magic-number float conversion.
// 6 experts x gate/up/down a launch set, as one layer of the engine's token path; the time of 40 layers.  --check
// compares one matrix against a host double reference.
//   stq_gpu_bench [--n 28] [--dev 0] [--check]
#include <cuda_fp16.h>
#include <cuda_runtime.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <string>
#include <vector>

#define CK(x) do { cudaError_t e_ = (x); if (e_ != cudaSuccess) { std::printf("CUDA error %s at %d\n", cudaGetErrorString(e_), __LINE__); std::exit(2); } } while (0)

struct Row { uint32_t mult, rot, mask0, mask1; };
static const Row kRows[21] = {   // Sushi's PAIR1_ROWS (src/exl3/expert_exl3.zig, MIT), n = 24, 26, .., 64
    {0x58F41BF3u, 3, 0x8ED78C13u, 0x8EEE8C03u},   {0x58F41BF3u, 3, 0x8ED78C13u, 0x8EEE8C03u},
    {0x7AA2BE15u, 3, 0x8ED78C13u, 0x8ECE8C03u},   {0x7B229E11u, 3, 0x8ED78C13u, 0x8ECE8C03u},
    {0x3B22BE15u, 3, 0x8ED78C13u, 0x8ECE8C03u},   {0x46C63E17u, 19, 0x8F9A8E6Eu, 0x8E258FFEu},
    {0x46C63E17u, 19, 0x8F9A8E6Eu, 0x8E258FFEu},  {0x46C63E17u, 19, 0x8E6E8F9Au, 0x8E258FFEu},
    {0x46C63E17u, 19, 0x8F9A8E6Eu, 0x8E258FFEu},  {0xF75D60FFu, 19, 0x8E6E8F9Au, 0x8E258FFEu},
    {0xF75D60FFu, 19, 0x8E6E8F9Au, 0x8E258FFEu},  {0xF75D60FFu, 19, 0x8E6E8F9Au, 0x8E258FFEu},
    {0xF75D60FFu, 19, 0x8E6E8F9Au, 0x8E258FFEu},  {0xF75D60FFu, 19, 0x8E6E8F9Au, 0x8E258FFEu},
    {0xF75D60FFu, 19, 0x8E6E8F9Au, 0x8E258FFEu},  {0xF75D60FFu, 19, 0x8E6E8F9Au, 0x8E258FFEu},
    {0x82439F67u, 19, 0x8E6E8F9Au, 0x8E258FAEu},  {0xE2C7FC0Du, 19, 0x8F408FB0u, 0x8F918F89u},
    {0xE2C7FC0Du, 19, 0x8F408FA0u, 0x8F118FC9u},  {0xE2C7FC0Du, 19, 0x8F408FA0u, 0x8F118FC9u},
    {0xE2C7FC0Du, 19, 0x8F408FA0u, 0x8F118FC9u},
};

__device__ __forceinline__ float half_pair_sum_cvt(uint32_t h) {
    const float2 f = __half22float2(*reinterpret_cast<const __half2*>(&h));
    return f.x + f.y;
}
// exact |h| * 2^24 of a masked half (exponent bits 14..12 clear), signed; Basalt's half_signed_from_raw
__device__ __forceinline__ int half_int(uint32_t raw16, uint32_t mabs) {
    const int x = (int) (raw16 & mabs);
    const int u = x + max(x - 2048, 0);
    const int mag = u + max(u - 4096, 0);
    return (raw16 & 0x8000u) ? -mag : mag;
}

// grid (OT/2, experts); 128 threads; a thread takes tile pairs kt = tid, tid + 128, ..: two tiles (outputs 32 p .. 32 p + 31)
// of 16 inputs.  y[e][o] = sum_k inner[o][k] x[e][k] (times 4096 for the int path's scale, folded into `scale`).
template <int N, bool INT>
__global__ void __launch_bounds__(128) stq_mv(const uint8_t* __restrict__ w, size_t w_stride, int n_in,
                                              const float* __restrict__ x, size_t x_stride, float* __restrict__ y,
                                              size_t y_stride, Row r, float scale) {
    constexpr int NW = N / 2;   // uint32 words a tile
    const int e = blockIdx.y, p = blockIdx.x, it = n_in / 16;
    const uint8_t* we = w + (size_t) e * w_stride + (size_t) p * it * 4 * N;
    const float* xe = x + (size_t) e * x_stride;
    float acc[32];
#pragma unroll
    for (int i = 0; i < 32; ++i) acc[i] = 0.0f;
    const uint32_t rot = r.rot, m1 = r.mask1, m0 = r.mask0;
    for (int kt = threadIdx.x; kt < it; kt += 128) {
        float xv[16];
        const float4* x4 = reinterpret_cast<const float4*>(xe + 16 * kt);
#pragma unroll
        for (int q = 0; q < 4; ++q) {
            const float4 v = __ldg(x4 + q);
            xv[4 * q] = v.x; xv[4 * q + 1] = v.y; xv[4 * q + 2] = v.z; xv[4 * q + 3] = v.w;
        }
        uint32_t wd[2 * NW];
        const uint32_t* src = reinterpret_cast<const uint32_t*>(we + (size_t) kt * 4 * N);
#pragma unroll
        for (int i = 0; i < 2 * NW; ++i) wd[i] = __ldg(src + i);
#pragma unroll
        for (int t = 0; t < 2; ++t) {
#pragma unroll
            for (int j = 0; j < 128; ++j) {
                constexpr int dummy = 0;
                (void) dummy;
                const int en = ((2 * j + 2) * N) >> 4;
                const int hi = (en - 1) / 32, lo = (hi + NW - 1) % NW, sh = (hi + 1) * 32 - en;
                const uint32_t cw = __funnelshift_r(wd[t * NW + hi], wd[t * NW + lo], sh) & 0xffffu;
                const uint32_t prod = cw * r.mult;
                const uint32_t rp = (prod << rot) | (prod >> (32 - rot));
                float w0, w1;
                if (INT) {
                    const uint32_t a = prod & m0, b = rp & m1;
                    w0 = (float) (half_int(a & 0xffffu, 0x0fffu) + half_int(a >> 16, 0x0fffu));
                    w1 = (float) (half_int(b & 0xffffu, 0x0fffu) + half_int(b >> 16, 0x0fffu));
                } else {
                    w0 = half_pair_sum_cvt(prod & m0);
                    w1 = half_pair_sum_cvt(rp & m1);
                }
                const int in = 2 * ((j / 4) % 4) + 8 * (j % 2), out = j / 16 + 8 * ((j % 4) / 2);
                acc[16 * t + out] = fmaf(w0, xv[in], acc[16 * t + out]);
                acc[16 * t + out] = fmaf(w1, xv[in + 1], acc[16 * t + out]);
            }
        }
    }
    __shared__ float red[128][33];
#pragma unroll
    for (int i = 0; i < 32; ++i) red[threadIdx.x][i] = acc[i];
    __syncthreads();
    if (threadIdx.x < 32) {
        float s = 0.0f;
        for (int i = 0; i < 128; ++i) s += red[i][threadIdx.x];
        y[(size_t) e * y_stride + 32 * p + threadIdx.x] = s * scale;
    }
}

// the output side: v = H(v) per 128 values (svh = 1 here), one block a 128-block
__global__ void had128(float* v, size_t stride) {
    __shared__ float s[128];
    float* b = v + (size_t) blockIdx.y * stride + 128 * blockIdx.x;
    s[threadIdx.x] = b[threadIdx.x];
    __syncthreads();
    for (int h = 1; h < 128; h *= 2) {
        const int i = threadIdx.x;
        float val = s[i], o = s[i ^ h];
        __syncthreads();
        s[i] = (i & h) ? o - val : val + o;
        __syncthreads();
    }
    b[threadIdx.x] = s[threadIdx.x] * 0.08838834764831845f;
}

template <int N, bool INT>
void launch(const uint8_t* w, size_t ws, int n_in, int n_out, const float* x, size_t xs, float* y, size_t ys, int ne,
            cudaStream_t st) {
    const Row& r = kRows[(N - 24) / 2];
    Row rr = r;
    if (INT && r.rot == 19) rr.mask1 = (r.mask1 >> 16) | (r.mask1 << 16), rr.rot = 3;   // Basalt's rot 19 -> 3 trick
    stq_mv<N, INT><<<dim3(n_out / 32, ne), 128, 0, st>>>(w, ws, n_in, x, xs, y, ys, INT ? rr : r, INT ? 1.0f / 16777216.0f : 1.0f);
    had128<<<dim3(n_out / 128, ne), 128, 0, st>>>(y, ys);
}

static uint16_t hbits(float f) { __half h = __float2half_rn(f); uint16_t b; std::memcpy(&b, &h, 2); return b; }
static float hval(uint16_t b) { __half h; std::memcpy(&h, &b, 2); return __half2float(h); }

template <int N>
int run(int dev, bool check) {
    CK(cudaSetDevice(dev));
    cudaDeviceProp pr;
    CK(cudaGetDeviceProperties(&pr, dev));
    constexpr int E = 5120, FF = 2304, NE = 6, L = 40;
    const size_t gb = (size_t) E * FF * N / 128, blob = 3 * gb;
    // 40 layers x 6 experts of distinct memory, more than the L2 holds
    const size_t total = blob * NE * L;
    std::vector<uint8_t> h(total);
    std::mt19937_64 rng(11);
    for (size_t i = 0; i < total; i += 8) { const uint64_t v = rng(); std::memcpy(&h[i], &v, std::min<size_t>(8, total - i)); }
    uint8_t* dw;
    CK(cudaMalloc(&dw, total));
    CK(cudaMemcpy(dw, h.data(), total, cudaMemcpyHostToDevice));
    float *dx, *dh, *dy;
    CK(cudaMalloc(&dx, sizeof(float) * E * NE));
    CK(cudaMalloc(&dh, sizeof(float) * 2 * FF * NE));
    CK(cudaMalloc(&dy, sizeof(float) * E * NE));
    std::vector<float> hx((size_t) E * NE);
    for (auto& v : hx) v = std::sin(0.1f * (float) (rng() % 1000));
    CK(cudaMemcpy(dx, hx.data(), hx.size() * 4, cudaMemcpyHostToDevice));
    cudaStream_t st;
    CK(cudaStreamCreate(&st));
    if (check) {
        // gate of expert 0 of layer 0 vs a host double reference on the inner weights (exact halves), then H
        for (int v = 0; v < 2; ++v) {
            if (v == 0) launch<N, false>(dw, blob, E, FF, dx, E, dh, 2 * FF, 1, st);
            else launch<N, true>(dw, blob, E, FF, dx, E, dh, 2 * FF, 1, st);
            std::vector<float> got(FF);
            CK(cudaMemcpy(got.data(), dh, FF * 4, cudaMemcpyDeviceToHost));
            const Row& r = kRows[(N - 24) / 2];
            std::vector<double> ref(FF, 0.0);
            const int it = E / 16;
            for (int nt = 0; nt < FF / 16; ++nt)
                for (int kt = 0; kt < it; ++kt) {
                    const uint8_t* tile = h.data() + (size_t) ((nt / 2) * it + kt) * 4 * N + (size_t) (nt % 2) * 2 * N;
                    for (int j = 0; j < 128; ++j) {
                        const int en = ((2 * j + 2) * N) >> 4, nw = N / 2, hi = (en - 1) / 32, lo = (hi + nw - 1) % nw;
                        uint32_t a, b;
                        std::memcpy(&a, tile + 4 * lo, 4);
                        std::memcpy(&b, tile + 4 * hi, 4);
                        const uint32_t cw = (uint32_t) ((((uint64_t) a << 32) | b) >> ((hi + 1) * 32 - en)) & 0xffffu;
                        const uint32_t prod = cw * r.mult, rp = (prod << r.rot) | (prod >> (32 - r.rot));
                        const uint32_t h0 = prod & r.mask0, h1 = rp & r.mask1;
                        const double w0 = (double) hval(h0 & 0xffff) + hval(h0 >> 16), w1 = (double) hval(h1 & 0xffff) + hval(h1 >> 16);
                        const int in = 2 * ((j / 4) % 4) + 8 * (j % 2), out = j / 16 + 8 * ((j % 4) / 2);
                        ref[16 * nt + out] += w0 * hx[16 * kt + in] + w1 * hx[16 * kt + in + 1];
                    }
                }
            for (int b = 0; b < FF; b += 128) {   // H on the reference
                for (int hh = 1; hh < 128; hh *= 2)
                    for (int i = 0; i < 128; i += 2 * hh)
                        for (int k = i; k < i + hh; ++k) { const double p = ref[b + k], q = ref[b + k + hh]; ref[b + k] = p + q; ref[b + k + hh] = p - q; }
                for (int i = 0; i < 128; ++i) ref[b + i] /= std::sqrt(128.0);
            }
            double num = 0, den = 0;
            for (int i = 0; i < FF; ++i) { num += (got[i] - ref[i]) * (got[i] - ref[i]); den += ref[i] * ref[i]; }
            std::printf("check n=%d %s decode: GPU vs host double reference rel RMS %.3e%s\n", N, v ? "int" : "cvt",
                        std::sqrt(num / den), std::sqrt(num / den) < 1e-5 ? " OK" : " FAIL");
        }
        return 0;
    }
    auto token = [&](bool INT) {   // 40 layers: gate+up (one launch each), down
        for (int l = 0; l < L; ++l) {
            const uint8_t* base = dw + (size_t) l * NE * blob;
            if (INT) {
                launch<N, true>(base, blob, E, FF, dx, E, dh, 2 * FF, NE, st);
                launch<N, true>(base + gb, blob, E, FF, dx, E, dh + FF, 2 * FF, NE, st);
                launch<N, true>(base + 2 * gb, blob, FF, E, dh, 2 * FF, dy, E, NE, st);
            } else {
                launch<N, false>(base, blob, E, FF, dx, E, dh, 2 * FF, NE, st);
                launch<N, false>(base + gb, blob, E, FF, dx, E, dh + FF, 2 * FF, NE, st);
                launch<N, false>(base + 2 * gb, blob, FF, E, dh, 2 * FF, dy, E, NE, st);
            }
        }
    };
    cudaEvent_t e0, e1;
    CK(cudaEventCreate(&e0));
    CK(cudaEventCreate(&e1));
    for (int v = 0; v < 2; ++v) {
        for (int i = 0; i < 20; ++i) token(v == 1);   // warm-up, clocks up
        float best = 1e30f;
        for (int rep = 0; rep < 5; ++rep) {
            CK(cudaEventRecord(e0, st));
            for (int i = 0; i < 10; ++i) token(v == 1);
            CK(cudaEventRecord(e1, st));
            CK(cudaEventSynchronize(e1));
            float ms;
            CK(cudaEventElapsedTime(&ms, e0, e1));
            best = std::min(best, ms / 10);
        }
        CK(cudaGetLastError());
        const double per_exp = best * 1e3 / (NE * L);
        std::printf("%s n=%d (%.3f bpw) %s decode: 6 experts x 40 layers %.2f ms/token, %.1f us an expert, %.1f GB/s of "
                    "weights, %.3f Tweights/s\n", pr.name, N, N / 16.0, v ? "int" : "cvt", best, per_exp,
                    blob / per_exp / 1e3, 3.0 * E * FF / per_exp / 1e6);
    }
    return 0;
}

int main(int argc, char** argv) {
    int n = 28, dev = 0;
    bool check = false;
    for (int i = 1; i < argc; ++i) {
        const std::string a = argv[i];
        if (a == "--n" && i + 1 < argc) n = std::atoi(argv[++i]);
        else if (a == "--dev" && i + 1 < argc) dev = std::atoi(argv[++i]);
        else if (a == "--check") check = true;
    }
    switch (n) {
        case 24: return run<24>(dev, check);
        case 28: return run<28>(dev, check);
        case 32: return run<32>(dev, check);
        case 40: return run<40>(dev, check);
        default: std::printf("n %d not built (24, 28, 32, 40)\n", n); return 1;
    }
}
