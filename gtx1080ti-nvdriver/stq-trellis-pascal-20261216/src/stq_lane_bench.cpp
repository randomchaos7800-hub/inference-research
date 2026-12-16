// tests/dsv41/stq_lane_bench.cpp - one DeepSeek-V4.1-Flash routed expert (5120 -> 2304 -> 5120) on the CPU lane, one
// token, by format: the pack's i-quants (Strata's rows), Strata's EXL3 mul1 (vendor/exl3_cpu.cpp) and Basalt's STQ
// PAIR1 AVX2 rows (vendor/stq_pair_avx2.cpp).  Random weights, more experts than the caches hold, the engine's pool
// (a worker on every core but the caller's).  Prints ms an expert on one thread and on the pool, and GB/s of weights.
// --check: PAIR1 AVX2 rows against the scalar dequantized reference on one matrix.
//
//   stq_lane_bench [--threads 7] [--experts 24] [--check]
#include "../../src/dsv41/ds4_gguf_cpu.hpp"
#include "../../src/dsv41/ds4_pool.hpp"
#include "../../src/dsv41/vendor/stq_pair.hpp"
#include "strata/dsv41/exl3_cpu.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <memory>
#include <random>
#include <string>
#include <vector>

namespace gg = strata::ds4::gguf;
namespace kc = strata::dsv41k::cpu;
namespace sp = basalt::kernels::cpu;
using strata::ds4::Pool;

namespace {

constexpr int E = 5120, FF = 2304, RB = 64;
constexpr float kLim = 10.0f;

double now_ms() {
    return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now().time_since_epoch()).count();
}
uint16_t f2h(float f) {
    uint32_t u;
    std::memcpy(&u, &f, 4);
    const uint32_t s = (u >> 16) & 0x8000u;
    const int e = (int) ((u >> 23) & 0xff) - 127 + 15;
    const uint32_t m = (u >> 13) & 0x3ffu;
    return (uint16_t) (s | (uint32_t) std::max(1, std::min(30, e)) << 10 | m);
}
float swiglu(float g, float u) {
    g = std::min(g, kLim);
    u = std::min(std::max(u, -kLim), kLim);
    return g / (1.0f + std::exp(-g)) * u;
}

struct Bench {
    std::string name;
    size_t blob = 0;
    int n_exp = 0;
    std::vector<uint8_t> mem;
    std::function<void(Pool&, int)> call;   // one token through expert e
};

std::vector<int> core_cpus() {
    std::vector<int> first;
    for (int c = 0; c < 1024; ++c) {
        std::FILE* f = std::fopen(("/sys/devices/system/cpu/cpu" + std::to_string(c) + "/topology/thread_siblings_list").c_str(), "r");
        if (f == nullptr) break;
        int s0 = -1;
        if (std::fscanf(f, "%d", &s0) != 1) s0 = c;
        std::fclose(f);
        if (s0 == c) first.push_back(c);
    }
    return first;
}

int iq_type(const std::string& s) {
    if (s == "iq2_xxs") return 16;
    if (s == "iq2_xs") return 17;
    if (s == "iq1_m") return 29;
    if (s == "iq1_s") return 19;
    return -1;
}

