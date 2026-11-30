#define _GNU_SOURCE
#include "hwbp_pool.h"
#include <assert.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <linux/hw_breakpoint.h>
#include <linux/perf_event.h>
#include <stddef.h>
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#include <sys/eventfd.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>

static int open_error,enable_error,open_calls,last_fd;
static struct perf_event_attr last_attr;
static volatile uint64_t own_word __attribute__((aligned(8)));
static void __attribute__((noinline,aligned(8))) own_code(void) { ++own_word; }
int hwbp_test_open(const struct perf_event_attr *a) {
    ++open_calls; last_attr=*a;
    assert(a->type==PERF_TYPE_BREAKPOINT && a->size==sizeof(*a));
    assert(a->disabled && a->pinned && a->exclude_kernel && a->exclude_hv);
    assert(a->sigtrap && a->remove_on_exec && !a->inherit && a->sample_period==1);
    assert(a->bp_addr==(uintptr_t)&own_word || a->bp_addr==(uintptr_t)&own_code);
    if (open_error) { errno=open_error;return -1; }
    last_fd=eventfd(0,EFD_CLOEXEC);return last_fd;
}
int hwbp_test_enable(int fd) {
    assert(fcntl(fd,F_GETFD)>=0);
    if (enable_error) { errno=enable_error; return -1; } return 0;
}
/* Synthetic Linux UAPI SIGTRAP payload. This is a deterministic backend test,
 * NOT hardware event delivery. Production never exposes this injection seam. */
