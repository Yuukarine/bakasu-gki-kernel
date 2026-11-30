#define _GNU_SOURCE
#include "hwbp_pool.h"
#include <errno.h>
#include <limits.h>
#include <linux/hw_breakpoint.h>
#include <linux/perf_event.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/syscall.h>
#include <unistd.h>

#ifndef TRAP_PERF
#define TRAP_PERF 6 /* Linux UAPI asm-generic/siginfo.h */
#endif
_Static_assert(ATOMIC_INT_LOCK_FREE == 2 && ATOMIC_BOOL_LOCK_FREE == 2 &&
               ATOMIC_POINTER_LOCK_FREE == 2, "signal handler needs lock-free atomics");
_Static_assert(sizeof(uintptr_t) == 8, "supported targets: AArch64/x86_64 LP64");
static _Atomic(struct hwbp_pool *) active;

/* Older glibc headers omit si_perf_data. This is the documented LP64 Linux
 * asm-generic/siginfo.h _sigfault union layout, beginning at public si_addr.
 * Bionic uses its native UAPI accessors; no private kernel offsets are used. */
struct perf_fault { void *address; unsigned long data; unsigned type, flags; };
_Static_assert(offsetof(siginfo_t, si_addr) + sizeof(struct perf_fault) <= sizeof(siginfo_t),
               "siginfo cannot contain Linux perf payload");