// gate/up type tg, down td: the pack's per-layer mixes
std::unique_ptr<Bench> make_iq(const std::string& name, int tg, int td, int n_exp) {
    auto B = std::make_unique<Bench>();
    B->name = name;
    auto f = std::make_shared<gg::IqCpu>();
    std::string err;
    if (!gg::iq_cpu_fmt(tg, td, E, FF, *f, err)) {
        std::printf("%s: not run (%s)\n", name.c_str(), err.c_str());
        return nullptr;
    }
    const size_t g = (size_t) FF * f->gu_row, d = (size_t) E * f->d_row;
    B->blob = 2 * g + d;
    B->n_exp = n_exp;
    B->mem.resize(B->blob * n_exp);
    std::mt19937_64 rng(1234);
    for (auto& v : B->mem) v = (uint8_t) (rng() & 0xff);
    for (int e = 0; e < n_exp; ++e)
        for (int r = 0; r < 3; ++r) {   // a sane F16 d at the start of every 256-value block
            uint8_t* m = B->mem.data() + e * B->blob + (r == 0 ? 0 : r == 1 ? g : 2 * g);
            const int rows = r < 2 ? FF : E, k = r < 2 ? E : FF;
            const size_t rb = r < 2 ? f->gu_row : f->d_row, bb = rb / (size_t) (k / 256);
            for (size_t b = 0; b + bb <= (size_t) rows * rb; b += bb) {
                const uint16_t h = f2h(0.001f + 0.002f * (float) (rng() % 1000) / 1000.0f);
                std::memcpy(m + b, &h, 2);
            }
        }
    auto xq = std::make_shared<std::vector<uint8_t>>((size_t) E * 4), hq = std::make_shared<std::vector<uint8_t>>((size_t) E * 4);
    auto h = std::make_shared<std::vector<float>>(FF), y = std::make_shared<std::vector<float>>(E), x = std::make_shared<std::vector<float>>(E);
    for (int i = 0; i < E; ++i) (*x)[i] = 0.02f * std::sin(0.37f * (float) i);
    Bench* b = B.get();
    B->call = [=](Pool& pool, int e) {
        const uint8_t* base = b->mem.data() + (size_t) e * b->blob;
        gg::iq_cpu_quant(f->gu_act, x->data(), E, xq->data());
        pool.run(FF / RB, [&](int j) {
            const void* ap[1] = {xq->data()};
            float* hp[1] = {h->data()};
            gg::iq_cpu_gate_up(*f, base, base + g, ap, 1, hp, j * RB, (j + 1) * RB, kLim);
        });
        gg::iq_cpu_quant(f->d_act, h->data(), FF, hq->data());
        pool.run(E / RB, [&](int j) {
            const void* ap[1] = {hq->data()};
            float* yp[1] = {y->data()};
            gg::iq_cpu_down(*f, base + 2 * g, ap, 1, yp, j * RB, (j + 1) * RB);
        });
    };
    return B;
}

std::vector<uint16_t> unit_scales(int n, std::mt19937_64& rng) {
    std::vector<uint16_t> v(n);
    for (auto& s : v) s = (rng() & 1) ? 0x3c00 : 0xbc00;   // +-1
    return v;
}

// Strata's EXL3 mul1 experts at K bits (the engine's band kernels: 128 outputs a job)
std::unique_ptr<Bench> make_exl3(int K, int n_exp) {
    auto B = std::make_unique<Bench>();
    B->name = "exl3_k" + std::to_string(K);
    const size_t tg = (size_t) E / 16 * FF / 16 * 32 * K, td = tg;
    B->blob = 2 * tg + td;
    B->n_exp = n_exp;
    B->mem.resize(B->blob * n_exp);
    std::mt19937_64 rng(99);
    for (size_t i = 0; i < B->mem.size(); i += 8) {
        const uint64_t r = rng();
        std::memcpy(B->mem.data() + i, &r, std::min<size_t>(8, B->mem.size() - i));
    }
    auto sg = std::make_shared<std::vector<uint16_t>>(unit_scales(E, rng)), vg = std::make_shared<std::vector<uint16_t>>(unit_scales(FF, rng));
    auto x = std::make_shared<std::vector<float>>(E), xh = std::make_shared<std::vector<float>>(E), xh2 = std::make_shared<std::vector<float>>(E);
    auto g = std::make_shared<std::vector<float>>(FF), u = std::make_shared<std::vector<float>>(FF), y = std::make_shared<std::vector<float>>(E);
    for (int i = 0; i < E; ++i) (*x)[i] = 0.02f * std::sin(0.37f * (float) i);
    Bench* b = B.get();
    B->call = [=](Pool& pool, int e) {
        const uint8_t* base = b->mem.data() + (size_t) e * b->blob;
        kc::Exl3Part mg{(const uint32_t*) base, sg->data(), vg->data(), E, FF, K};
        kc::Exl3Part mu{(const uint32_t*) (base + tg), sg->data(), vg->data(), E, FF, K};
        kc::Exl3Part md{(const uint32_t*) (base + 2 * tg), vg->data(), sg->data(), FF, E, K};
        const float sx = kc::exl3_cpu_prepare(mg, x->data(), xh->data());
        pool.run(2 * FF / 128, [&](int j) {
            if (j < FF / 128) kc::exl3_cpu_band(mg, xh->data(), sx, j * 128, g->data() + j * 128);
            else kc::exl3_cpu_band(mu, xh->data(), sx, (j - FF / 128) * 128, u->data() + (j - FF / 128) * 128);
        });
        for (int i = 0; i < FF; ++i) (*g)[i] = swiglu((*g)[i], (*u)[i]);
        const float sh = kc::exl3_cpu_prepare(md, g->data(), xh2->data());
        pool.run(E / 128, [&](int j) { kc::exl3_cpu_band(md, xh2->data(), sh, j * 128, y->data() + j * 128); });
    };
    return B;
}

