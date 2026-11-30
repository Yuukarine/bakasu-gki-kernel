#define _GNU_SOURCE
#include "hwbp_pool.h"
#include <dirent.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>

static volatile uint64_t own_word __attribute__((aligned(8)));
static void __attribute__((noinline, aligned(8))) own_code(void) { ++own_word; }
static int fd_count(void) {
    DIR *d=opendir("/proc/self/fd"); if (!d) return -errno;
    int n=0; struct dirent *e;
    while ((e=readdir(d))) if (e->d_name[0]!='.') ++n;
    closedir(d); return n;
}
static int failure(const char *what, int e) {
    fprintf(stderr,"HWBP_FAIL %s: errno=%d (%s)\n",what,-e,strerror(-e)); return 1;
}
static int denied(int e) {
    return e==-EPERM || e==-EACCES || e==-ENODEV || e==-ENOSYS || e==-EOPNOTSUPP;
}
static int self_test(void) {
    int before_maps=hwbp_self_has_uprobes(), before_fds=fd_count();
    if (before_maps!=0) return failure("self maps unavailable or already has [uprobes]",before_maps<0?before_maps:-EEXIST);
    if (before_fds<0) return failure("self fd count",before_fds);
    struct hwbp_pool p; struct hwbp_handle h; unsigned hits=0; struct hwbp_stats s;
    const char *stage="WRP one-shot hits";
    int e=hwbp_pool_init(&p); if (e) return failure("init",e);
    e=hwbp_pool_add(&p,HWBP_WRITE,(uintptr_t)&own_word,8,true,&h);
    if (e) {
        int clean=hwbp_pool_destroy(&p);
        if (clean || fd_count()!=before_fds || hwbp_self_has_uprobes()!=0) return failure("failed-open cleanup",-EIO);
        if (denied(e)) { printf("HWBP_REAL_SKIP errno=%d (%s); self maps no [uprobes]; no fd leak; no hardware PASS claim\n",-e,strerror(-e)); return 77; }
        return failure("WRP open",e);
    }
    ++own_word; /* first hit must close the event synchronously */
    e=hwbp_pool_hits(&p,h,&hits);
    if (e || hits!=1) goto bad;
    e=hwbp_pool_stats(&p,&s);
    if (e || s.wrp_used || s.brp_used || s.hits!=1 || s.close_error) goto bad;
    ++own_word;
    e=hwbp_pool_hits(&p,h,&hits); if (e || hits!=1) goto bad;
    /* Reuse the freed slot for a continuous event, then explicitly release. */
    stage="WRP continuous allocation/delivery";
    e=hwbp_pool_add(&p,HWBP_WRITE,(uintptr_t)&own_word,8,false,&h); if (e) goto bad;
    ++own_word; ++own_word;
    e=hwbp_pool_hits(&p,h,&hits); if (e || hits!=2) goto bad;
    e=hwbp_pool_release(&p,h); if (e) goto bad;
#if defined(__aarch64__)
    const unsigned code_len=4;
#else
    const unsigned code_len=sizeof(long);
#endif
    stage="BRP one-shot allocation/delivery";
    e=hwbp_pool_add(&p,HWBP_EXEC,(uintptr_t)&own_code,code_len,true,&h); if (e) goto bad;
    own_code(); own_code();
    e=hwbp_pool_hits(&p,h,&hits); if (e || hits!=1) goto bad;
    e=hwbp_pool_stats(&p,&s);
    if (e || s.brp_used || s.wrp_used || s.hits!=4 || s.close_error) goto bad;
    e=hwbp_pool_destroy(&p); if (e) return failure("destroy",e);
    if (fd_count()!=before_fds || hwbp_self_has_uprobes()!=0) return failure("self maps/fd cleanup",-EIO);
    puts("HWBP_REAL_PASS self-thread-only; WRP one-shot=1 continuous=2 BRP one-shot=1; used=0/0; fd leak=0; [uprobes]=absent");
    return 0;
bad:
    (void)hwbp_pool_destroy(&p); return failure(stage,e?e:-EIO);
}
int main(int argc,char **argv) {
    if (argc==2 && strcmp(argv[1],"--self-test")==0) return self_test();
    fprintf(argc==2 && strcmp(argv[1],"--help")==0?stdout:stderr,
            "usage: ace3v-hwbp-pool --self-test\nSelf-thread only; limits BRP=6 WRP=4; no external PID/address CLI.\nExit77 means actual perf permission/support unavailable, NOT PASS.\n");
    return argc==2 && strcmp(argv[1],"--help")==0?0:2;
}
