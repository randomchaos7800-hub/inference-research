#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <stdarg.h>
#include <stdint.h>
#include <time.h>
#include <sys/ioctl.h>
static int (*real_ioctl)(int, unsigned long, ...);
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec*1e3+t.tv_nsec/1e6;}
int ioctl(int fd, unsigned long req, ...) {
  va_list ap; va_start(ap, req); void *arg = va_arg(ap, void*); va_end(ap);
  if (!real_ioctl) real_ioctl = dlsym(RTLD_NEXT, "ioctl");
  unsigned nr = req & 0xff, type = (req >> 8) & 0xff;
  uint32_t cmd = 0;
  if (type == 0x46 && nr == 0x2a && arg) cmd = ((uint32_t*)arg)[2];
  double t0 = now(); int r = real_ioctl(fd, req, arg); double dt = now() - t0;
  if (dt > 1.0) fprintf(stderr, "IOT type=%02x nr=%02x cmd=%08x %.2f ms\n", type, nr, cmd, dt);
  return r;
}