// Basalt's STQ PAIR1 rows at rate n (n/16 bits a weight), gate/up and down alike; 64 rows a job
std::unique_ptr<Bench> make_stq(int n, int n_exp) {
    auto B = std::make_unique<Bench>();
    char nm[32];
    std::snprintf(nm, sizeof nm, "stq_n%d(%.3fbpw)", n, n / 16.0);
    B->name = nm;
    const size_t tg = sp::stq_pair_matrix_bytes(n, E, FF), td = tg;
    B->blob = 2 * tg + td;
    B->n_exp = n_exp;
    B->mem.resize(B->blob * n_exp);
    std::mt19937_64 rng(7);
    for (size_t i = 0; i < B->mem.size(); i += 8) {
        const uint64_t r = rng();
        std::memcpy(B->mem.data() + i, &r, std::min<size_t>(8, B->mem.size() - i));
    }
    auto sg = std::make_shared<std::vector<uint16_t>>(unit_scales(E, rng)), vg = std::make_shared<std::vector<uint16_t>>(unit_scales(FF, rng));
    auto ag = std::make_shared<sp::Exl3Act>(), ad = std::make_shared<sp::Exl3Act>();
    auto x = std::make_shared<std::vector<float>>(E), g = std::make_shared<std::vector<float>>(FF),
         u = std::make_shared<std::vector<float>>(FF), y = std::make_shared<std::vector<float>>(E);
    for (int i = 0; i < E; ++i) (*x)[i] = 0.02f * std::sin(0.37f * (float) i);
    Bench* b = B.get();
    B->call = [=](Pool& pool, int e) {
        const uint8_t* base = b->mem.data() + (size_t) e * b->blob;
        sp::stq_prep(x->data(), sg->data(), E, *ag);   // (gate and up share suh here; the format has one each)
        const sp::Exl3Act* ap[1] = {ag.get()};
        pool.run(2 * FF / RB, [&](int j) {
            const bool up = j >= FF / RB;
            const int r0 = (j % (FF / RB)) * RB;
            float* op[1] = {up ? u->data() : g->data()};
            sp::exl3_detail::stq_rows_avx2(n, base + (up ? tg : 0), E, ap, 1, op, r0, r0 + RB);
        });
        sp::stq_finish(g->data(), vg->data(), 0, FF);
        sp::stq_finish(u->data(), vg->data(), 0, FF);
        for (int i = 0; i < FF; ++i) (*g)[i] = swiglu((*g)[i], (*u)[i]);
        sp::stq_prep(g->data(), vg->data(), FF, *ad);
        const sp::Exl3Act* dp[1] = {ad.get()};
        pool.run(E / RB, [&](int j) {
            float* op[1] = {y->data()};
            sp::exl3_detail::stq_rows_avx2(n, base + 2 * tg, FF, dp, 1, op, j * RB, (j + 1) * RB);
        });
        sp::stq_finish(y->data(), sg->data(), 0, E);
    };
    return B;
}

double time_expert(Bench& B, Pool& pool) {
    int e = 0;
    for (const double t0 = now_ms(); now_ms() - t0 < 100.0;) B.call(pool, (e++) % B.n_exp);
    double best = 1e30;
    for (int round = 0; round < 5; ++round) {
        std::vector<double> t;
        for (int k = 0; k < 8; ++k) {
            const double t0 = now_ms();
            B.call(pool, (e++) % B.n_exp);
            t.push_back(now_ms() - t0);
        }
        std::sort(t.begin(), t.end());
        best = std::min(best, t[t.size() / 2]);
    }
    return best;
}

