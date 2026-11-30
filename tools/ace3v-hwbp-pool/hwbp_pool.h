#ifndef ACE3V_HWBP_POOL_H
#define ACE3V_HWBP_POOL_H
#include <stdbool.h>
#include <stdint.h>
#include <signal.h>
#include <stdatomic.h>
#include <sys/types.h>

#define HWBP_MAX_BRP 6u
#define HWBP_MAX_WRP 4u
#define HWBP_MAX_SLOTS (HWBP_MAX_BRP + HWBP_MAX_WRP)
enum hwbp_kind { HWBP_EXEC, HWBP_WRITE, HWBP_READ_WRITE };
struct hwbp_handle { unsigned index, generation; };
struct hwbp_stats { unsigned brp_used, wrp_used, hits; int close_error; };
/* Private storage; initialize via hwbp_pool_init, never copy an active pool.
 * One pool, one owner thread per process; no fork or SIGTRAP/mask changes while
 * active. All targets are in the owner thread (pid=0,cpu=-1,inherit=0). */
struct hwbp_slot {
    atomic_int fd;
    atomic_uint generation, hits;
    atomic_bool one_shot;
};
struct hwbp_pool {
    struct hwbp_slot slots[HWBP_MAX_SLOTS];
    atomic_uint hits;
    atomic_int close_error;
    pid_t pid, tid;
    struct sigaction previous;
};
/* Returns 0 on success, otherwise -errno (including ENOSPC/EPERM/EINVAL/EBUSY).
 * Linux >=5.13 perf synchronous SIGTRAP required; unsupported is not emulated.
 * Init refuses a pre-existing SIGTRAP handler or a blocked SIGTRAP. */
int hwbp_pool_init(struct hwbp_pool *pool);
int hwbp_pool_add(struct hwbp_pool *pool, enum hwbp_kind kind, uintptr_t address,
                  unsigned length, bool one_shot, struct hwbp_handle *handle);
/* One-shot auto-closes the FD in the synchronous handler before returning to
 * user code. Slot hit history survives close until reuse; generation prevents
 * stale handles from closing replacement events. Stats saturate at UINT_MAX. */
int hwbp_pool_release(struct hwbp_pool *pool, struct hwbp_handle handle);
int hwbp_pool_hits(struct hwbp_pool *pool, struct hwbp_handle handle, unsigned *hits);
int hwbp_pool_stats(struct hwbp_pool *pool, struct hwbp_stats *stats);
int hwbp_pool_destroy(struct hwbp_pool *pool);
/* Reads only /proc/self/maps. Returns 0 absent, 1 present, or -errno. */
int hwbp_self_has_uprobes(void);
#endif