static void hit(struct hwbp_handle h) {
    siginfo_t info={0};info.si_code=6;info.si_signo=SIGTRAP;
    struct { void *address; unsigned long data; unsigned type,flags; } f={0};
    f.address=(void *)&own_word;f.data=((unsigned long)h.generation<<4)|h.index;f.type=PERF_TYPE_BREAKPOINT;
    memcpy((char *)&info+offsetof(siginfo_t,si_addr),&f,sizeof(f));
    struct sigaction a;assert(sigaction(SIGTRAP,NULL,&a)==0);a.sa_sigaction(SIGTRAP,&info,NULL);
}
static int fd_count(void) {
    DIR *d=opendir("/proc/self/fd");assert(d);int n=0;struct dirent *e;
    while((e=readdir(d))) if(e->d_name[0]!='.') ++n;
    closedir(d);return n;
}
static void custom_handler(int s) { (void)s; }
static void *wrong_thread(void *arg) {
    struct hwbp_stats s;assert(hwbp_pool_stats(arg,&s)==-EPERM);return NULL;
}
int main(void) {
    struct rlimit core={0,0};assert(setrlimit(RLIMIT_CORE,&core)==0);
    assert(hwbp_self_has_uprobes()==0);int baseline_fds=fd_count();
    struct hwbp_pool p,other; struct hwbp_handle b[HWBP_MAX_BRP],w[HWBP_MAX_WRP],h;
    assert(hwbp_pool_init(NULL)==-EINVAL);
    struct sigaction action={0},previous;action.sa_handler=custom_handler;sigemptyset(&action.sa_mask);
    assert(sigaction(SIGTRAP,&action,&previous)==0);assert(hwbp_pool_init(&p)==-EBUSY);
    assert(sigaction(SIGTRAP,NULL,&action)==0 && action.sa_handler==custom_handler);
    assert(sigaction(SIGTRAP,&previous,NULL)==0);
    sigset_t set,old;sigemptyset(&set);sigaddset(&set,SIGTRAP);assert(sigprocmask(SIG_BLOCK,&set,&old)==0);
    assert(hwbp_pool_init(&p)==-EBUSY);assert(sigprocmask(SIG_SETMASK,&old,NULL)==0);
    assert(hwbp_pool_init(&p)==0);assert(hwbp_pool_init(&other)==-EBUSY);
    assert(hwbp_pool_stats(&p,NULL)==-EINVAL);
    assert(hwbp_pool_add(&p,HWBP_WRITE,(uintptr_t)&own_word,8,true,NULL)==-EINVAL);
    assert(hwbp_pool_hits(&p,(struct hwbp_handle){0,1},NULL)==-EINVAL);
    pthread_t thread;assert(pthread_create(&thread,NULL,wrong_thread,&p)==0);assert(pthread_join(thread,NULL)==0);
    assert(hwbp_pool_add(&p,HWBP_WRITE,0,8,true,&h)==-EINVAL);
    assert(hwbp_pool_add(&p,HWBP_WRITE,(uintptr_t)&own_word+1,8,true,&h)==-EINVAL);
    assert(hwbp_pool_add(&p,HWBP_WRITE,(uintptr_t)&own_word,3,true,&h)==-EINVAL);
    assert(hwbp_pool_add(&p,(enum hwbp_kind)99,(uintptr_t)&own_word,8,true,&h)==-EINVAL);
#if defined(__aarch64__)
    const unsigned len=4;
#else
    const unsigned len=sizeof(long);
#endif
    for(unsigned i=0;i<HWBP_MAX_BRP;++i) assert(hwbp_pool_add(&p,HWBP_EXEC,(uintptr_t)&own_code,len,false,&b[i])==0);
    int calls=open_calls;
    assert(hwbp_pool_add(&p,HWBP_EXEC,(uintptr_t)&own_code,len,false,&h)==-ENOSPC);assert(open_calls==calls);
    for(unsigned i=0;i<HWBP_MAX_WRP;++i) assert(hwbp_pool_add(&p,HWBP_WRITE,(uintptr_t)&own_word,8,true,&w[i])==0);
    calls=open_calls;
    assert(hwbp_pool_add(&p,HWBP_READ_WRITE,(uintptr_t)&own_word,8,true,&h)==-ENOSPC);assert(open_calls==calls);
    struct hwbp_stats stats;assert(hwbp_pool_stats(&p,&stats)==0 && stats.brp_used==6 && stats.wrp_used==4);
    int one_fd=last_fd;errno=E2BIG;hit(w[3]);assert(errno==E2BIG);
    assert(fcntl(one_fd,F_GETFD)==-1 && errno==EBADF);
    unsigned hits;assert(hwbp_pool_hits(&p,w[3],&hits)==0 && hits==1);
    assert(hwbp_pool_stats(&p,&stats)==0 && stats.wrp_used==3 && stats.hits==1);
    assert(hwbp_pool_release(&p,w[3])==0); /* idempotent automatic/manual release */
    assert(hwbp_pool_add(&p,HWBP_READ_WRITE,(uintptr_t)&own_word,8,false,&h)==0);
    assert(last_attr.bp_type==HW_BREAKPOINT_RW);
    assert(hwbp_pool_release(&p,w[3])==-ESTALE);
    hit(h);hit(h);assert(hwbp_pool_hits(&p,h,&hits)==0 && hits==2);
    assert(hwbp_pool_release(&p,h)==0);assert(hwbp_pool_release(&p,h)==0);
    for(unsigned i=0;i<HWBP_MAX_BRP;++i) assert(hwbp_pool_release(&p,b[i])==0);
    for(unsigned i=0;i<3;++i) assert(hwbp_pool_release(&p,w[i])==0);
    for(unsigned i=0;i<100;++i) {
        assert(hwbp_pool_add(&p,HWBP_WRITE,(uintptr_t)&own_word,8,true,&h)==0);
        hit(h);assert(hwbp_pool_hits(&p,h,&hits)==0 && hits==1);
    }
    assert(hwbp_pool_release(&p,(struct hwbp_handle){HWBP_MAX_SLOTS,1})==-ESTALE);
    for(unsigned i=0;i<4;++i) {
        const int errors[]={ENOSPC,EPERM,EACCES,EINVAL};open_error=errors[i];
        assert(hwbp_pool_add(&p,HWBP_WRITE,(uintptr_t)&own_word,8,true,&h)==-errors[i]);
        assert(hwbp_pool_stats(&p,&stats)==0 && !stats.wrp_used && !stats.brp_used);
    }
    open_error=0;enable_error=EIO;
    assert(hwbp_pool_add(&p,HWBP_WRITE,(uintptr_t)&own_word,8,true,&h)==-EIO);
    assert(fcntl(last_fd,F_GETFD)==-1 && errno==EBADF);enable_error=0;
    assert(hwbp_pool_add(&p,HWBP_EXEC,(uintptr_t)&own_code,len,true,&h)==0);
    hit(h);assert(hwbp_pool_hits(&p,h,&hits)==0 && hits==1);
    /* Saturating counters, not wraparound. */
    assert(hwbp_pool_add(&p,HWBP_WRITE,(uintptr_t)&own_word,8,false,&h)==0);
    atomic_store(&p.slots[h.index].hits,UINT_MAX);atomic_store(&p.hits,UINT_MAX);hit(h);
    assert(hwbp_pool_hits(&p,h,&hits)==0 && hits==UINT_MAX);
    assert(hwbp_pool_stats(&p,&stats)==0 && stats.hits==UINT_MAX);
    assert(hwbp_pool_destroy(&p)==0);assert(hwbp_pool_destroy(&p)==-EINVAL);
    assert(hwbp_pool_init(&p)==0);
    assert(hwbp_pool_add(&p,HWBP_WRITE,(uintptr_t)&own_word,8,true,&h)==0);
    /* Simulate a caller violating FD ownership: report EBADF, never retry. */
    assert(close(last_fd)==0);assert(hwbp_pool_release(&p,h)==-EBADF);
    assert(hwbp_pool_stats(&p,&stats)==0 && stats.close_error==EBADF && !stats.wrp_used);
    assert(hwbp_pool_destroy(&p)==-EBADF);
    assert(fd_count()==baseline_fds);assert(hwbp_self_has_uprobes()==0);
    assert(sigaction(SIGTRAP,NULL,&action)==0 && action.sa_handler==previous.sa_handler);
    /* A foreign/unowned trap retains default termination, never gets hidden. */
    for(int stale=0;stale<2;++stale) {
        pid_t child=fork();assert(child>=0);
        if(!child) { assert(hwbp_pool_init(&p)==0);if(stale) hit((struct hwbp_handle){0,99});else raise(SIGTRAP);_exit(99); }
        int status;assert(waitpid(child,&status,0)==child);assert(WIFSIGNALED(status) && WTERMSIG(status)==SIGTRAP);
    }
    puts("HWBP_UNIT_PASS backend=deterministic-not-hardware; limits6/4; ENOSPC; one-shot FD close/hits/reuse; stale handles; open/enable failures; ownership; SIGTRAP preservation; no fd leak; self [uprobes]=absent");
    return 0;
}
