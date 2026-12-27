/* STREAM-style memory bandwidth: copy and triad, best of 10, arrays of 400 MB each (well past 32 MB L3). STREAM counting: no write-allocate traffic included. */
#include <stdio.h>
#include <stdlib.h>
#include <omp.h>
#define N 50000000L
int main(void){double*a=aligned_alloc(64,N*8),*b=aligned_alloc(64,N*8),*c=aligned_alloc(64,N*8);double bc=1e9,bt=1e9,br=1e9;volatile double sink;
#pragma omp parallel for schedule(static)
 for(long i=0;i<N;i++){a[i]=1;b[i]=2;c[i]=0;}
 for(int k=0;k<10;k++){double t=omp_get_wtime();
#pragma omp parallel for schedule(static)
  for(long i=0;i<N;i++)c[i]=a[i];
  t=omp_get_wtime()-t;if(t<bc)bc=t;t=omp_get_wtime();
#pragma omp parallel for schedule(static)
  for(long i=0;i<N;i++)a[i]=b[i]+3.0*c[i];
  t=omp_get_wtime()-t;if(t<bt)bt=t;double s=0;t=omp_get_wtime();
#pragma omp parallel for simd schedule(static) reduction(+:s)
  for(long i=0;i<N;i++)s+=a[i];
  t=omp_get_wtime()-t;if(t<br)br=t;sink=s;}
 printf("threads %d copy %.1f GB/s triad %.1f GB/s read %.1f GB/s\n",omp_get_max_threads(),16e-9*N/bc,24e-9*N/bt,8e-9*N/br);return 0;}