int check_stq(int n) {
    std::mt19937_64 rng(5);
    const int K = E, N = FF;
    std::vector<uint8_t> w(sp::stq_pair_matrix_bytes(n, K, N));
    for (auto& v : w) v = (uint8_t) rng();
    std::vector<uint16_t> one(K, 0x3c00);
    std::vector<float> x(K), inner((size_t) N * K), out(N);
    for (int i = 0; i < K; ++i) x[i] = std::sin(0.11f * i) + 0.01f * (float) (rng() % 100);
    auto a = std::make_unique<sp::Exl3Act>();
    sp::stq_prep(x.data(), one.data(), K, *a);
    const sp::Exl3Act* ap[1] = {a.get()};
    float* op[1] = {out.data()};
    sp::exl3_detail::stq_rows_avx2(n, w.data(), K, ap, 1, op, 0, N);
    sp::stq_dequant_inner(n, w.data(), K, N, inner.data(), true);
    // reference: inner . H(x) in double from the same float H(x) the prep quantized (recomputed unquantized)
    std::vector<float> xh(K);
    for (int b = 0; b < K / 128; ++b)
        for (int i = 0; i < 128; ++i) xh[b * 128 + i] = a->qi[b * 128 + i] * a->d[b];
    double maxrel = 0, num = 0, den = 0;
    for (int r = 0; r < N; ++r) {
        double s = 0;
        for (int k = 0; k < K; ++k) s += (double) inner[(size_t) r * K + k] * xh[k];
        num += (s - out[r]) * (s - out[r]);
        den += s * s;
        maxrel = std::max(maxrel, std::fabs(s - out[r]) / (std::fabs(s) + 1e-3));
    }
    const double rel = std::sqrt(num / den);
    // the same against the FP16-rounded halfSumScaled weights (what a GPU decode gives): at most half an FP16 step a weight
    std::vector<float> inner16((size_t) N * K);
    sp::stq_dequant_inner(n, w.data(), K, N, inner16.data(), false);
    double n16 = 0;
    for (int r = 0; r < N; ++r) {
        double s = 0, s16 = 0;
        for (int k = 0; k < K; ++k) {
            s += (double) inner[(size_t) r * K + k] * xh[k];
            s16 += (double) inner16[(size_t) r * K + k] * xh[k];
        }
        n16 += (s16 - out[r]) * (s16 - out[r]);
    }
    std::printf("check stq n=%d, %d x %d: AVX2 rows vs scalar reference (exact halves) rel RMS %.3e%s; vs FP16-rounded "
                "weights %.3e\n", n, K, N, rel, rel < 1e-5 ? " OK" : " FAIL", std::sqrt(n16 / den));
    return rel < 1e-5 ? 0 : 1;
}

}  // namespace

int main(int argc, char** argv) {
    int threads = 7, n_exp = 24;
    bool check = false;
    for (int i = 1; i < argc; ++i) {
        const std::string a = argv[i];
        if (a == "--threads" && i + 1 < argc) threads = std::atoi(argv[++i]);
        else if (a == "--experts" && i + 1 < argc) n_exp = std::atoi(argv[++i]);
        else if (a == "--check") check = true;
    }
    if (check) {
        int bad = 0;
        for (int n : {24, 28, 32, 40, 64}) bad += check_stq(n);
        return bad;
    }
    const std::vector<int> cores = core_cpus();
    std::vector<int> pin(cores.begin() + 1, cores.end());
    Pool pool1(0, {}, 20000);
    Pool pooln(threads - 1, pin, 20000);
    cpu_set_t set;
    CPU_ZERO(&set);
    CPU_SET(cores[0], &set);
    sched_setaffinity(0, sizeof set, &set);
    std::printf("%d threads (%zu physical cores), %d experts a format\n", threads, cores.size(), n_exp);
    std::vector<std::unique_ptr<Bench>> all;
    all.push_back(make_iq("iq2_xxs/iq2_xxs", 16, 16, n_exp));
    all.push_back(make_iq("iq1_m/iq1_m", 29, 29, n_exp));
    all.push_back(make_iq("iq2_xs/iq2_xs", 17, 17, n_exp));
    all.push_back(make_exl3(2, n_exp));
    for (int n : {24, 28, 32, 40}) all.push_back(make_stq(n, n_exp));
    std::printf("%-22s %9s %12s %12s %10s\n", "format", "MB/expert", "1 thread ms", "pool ms", "pool GB/s");
    for (auto& B : all) {
        if (!B) continue;
        const double t1 = time_expert(*B, pool1), tn = time_expert(*B, pooln);
        std::printf("%-22s %9.2f %12.3f %12.3f %10.2f\n", B->name.c_str(), B->blob / 1e6, t1, tn, B->blob / tn / 1e6);
        B->mem.clear();
        B->mem.shrink_to_fit();
    }
    return 0;
}
