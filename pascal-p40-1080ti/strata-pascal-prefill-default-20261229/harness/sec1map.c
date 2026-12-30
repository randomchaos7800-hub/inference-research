// LD_PRELOAD helper: when ncx asks for an anonymous buffer of exactly Section 1's size, give it a private,
// read-through mapping of that section of the model file (clean pages, reclaimable) and make the preads into it no-ops.
// Same bytes, about 4.8 GiB less RAM at load. Env: S1_FILE, S1_OFF (page aligned), S1_LEN.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <unistd.h>
static char *base; static size_t blen; static off_t boff;
typedef void *(*mm_t)(void *, size_t, int, int, int, off_t); typedef ssize_t (*pr_t)(int, void *, size_t, off_t);
static void *mm(void *a, size_t n, int p, int f, int fd, off_t o) {
    static mm_t r; if (!r) r = (mm_t)dlsym(RTLD_NEXT, "mmap");
    const char *l = n > (1ul << 30) ? getenv("S1_LEN") : 0;
    if (l && !base && (f & MAP_ANONYMOUS) && (p & PROT_WRITE) && n == strtoull(l, 0, 10)) {
        int d = open(getenv("S1_FILE"), O_RDONLY); boff = strtoll(getenv("S1_OFF"), 0, 10);
        void *m = d < 0 ? MAP_FAILED : r(0, n, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_NORESERVE, d, boff);
        if (d >= 0) close(d);
        if (m != MAP_FAILED) { base = m; blen = n; fprintf(stderr, "[sec1map] Section 1 mapped from file (%zu bytes at %lld)\n", n, (long long)boff); return m; }
    }
    return r(a, n, p, f, fd, o);
}
void *mmap(void *a, size_t n, int p, int f, int fd, off_t o) { return mm(a, n, p, f, fd, o); }
void *mmap64(void *a, size_t n, int p, int f, int fd, off_t o) { return mm(a, n, p, f, fd, o); }
static ssize_t pr(int fd, void *b, size_t n, off_t o) {
    static pr_t r; if (!r) r = (pr_t)dlsym(RTLD_NEXT, "pread");
    char *c = b; if (base && c >= base && c + n <= base + blen && o == boff + (c - base)) return n;
    return r(fd, b, n, o);
}
ssize_t pread(int fd, void *b, size_t n, off_t o) { return pr(fd, b, n, o); }
ssize_t pread64(int fd, void *b, size_t n, off_t o) { return pr(fd, b, n, o); }
