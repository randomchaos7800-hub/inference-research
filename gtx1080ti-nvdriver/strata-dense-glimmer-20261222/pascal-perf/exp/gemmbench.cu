// Microbench: the two cuBLAS calls a tiled prefill can make on a card without tensor cores.
// A = dequantized weight panel (K x rows), B = activations (K x T), C = rows x T, as in glimmer_engine.cu section 4c.
#include <cublas_v2.h>
#include <cuda_fp16.h>
#include <cuda_runtime.h>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <vector>
static double now() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }
__global__ void fill16(__half* p, size_t n) { size_t i = blockIdx.x * (size_t)blockDim.x + threadIdx.x; if (i < n) p[i] = __float2half(((i * 2654435761u) % 2001) / 1000.0f - 1.0f); }
__global__ void fill32(float* p, size_t n) { size_t i = blockIdx.x * (size_t)blockDim.x + threadIdx.x; if (i < n) p[i] = ((i * 2654435761u) % 2001) / 1000.0f - 1.0f; }
int main(int argc, char** argv) {
    const int K = 6656; const int rows = argc > 1 ? atoi(argv[1]) : 1232; const int reps = 12;
    cublasHandle_t h; cublasCreate(&h);
    const float alpha = 1.0f, beta = 0.0f;
    for (int T : {16, 32, 64, 128, 256}) {
        __half *a16, *b16; float *a32, *b32, *c;
        cudaMalloc(&a16, (size_t)K * rows * 2); cudaMalloc(&b16, (size_t)K * T * 2);
        cudaMalloc(&a32, (size_t)K * rows * 4); cudaMalloc(&b32, (size_t)K * T * 4); cudaMalloc(&c, (size_t)rows * T * 4);
        fill16<<<((size_t)K * rows + 255) / 256, 256>>>(a16, (size_t)K * rows); fill16<<<((size_t)K * T + 255) / 256, 256>>>(b16, (size_t)K * T);
        fill32<<<((size_t)K * rows + 255) / 256, 256>>>(a32, (size_t)K * rows); fill32<<<((size_t)K * T + 255) / 256, 256>>>(b32, (size_t)K * T);
        double t16 = 0, t32 = 0;
        for (int r = 0; r < reps + 2; ++r) {
            cudaDeviceSynchronize(); double t0 = now();
            cublasGemmEx(h, CUBLAS_OP_T, CUBLAS_OP_N, rows, T, K, &alpha, a16, CUDA_R_16F, K, b16, CUDA_R_16F, K, &beta, c, CUDA_R_32F, rows, CUBLAS_COMPUTE_32F, CUBLAS_GEMM_DEFAULT);
            cudaDeviceSynchronize(); double t1 = now();
            cublasSgemm(h, CUBLAS_OP_T, CUBLAS_OP_N, rows, T, K, &alpha, a32, K, b32, K, &beta, c, rows);
            cudaDeviceSynchronize(); double t2 = now();
            if (r >= 2) { t16 += t1 - t0; t32 += t2 - t1; }
        }
        const double gf = 2.0 * rows * (double)T * K / 1e9;
        printf("rows=%d T=%3d  gemmEx16F %.3f ms (%.0f GFLOP/s)   sgemm %.3f ms (%.0f GFLOP/s)   ratio %.2f\n", rows, T, t16 / reps * 1e3, gf / (t16 / reps), t32 / reps * 1e3, gf / (t32 / reps), t16 / t32);
        cudaFree(a16); cudaFree(b16); cudaFree(a32); cudaFree(b32); cudaFree(c);
    }
    return 0;
}
