// p2p_check: direct copies between two CUDA cards, byte for byte. Exit 0 exact, 1 wrong bytes, 2 not available, 3 CUDA error.
#include <cuda_runtime.h>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <chrono>
#include <vector>
#define CK(x) do{ cudaError_t e=(x); if(e!=cudaSuccess){ printf("ERR %s: %s\n",#x,cudaGetErrorString(e)); fflush(stdout); exit(3);} }while(0)
int main(int c,char**v){ setvbuf(stdout,0,_IONBF,0); size_t mb=c>1?atoi(v[1]):1, n=mb<<20; int reps=c>2?atoi(v[2]):1, k=0; CK(cudaGetDeviceCount(&k)); if(k<2){printf("need 2 cards, have %d\n",k);return 2;}
 for(int i=0;i<2;i++){ char b[32]; CK(cudaDeviceGetPCIBusId(b,32,i)); cudaDeviceProp p; CK(cudaGetDeviceProperties(&p,i)); printf("dev%d %s %s\n",i,b,p.name);}
 int a01=0,a10=0; CK(cudaDeviceCanAccessPeer(&a01,0,1)); CK(cudaDeviceCanAccessPeer(&a10,1,0)); printf("canAccessPeer 0->1 %d 1->0 %d\n",a01,a10); if(!a01||!a10) return 2;
 uint8_t *d[2],*h,*g; CK(cudaHostAlloc((void**)&h,n,0)); CK(cudaHostAlloc((void**)&g,n,0));
 for(int i=0;i<2;i++){ CK(cudaSetDevice(i)); CK(cudaMalloc((void**)&d[i],n)); }
 for(int i=0;i<2;i++){ CK(cudaSetDevice(i)); CK(cudaDeviceEnablePeerAccess(1-i,0)); } printf("peer access on\n");
 int bad=0; for(int s=0;s<2;s++){ int t=1-s; for(int r=0;r<reps;r++){ uint32_t x=12345u+r*77+s; for(size_t i=0;i<n/4;i++){ x^=x<<13;x^=x>>17;x^=x<<5; ((uint32_t*)h)[i]=x; }
   CK(cudaSetDevice(s)); CK(cudaMemcpy(d[s],h,n,cudaMemcpyHostToDevice)); CK(cudaSetDevice(t)); CK(cudaMemset(d[t],0xAB,n)); CK(cudaDeviceSynchronize());
   CK(cudaSetDevice(s)); printf("copy %d->%d %zu MB ... ",s,t,mb); auto t0=std::chrono::steady_clock::now(); CK(cudaMemcpyPeer(d[t],t,d[s],s,n)); CK(cudaDeviceSynchronize()); double q=std::chrono::duration<double>(std::chrono::steady_clock::now()-t0).count();
   CK(cudaSetDevice(t)); CK(cudaMemcpy(g,d[t],n,cudaMemcpyDeviceToHost)); size_t w=0; for(size_t i=0;i<n;i++) w+=g[i]!=h[i]; bad+=w>0; printf("%.2f GB/s, wrong bytes %zu of %zu\n",n/q/1e9,w,n); } }
 return bad?1:0; }
