#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <linux/hw_breakpoint.h>
#include <linux/memfd.h>
#include <linux/perf_event.h>
#include <sched.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/statfs.h>
#include <sys/syscall.h>
#include <sys/utsname.h>
#include <unistd.h>
#include <zlib.h>

#define TRIAL_LIMIT 64
static volatile unsigned long own_data __attribute__((aligned(8)));
static void __attribute__((noinline, aligned(8))) own_instruction(void) { own_data += 1; }
static void quoted(const char *s) {
    putchar('"'); for (const unsigned char *p = (const unsigned char *)s; *p; ++p) {
        if (*p == '"' || *p == '\\') printf("\\%c", *p);
        else if (*p < 32 || *p >= 127) printf("\\u%04x", *p); else putchar(*p);
    } putchar('"');
}
static void read_field(const char *key, const char *path) {
    char b[8192]; int fd = open(path, O_RDONLY | O_CLOEXEC); int error = fd < 0 ? errno : 0;
    ssize_t n = fd >= 0 ? read(fd, b, sizeof(b)-1) : -1; if (n < 0 && !error) error = errno;
    if (fd >= 0) close(fd);
    quoted(key); printf(":{\"errno\":%d,\"text\":", error);
    if (n >= 0) { b[n] = 0; quoted(b); printf(",\"truncated\":%s", (size_t)n == sizeof(b)-1 ? "true" : "false"); } else printf("null");
    printf("}");
}
static void config(void) {
    const char *names[] = {"PID_NS", "NET_NS", "IPC_NS", "UTS_NS", "CGROUPS", "CGROUP_PIDS", "CGROUP_FREEZER", "BPF", "USER_NS", "BPF_STREAM_PARSER"};
    int values[sizeof(names)/sizeof(*names)] = {0};
    gzFile f = gzopen("/proc/config.gz", "rb"); int error = f ? 0 : errno; char b[1024];
    if (f) {
        while (gzgets(f, b, sizeof(b))) {
            for (unsigned i = 0; i < sizeof(names)/sizeof(*names); ++i) {
                char y[128], n[128]; snprintf(y, sizeof(y), "CONFIG_%s=y\n", names[i]); snprintf(n, sizeof(n), "# CONFIG_%s is not set\n", names[i]);
                if (strcmp(y,b) == 0) values[i] = values[i] == 0 ? 1 : 3;
                if (strcmp(n,b) == 0) values[i] = values[i] == 0 ? 2 : 3;
            }
        }
        int zerror; (void)gzerror(f,&zerror); if (zerror != Z_OK && zerror != Z_STREAM_END) error = EIO;
        if (gzclose(f) != Z_OK) error = EIO;
    }
    printf("\"config\":{\"errno\":%d,\"flags\":{",error);
    for (unsigned i=0; i<sizeof(names)/sizeof(*names);++i) { if(i) putchar(','); quoted(names[i]); putchar(':'); quoted(error ? "UNKNOWN" : values[i]==1 ? "y" : values[i]==2 ? "n" : values[i]==3 ? "INVALID_DUPLICATE" : "ABSENT"); }
    printf("}}");
}
static void admission(const char *key, int execute) {
    int fds[TRIAL_LIMIT], count = 0, error = 0; const char *phase = "open";
    for (int i = 0; i < TRIAL_LIMIT; ++i) {
        struct perf_event_attr a = {0}; a.size = sizeof(a); a.type = PERF_TYPE_BREAKPOINT;
        a.bp_type = execute ? HW_BREAKPOINT_X : HW_BREAKPOINT_W;
        a.bp_addr = execute ? (uintptr_t)&own_instruction : (uintptr_t)&own_data;
#if defined(__aarch64__)
        a.bp_len = execute ? HW_BREAKPOINT_LEN_4 : HW_BREAKPOINT_LEN_8;
#else
        a.bp_len = execute ? HW_BREAKPOINT_LEN_1 : HW_BREAKPOINT_LEN_8;
#endif
        a.sample_period = 1; a.disabled = 1; a.pinned = 1; a.exclude_kernel = 1; a.exclude_hv = 1;
        /* Fixed self thread, any CPU. No PID or address is accepted from CLI. */
        int fd = (int)syscall(SYS_perf_event_open, &a, 0, -1, -1, PERF_FLAG_FD_CLOEXEC);
        if (fd < 0) { error = errno; break; }
        if (ioctl(fd, PERF_EVENT_IOC_ENABLE, 0) < 0) { error = errno; phase = "enable"; close(fd); break; }
        fds[count++] = fd;
    }
    own_instruction();
    int admitted = count;
    while (count > 0) { --count; (void)ioctl(fds[count], PERF_EVENT_IOC_DISABLE, 0); close(fds[count]); }
    quoted(key); printf(":{\"status\":");
    quoted(error == ENOSPC ? "ENOSPC" : error ? "DENIED_OR_ERROR" : "TRIAL_CAP_REACHED");
    printf(",\"admitted\":%d,\"errno\":%d,\"phase\":",admitted,error); quoted(phase);
    printf(",\"note\":\"admission reservations, not architectural slot count\"}");
}
static void memfd_test(void) {
    int fd = (int)syscall(SYS_memfd_create, "ace3v-self-probe", MFD_CLOEXEC | MFD_ALLOW_SEALING);
    int e = fd < 0 ? errno : 0, sealed = 0, denied = 0;
    if (fd >= 0) {
        if (write(fd,"S",1) != 1) e = errno;
        else if (fcntl(fd,F_ADD_SEALS,F_SEAL_WRITE|F_SEAL_GROW|F_SEAL_SHRINK|F_SEAL_SEAL) < 0) e = errno;
        else { sealed = 1; errno = 0; denied = pwrite(fd,"X",1,0) == -1 && errno == EPERM; }
        close(fd);
    }
    printf("\"memfd\":{\"errno\":%d,\"sealed\":%s,\"negative_write_denied\":%s}",e,sealed?"true":"false",denied?"true":"false");
}
int main(int argc, char **argv) {
    int cpu = -1;
    if (argc == 3 && strcmp(argv[1],"--cpu") == 0) {
        char *end; long value = strtol(argv[2],&end,10); if (!*argv[2] || *end || value<0 || value>=CPU_SETSIZE) return 2; cpu=(int)value;
    } else if (argc != 1) { fputs("usage: ace3v-env-probe [--cpu OWN_THREAD_CPU]\n",stderr); return 2; }
    cpu_set_t saved, active; int have_affinity = sched_getaffinity(0,sizeof(saved),&saved) == 0;
    int affinity_error = have_affinity ? 0 : errno;
    if (cpu >= 0) { CPU_ZERO(&active); CPU_SET(cpu,&active); if(!have_affinity || sched_setaffinity(0,sizeof(active),&active)<0) { perror("own-thread affinity"); return 1; } }
    struct utsname u; if (uname(&u)<0) { if (cpu >= 0) (void)sched_setaffinity(0,sizeof(saved),&saved); return 1; }
    printf("{\"schema\":1,\"scope\":\"self-thread-only\",\"release\":"); quoted(u.release);
    printf(",\"uid\":%u,\"pid\":%d,\"cpu_before\":%d,\"affinity_errno\":%d,\"affinity\":[",getuid(),getpid(),sched_getcpu(),affinity_error);
    int comma = 0; if(sched_getaffinity(0,sizeof(active),&active)==0) for (int i=0;i<CPU_SETSIZE;++i) if(CPU_ISSET(i,&active)) { printf("%s%d",comma?",":"",i);comma=1; }
    printf("],\"trial_limit\":%d,",TRIAL_LIMIT); admission("brp",1); putchar(','); admission("wrp",0); putchar(',');
    config(); putchar(','); memfd_test(); putchar(',');
    read_field("selinux_current","/proc/self/attr/current"); putchar(',');
    read_field("selinux_enforce","/sys/fs/selinux/enforce"); putchar(',');
    read_field("identity_caps_nnp","/proc/self/status"); putchar(',');
    read_field("honest_self_smaps_rollup","/proc/self/smaps_rollup"); putchar(',');
    read_field("perf_event_paranoid","/proc/sys/kernel/perf_event_paranoid"); putchar(',');
    read_field("proc_mounts_hidepid","/proc/mounts"); putchar(',');
    read_field("cgroup_membership","/proc/self/cgroup"); putchar(',');
    read_field("cgroup_controllers","/sys/fs/cgroup/cgroup.controllers"); putchar(',');
    read_field("cgroup_freeze_mount_root_not_necessarily_own","/sys/fs/cgroup/cgroup.freeze");
    struct statfs st; int v2 = statfs("/sys/fs/cgroup",&st)==0 && (unsigned long)st.f_type == 0x63677270UL;
    int restore = cpu >= 0 ? sched_setaffinity(0,sizeof(saved),&saved) : 0;
    int restore_error = restore < 0 ? errno : 0;
    printf(",\"cgroup2_mount\":%s,\"cpu_after\":%d,\"affinity_restore_errno\":%d,\"audit_delivery\":\"UNVERIFIED\",\"hardware_scope\":\"CURRENT_EXECUTION_ONLY\"}\n",v2?"true":"false",sched_getcpu(),restore_error);
    return restore < 0 ? 1 : 0;
}
