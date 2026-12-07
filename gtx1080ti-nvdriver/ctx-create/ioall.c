#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdarg.h>
#include <stdint.h>
#include <time.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#define MAXE 200000
struct ev { double t, dt; unsigned long req; uint32_t a, b, st; int kind, fd; const char *mark; };
static struct ev evs[MAXE]; static int nev; 
static int (*real_ioctl)(int, unsigned long, ...);
static void *(*real_mmap)(void*, size_t, int, int, int, off_t);
static int (*real_munmap)(void*, size_t);
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec*1e3+t.tv_nsec/1e6;}
static void dump(void){
  const char *p=getenv("IOALL_OUT"); FILE *f=p?fopen(p,"w"):stderr; if(!f) f=stderr;
  for(int i=0;i<nev;i++){struct ev*e=&evs[i];
    if(e->kind==3) fprintf(f,"MARK %.4f %s\n",e->t,e->mark);
    else fprintf(f,"%s %.4f %.4f req=%08lx a=%08x b=%08x st=%x fd=%d\n",e->kind==0?"IOC":e->kind==1?"MMAP":"MUNMAP",e->t,e->dt,e->req,e->a,e->b,e->st,e->fd);}
  if(f!=stderr) fclose(f);
}
__attribute__((constructor)) static void init(void){atexit(dump);}
void iot_mark(const char *s){ if(nev<MAXE){evs[nev].kind=3;evs[nev].t=now();evs[nev].mark=s;nev++;} }
int ioctl(int fd, unsigned long req, ...) {
  va_list ap; va_start(ap, req); void *arg = va_arg(ap, void*); va_end(ap);
  if (!real_ioctl) real_ioctl = dlsym(RTLD_NEXT, "ioctl");
  unsigned nr = req & 0xff, type = (req >> 8) & 0xff; uint32_t a=0,b=0;
  if (type == 0x46 && arg) {
    if (nr == 0x2a) { a = ((uint32_t*)arg)[2]; b = ((uint32_t*)arg)[1]; }
    else if (nr == 0x2b) { a = ((uint32_t*)arg)[3]; b = ((uint32_t*)arg)[2]; }
    else if (nr == 0x29) { a = ((uint32_t*)arg)[2]; }
    else if (nr == 0x4a) { a = ((uint32_t*)arg)[3]; }
  }
  double t0 = now(); int r = real_ioctl(fd, req, arg); double t1 = now(); uint32_t st=0; if(type==0x46&&arg){ if(nr==0x2a) st=((uint32_t*)arg)[7]; else if(nr==0x2b) st=((uint32_t*)arg)[((req>>16)&0x3fff)==0x30?10:7]; else if(nr==0x29) st=((uint32_t*)arg)[3]; } if(r) st=0xffff0000|(r&0xffff);
  if(nev<MAXE){evs[nev].kind=0;evs[nev].t=t0;evs[nev].dt=t1-t0;evs[nev].req=req;evs[nev].a=a;evs[nev].b=b;evs[nev].st=st;evs[nev].fd=fd;nev++;}
  return r;
}
void *mmap(void *addr, size_t len, int prot, int flags, int fd, off_t off){
  if(!real_mmap) real_mmap=dlsym(RTLD_NEXT,"mmap");
  double t0=now(); void *r=real_mmap(addr,len,prot,flags,fd,off); double t1=now();
  if(nev<MAXE){evs[nev].kind=1;evs[nev].t=t0;evs[nev].dt=t1-t0;evs[nev].req=len;evs[nev].a=fd;evs[nev].b=flags;nev++;}
  return r;}
int munmap(void *addr, size_t len){
  if(!real_munmap) real_munmap=dlsym(RTLD_NEXT,"munmap");
  double t0=now(); int r=real_munmap(addr,len); double t1=now();
  if(nev<MAXE){evs[nev].kind=2;evs[nev].t=t0;evs[nev].dt=t1-t0;evs[nev].req=len;nev++;}
  return r;}