static unsigned long perf_token(const siginfo_t *info, unsigned *type) {
#ifdef si_perf_data
    *type = info->si_perf_type;
    return info->si_perf_data;
#else
    struct perf_fault f;
    memcpy(&f, (const char *)info + offsetof(siginfo_t, si_addr), sizeof(f));
    *type = f.type;
    return f.data;
#endif
}
#ifdef HWBP_POOL_TESTING
int hwbp_test_open(const struct perf_event_attr *attr);
int hwbp_test_enable(int fd);
static int event_open(const struct perf_event_attr *a) { return hwbp_test_open(a); }
static int event_enable(int fd) { return hwbp_test_enable(fd); }
#else
static int event_open(const struct perf_event_attr *a) {
    return (int)syscall(SYS_perf_event_open, a, 0, -1, -1, PERF_FLAG_FD_CLOEXEC);
}
static int event_enable(int fd) { return ioctl(fd, PERF_EVENT_IOC_ENABLE, 0); }
#endif
static void increment(atomic_uint *value) {
    unsigned v = atomic_load(value);
    if (v != UINT_MAX) atomic_store(value, v + 1);
}
static int close_slot(struct hwbp_pool *p, unsigned i) {
    int fd = atomic_exchange(&p->slots[i].fd, -1);
    /* close is async-signal-safe. Never retry EINTR: on Linux fd is already
     * released, and retrying could close an unrelated recycled descriptor. */
    if (fd >= 0 && close(fd) < 0) {
        int e=errno; atomic_store(&p->close_error, e); return -e;
    }
    return 0;
}
static void trap(int sig, siginfo_t *info, void *context) {
    (void)context;
    int saved = errno;
    struct hwbp_pool *p = atomic_load(&active);
    unsigned type = 0;
    unsigned long token = info && info->si_code == TRAP_PERF ? perf_token(info, &type) : 0;
    unsigned index = (unsigned)(token & 15u);
    unsigned generation = (unsigned)(token >> 4);
    if (p && info && info->si_code == TRAP_PERF && type == PERF_TYPE_BREAKPOINT &&
        p->pid == getpid() && p->tid == (pid_t)syscall(SYS_gettid) &&
        index < HWBP_MAX_SLOTS && generation != 0 &&
        atomic_load(&p->slots[index].generation) == generation &&
        atomic_load(&p->slots[index].fd) >= 0) {
        increment(&p->slots[index].hits); increment(&p->hits);
        if (atomic_load(&p->slots[index].one_shot)) (void)close_slot(p, index);
        errno = saved;
        return;
    }
    /* Never swallow debugger/user/unowned traps. Init accepts only SIG_DFL. */
    struct sigaction dfl = {0}; dfl.sa_handler = SIG_DFL; sigemptyset(&dfl.sa_mask);
    (void)sigaction(SIGTRAP, &dfl, NULL);
    (void)raise(sig);
    errno = saved;
}
static int owner(struct hwbp_pool *p) {
    if (!p || atomic_load(&active) != p) return -EINVAL;
    if (p->pid != getpid() || p->tid != (pid_t)syscall(SYS_gettid)) return -EPERM;
    return 0;
}
static int block(sigset_t *old) {
    sigset_t set; sigemptyset(&set); sigaddset(&set, SIGTRAP);
    return sigprocmask(SIG_BLOCK, &set, old) == 0 ? 0 : -errno;
}
static int unblock(const sigset_t *old, int result) {
    if (sigprocmask(SIG_SETMASK, old, NULL) < 0 && result == 0) return -errno;
    return result;
}
int hwbp_pool_init(struct hwbp_pool *p) {
    if (!p) return -EINVAL;
    if (atomic_load(&active)) return -EBUSY;
    sigset_t old;
    int e = block(&old); if (e) return e;
    if (sigismember(&old, SIGTRAP)) return unblock(&old, -EBUSY);
    struct sigaction previous;
    if (sigaction(SIGTRAP, NULL, &previous) < 0) return unblock(&old, -errno);
    if (previous.sa_handler != SIG_DFL) return unblock(&old, -EBUSY);
    memset(p, 0, sizeof(*p));
    for (unsigned i=0; i<HWBP_MAX_SLOTS; ++i) {
        atomic_init(&p->slots[i].fd, -1); atomic_init(&p->slots[i].generation, 0);
        atomic_init(&p->slots[i].hits, 0); atomic_init(&p->slots[i].one_shot, false);
    }
    atomic_init(&p->hits, 0); atomic_init(&p->close_error, 0);
    p->pid = getpid(); p->tid = (pid_t)syscall(SYS_gettid); p->previous = previous;
    struct sigaction action = {0}; action.sa_sigaction = trap;
    sigemptyset(&action.sa_mask); action.sa_flags = SA_SIGINFO;
    atomic_store(&active, p);
    if (sigaction(SIGTRAP, &action, NULL) < 0) {
        e = -errno; atomic_store(&active, NULL); return unblock(&old, e);
    }
    return unblock(&old, 0);
}
int hwbp_pool_add(struct hwbp_pool *p, enum hwbp_kind kind, uintptr_t addr,
                  unsigned len, bool once, struct hwbp_handle *handle) {
    int e = owner(p); if (e) return e;
    if (!handle || !addr || (kind != HWBP_EXEC && kind != HWBP_WRITE && kind != HWBP_READ_WRITE)) return -EINVAL;
    if (kind == HWBP_EXEC) {
#if defined(__aarch64__)
        if (len != 4 || addr % 4) return -EINVAL;
#else
        /* x86 perf UAPI encodes instruction length as sizeof(long). */
        if (len != sizeof(long)) return -EINVAL;
#endif
    } else if ((len != 1 && len != 2 && len != 4 && len != 8) || addr % len) return -EINVAL;
    sigset_t old; e = block(&old); if (e) return e;
    unsigned start = kind == HWBP_EXEC ? 0 : HWBP_MAX_BRP;
    unsigned end = kind == HWBP_EXEC ? HWBP_MAX_BRP : HWBP_MAX_SLOTS;
    unsigned i;
    for (i=start; i<end; ++i) if (atomic_load(&p->slots[i].fd) < 0) break;
    if (i == end) return unblock(&old, -ENOSPC);
    unsigned gen = atomic_load(&p->slots[i].generation);
    if (gen == UINT_MAX) return unblock(&old, -EOVERFLOW);
    ++gen;
    struct perf_event_attr a = {0}; a.size = sizeof(a); a.type = PERF_TYPE_BREAKPOINT;
    a.bp_type = kind == HWBP_EXEC ? HW_BREAKPOINT_X : kind == HWBP_WRITE ? HW_BREAKPOINT_W : HW_BREAKPOINT_RW;
    a.bp_addr = addr; a.bp_len = len; a.sample_period = 1;
    a.disabled = 1; a.pinned = 1; a.exclude_kernel = 1; a.exclude_hv = 1;
    a.sigtrap = 1; a.remove_on_exec = 1; a.sig_data = ((uint64_t)gen << 4) | i;
    int fd = event_open(&a);
    if (fd < 0) return unblock(&old, -errno);
    atomic_store(&p->slots[i].generation, gen); atomic_store(&p->slots[i].hits, 0);
    atomic_store(&p->slots[i].one_shot, once); atomic_store(&p->slots[i].fd, fd);
    if (event_enable(fd) < 0) { e = -errno; (void)close_slot(p, i); return unblock(&old, e); }
    handle->index = i; handle->generation = gen;
    return unblock(&old, 0);
}
static int valid(struct hwbp_pool *p, struct hwbp_handle h) {
    if (h.index >= HWBP_MAX_SLOTS || !h.generation || atomic_load(&p->slots[h.index].generation) != h.generation) return -ESTALE;
    return 0;
}
int hwbp_pool_release(struct hwbp_pool *p, struct hwbp_handle h) {
    int e = owner(p); if (e) return e;
    sigset_t old; e=block(&old); if (e) return e;
    e=valid(p,h); if (!e) e=close_slot(p,h.index);
    return unblock(&old,e);
}
int hwbp_pool_hits(struct hwbp_pool *p, struct hwbp_handle h, unsigned *hits) {
    int e=owner(p); if (e) return e;
    if (!hits) return -EINVAL;
    sigset_t old; e=block(&old); if (e) return e;
    e=valid(p,h); if (!e) *hits=atomic_load(&p->slots[h.index].hits);
    return unblock(&old,e);
}
int hwbp_pool_stats(struct hwbp_pool *p, struct hwbp_stats *s) {
    int e=owner(p); if (e) return e;
    if (!s) return -EINVAL;
    sigset_t old; e=block(&old); if (e) return e;
    *s=(struct hwbp_stats){0};
    for (unsigned i=0; i<HWBP_MAX_SLOTS; ++i) if (atomic_load(&p->slots[i].fd)>=0) {
        if (i<HWBP_MAX_BRP) ++s->brp_used; else ++s->wrp_used;
    }
    s->hits=atomic_load(&p->hits); s->close_error=atomic_load(&p->close_error);
    return unblock(&old,0);
}
int hwbp_pool_destroy(struct hwbp_pool *p) {
    int e=owner(p); if (e) return e;
    sigset_t old; e=block(&old); if (e) return e;
    for (unsigned i=0; i<HWBP_MAX_SLOTS; ++i) (void)close_slot(p,i);
    if (sigaction(SIGTRAP,&p->previous,NULL)<0) return unblock(&old,-errno);
    atomic_store(&active,NULL);
    e=atomic_load(&p->close_error); return unblock(&old,e ? -e : 0);
}
int hwbp_self_has_uprobes(void) {
    FILE *f=fopen("/proc/self/maps","r"); if (!f) return -errno;
    char *line=NULL; size_t n=0; int found=0;
    while (getline(&line,&n,f)>=0) if (strstr(line,"[uprobes]")) found=1;
    int e=ferror(f) ? (errno ? errno : EIO) : 0;
    free(line); if (fclose(f)<0 && !e) e=errno;
    return e ? -e : found;
}
