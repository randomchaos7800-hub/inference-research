#include <dlfcn.h>
#include <stdio.h>
#include <time.h>
typedef int CUresult; typedef void *CUcontext; typedef int CUdevice;
static void (*iot_mark)(const char*);
#define M(s) do{if(iot_mark)iot_mark(s);}while(0)
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec*1e3+t.tv_nsec/1e6;}
int main(void){ iot_mark=dlsym(RTLD_DEFAULT,"iot_mark");
  double t0=now();
  void *cu=dlopen("libcuda.so.1",RTLD_NOW); if(!cu){fprintf(stderr,"%s\n",dlerror());return 1;}
  CUresult (*cuInit)(unsigned)=dlsym(cu,"cuInit");
  CUresult (*cuDeviceGet)(CUdevice*,int)=dlsym(cu,"cuDeviceGet");
  CUresult (*cuCtxCreate)(CUcontext*,unsigned,CUdevice)=dlsym(cu,"cuCtxCreate_v2");
  CUresult (*cuCtxDestroy)(CUcontext)=dlsym(cu,"cuCtxDestroy_v2");
  M("init0"); double t1=now(); if(cuInit(0)) return 2; double t2=now();
  CUdevice d; cuDeviceGet(&d,0); CUcontext c;
  M("create0"); double t3=now(); if(cuCtxCreate(&c,0,d)) return 3; double t4=now(); M("create1");
  cuCtxDestroy(c); double t5=now(); M("destroy1");
  printf("cuInit %.1f ms  cuCtxCreate %.1f ms  destroy %.1f ms  total %.1f ms\n",t2-t1,t4-t3,t5-t4,t5-t0);
  return 0;}
