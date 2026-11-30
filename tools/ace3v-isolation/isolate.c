#define _GNU_SOURCE
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <limits.h>
#include <linux/capability.h>
#include <linux/memfd.h>
#include <sched.h>
#include <poll.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/mount.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/types.h>
#include <sys/sysmacros.h>
#include <sys/utsname.h>
#include <sys/wait.h>
#include <unistd.h>
#include <zlib.h>
#ifdef __ANDROID__
#include <sys/system_properties.h>
#endif

#define PREFIX "6.1.118-android14-11-o-"
#define UID_DIAG 59999
#define MAX_SNAPSHOT (8U * 1024U * 1024U)
#ifndef ACE3V_TEST_UID
#define ACE3V_TEST_UID 0
#endif
#define WORKSPACE "/mnt/ace3v-diag"
static volatile sig_atomic_t supervised;
static void die(const char *msg) { fprintf(stderr, "ISOLATION_FAIL: %s: %s\n", msg, strerror(errno)); exit(1); }
static void require(int ok, const char *msg) { if (!ok) { errno = EINVAL; die(msg); } }
static int release_ok(const char *s) { return strncmp(s, PREFIX, strlen(PREFIX)) == 0 && s[strlen(PREFIX)] != '\0'; }
static void forward(int sig) {
    if (supervised > 0) (void)kill((pid_t)supervised, sig == SIGALRM ? SIGKILL : sig);
    if (sig != SIGALRM) alarm(5); /* bounded shutdown even for an ignoring payload */
}
static void signals(void) {
    struct sigaction a = {0}; a.sa_handler = forward; sigemptyset(&a.sa_mask);
    for (int i = 1; i < NSIG; ++i)
        if (i == SIGTERM || i == SIGINT || i == SIGHUP || i == SIGQUIT || i == SIGALRM) require(sigaction(i, &a, NULL) == 0, "sigaction");
}
static void write_all(int fd, const void *buf, size_t n) {
    const char *s = buf;
    while (n) { ssize_t w = write(fd, s, n); if (w < 0 && errno == EINTR) continue; if (w <= 0) die("write"); s += w; n -= (size_t)w; }
}
static int equals_file(const char *path, const char *value) {
    char b[128]; int f = open(path, O_RDONLY | O_CLOEXEC); if (f < 0) return 0;
    ssize_t n = read(f, b, sizeof(b) - 1); close(f); if (n <= 0) return 0;
    b[n] = 0; b[strcspn(b, "\n")] = 0; return strcmp(b, value) == 0;
}
static int cfg_enabled(const char *name) {
    gzFile f = gzopen("/proc/config.gz", "rb"); if (!f) die("IKCONFIG unavailable");
    char b[512], want[128], off[128]; int count = 0, yes = 0;
    require(snprintf(want, sizeof(want), "CONFIG_%s=", name) > 0, "config key");
    require(snprintf(off, sizeof(off), "# CONFIG_%s is not set\n", name) > 0, "disabled config key");
    while (gzgets(f, b, sizeof(b))) {
        if (strncmp(b, want, strlen(want)) == 0) { ++count; yes = strcmp(b + strlen(want), "y\n") == 0; }
        else if (strcmp(b, off) == 0) { ++count; yes = 0; }
    }
    int e = Z_OK; (void)gzerror(f, &e); require(e == Z_OK || e == Z_STREAM_END, "config gzip read");
    require(gzclose(f) == Z_OK, "config gzip close"); require(count <= 1, "duplicate config"); return count == 1 && yes;
}
static void no_active_uid(void) {
    DIR *d = opendir("/proc"); if (!d) die("proc UID reservation");
    struct dirent *e;
    while ((e = readdir(d))) {
        if (strspn(e->d_name, "0123456789") != strlen(e->d_name) || !*e->d_name) continue;
        char p[512], line[256]; snprintf(p, sizeof(p), "/proc/%s/status", e->d_name);
        FILE *f = fopen(p, "r"); if (!f) { if (errno == ENOENT || errno == ESRCH) continue; die("UID reservation visibility"); }
        unsigned uid; while (fgets(line, sizeof(line), f)) if (sscanf(line, "Uid:\t%u", &uid) == 1) require(uid != UID_DIAG, "reserved UID in use");
        fclose(f);
    }
    closedir(d);
}
static int snapshot(const char *path) {
    int in = open(path, O_RDONLY | O_NOFOLLOW | O_CLOEXEC); if (in < 0) die("snapshot open");
    struct stat st; require(fstat(in, &st) == 0 && S_ISREG(st.st_mode) && st.st_uid == getuid() && !(st.st_mode & 022), "snapshot owner/type/mode");
    require(st.st_size >= 0 && (uint64_t)st.st_size <= MAX_SNAPSHOT, "snapshot size");
    int fd = (int)syscall(SYS_memfd_create, "ace3v-offline-snapshot", MFD_CLOEXEC | MFD_ALLOW_SEALING); if (fd < 0) die("memfd_create");
    char b[16384]; size_t total = 0; ssize_t n;
    while ((n = read(in, b, sizeof(b))) != 0) { if (n < 0) { if (errno == EINTR) continue; die("snapshot read"); } total += (size_t)n; require(total <= MAX_SNAPSHOT, "snapshot growth"); write_all(fd, b, (size_t)n); }
    close(in); require(lseek(fd, 0, SEEK_SET) == 0, "snapshot rewind");
    require(fcntl(fd, F_ADD_SEALS, F_SEAL_WRITE | F_SEAL_GROW | F_SEAL_SHRINK | F_SEAL_SEAL) == 0, "snapshot seals"); return fd;
}
/* FD3 is the sole data allowlist: sealed memfd only. Never an inherited socket. */
static void fds(int data) {
    for (int i = 1; i <= 2; ++i) { struct stat st; require(fstat(i, &st) == 0 && (S_ISREG(st.st_mode) || S_ISFIFO(st.st_mode) || (S_ISCHR(st.st_mode) && major(st.st_rdev) == 1 && minor(st.st_rdev) == 3)), "stdout/stderr must be pipe, regular log or dev-null"); }
    int null = open("/dev/null", O_RDONLY | O_CLOEXEC); if (null < 0) die("stdin null"); require(dup2(null, 0) == 0, "stdin dup"); if (null > 2) close(null);
    if (data >= 0) { if (data != 3) { require(dup2(data, 3) == 3, "snapshot FD3"); close(data); } require(fcntl(3, F_SETFD, 0) == 0, "snapshot inherit"); }
    else close(3);
    require(syscall(SYS_close_range, 4U, UINT_MAX, 0U) == 0, "close_range allowlist");
}
static void drop(uid_t uid, int host) {
    if (setgroups(0, NULL) != 0) require(host && errno == EPERM && equals_file("/proc/self/setgroups", "deny"), "clear groups");
    for (int c = 0; c <= 63; ++c) {
        errno = 0; int b = prctl(PR_CAPBSET_READ, c, 0, 0, 0);
        if (b < 0 && errno == EINVAL) break;
        if (b < 0 || prctl(PR_CAPBSET_DROP, c, 0, 0, 0) < 0) die("drop bounding capability");
    }
    require(prctl(PR_CAP_AMBIENT, PR_CAP_AMBIENT_CLEAR_ALL, 0, 0, 0) == 0, "clear ambient");
    require(setresgid(uid, uid, uid) == 0 && setresuid(uid, uid, uid) == 0, "drop identity");
    struct __user_cap_header_struct hdr = {_LINUX_CAPABILITY_VERSION_3, 0}; struct __user_cap_data_struct caps[2] = {{0}, {0}};
    require(syscall(SYS_capset, &hdr, caps) == 0, "drop capability sets");
    require(prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) == 0, "no_new_privs");
    require(prctl(PR_SET_DUMPABLE, 0, 0, 0, 0) == 0, "disable dumpability");
}
static int status(int s) { return WIFEXITED(s) ? WEXITSTATUS(s) : 128 + WTERMSIG(s); }
static int wait_one(pid_t p) { int s; while (waitpid(p, &s, 0) < 0) if (errno != EINTR) die("waitpid"); return status(s); }
int main(int argc, char **argv) {
    if (argc == 3 && strcmp(argv[1], "--check-release") == 0) { puts(release_ok(argv[2]) ? "RELEASE_PASS" : "RELEASE_FAIL"); return release_ok(argv[2]) ? 0 : 1; }
    int host = 0, self = 0, i = 1, data = -1, ipc = 0;
#ifdef ACE3V_HOST_TEST
    if (i < argc && strcmp(argv[i], "--host-smoke") == 0) { host = 1; ++i; }
#endif
    if (i < argc && strcmp(argv[i], "--self-probe") == 0) { self = 1; ++i; }
    if (i + 1 < argc && strcmp(argv[i], "--snapshot") == 0) { data = snapshot(argv[i+1]); i += 2; }
    require(i < argc && strcmp(argv[i], "--") == 0 && ++i < argc && argv[i][0] == '/', "usage: [--self-probe] [--snapshot FILE] -- /absolute/payload [args]");
    require(getuid() == 0, "root setup required");
    if (!host) {
        struct utsname u; require(uname(&u) == 0 && release_ok(u.release), "KMI release mismatch");
        require(sysconf(_SC_PAGESIZE) == 4096, "4K pages required");
        require(equals_file("/sys/fs/selinux/enforce", "1"), "SELinux enforcing required");
        require(equals_file("/proc/self/attr/current", "u:r:ace3v_diag_launcher:s0"), "enrolled launcher domain required");
#ifdef __ANDROID__
        char model[PROP_VALUE_MAX], device[PROP_VALUE_MAX];
        __system_property_get("ro.product.model", model); __system_property_get("ro.product.device", device);
        require(strcmp(model, "PJF110") == 0 || strcmp(model, "OP5958L1") == 0 || strcmp(device, "OP5958L1") == 0, "PJF110 / OP5958L1 required");
#endif
        const char *required[] = {"NAMESPACES", "PID_NS", "NET_NS", "UTS_NS", "CGROUPS", "PROC_FS", "SYSFS", "AUDIT", "SECURITY_SELINUX"};
        for (unsigned j = 0; j < sizeof(required)/sizeof(*required); ++j) require(cfg_enabled(required[j]), required[j]);
        ipc = cfg_enabled("IPC_NS"); no_active_uid();
        if (self) require(strcmp(argv[i], "/system_ext/bin/ace3v-ns/ace3v-env-probe") == 0, "self-probe executable fixed");
        struct stat st; require(lstat(WORKSPACE, &st) == 0 && S_ISDIR(st.st_mode) && st.st_uid == 0 && !(st.st_mode & 077), "product workspace enrollment required");
    }
#ifdef ACE3V_HOST_TEST
    else ipc = 1;
#endif
    fds(data); signals();
    int control[2]; require(pipe2(control, O_CLOEXEC) == 0, "parent liveness pipe");
    int flags = CLONE_NEWNS | CLONE_NEWNET | CLONE_NEWPID | CLONE_NEWUTS | CLONE_NEWCGROUP;
    if (ipc) flags |= CLONE_NEWIPC;
    require(unshare(flags) == 0, "unshare standard namespaces");
    pid_t init = fork(); if (init < 0) die("namespace fork");
    if (init > 0) {
        close(control[0]); supervised = init; write_all(control[1], "R", 1);
        int rc = wait_one(init); close(control[1]); return rc;
    }
    supervised = 0; close(control[1]);
    require(prctl(PR_SET_PDEATHSIG, SIGKILL) == 0, "PID1 parent-death");
    char ready; require(read(control[0], &ready, 1) == 1 && ready == 'R', "parent died before setup");
    require(getpid() == 1, "namespace PID1 required");
    require(mount(NULL, "/", NULL, MS_REC | MS_PRIVATE, NULL) == 0, "MS_PRIVATE");
    require(mount("proc", "/proc", "proc", MS_NOSUID | MS_NODEV | MS_NOEXEC, NULL) == 0, "fresh proc");
    require(mount("sysfs", "/sys", "sysfs", MS_RDONLY | MS_NOSUID | MS_NODEV | MS_NOEXEC, NULL) == 0, "read-only sysfs");
    const char *work = host ? "/tmp" : WORKSPACE;
    uid_t payload_uid = host ? ACE3V_TEST_UID : UID_DIAG;
    char options[128]; snprintf(options, sizeof(options), "size=16m,nr_inodes=4096,mode=0700,uid=%u,gid=%u", payload_uid, payload_uid);
    require(mount("tmpfs", work, "tmpfs", MS_NOSUID | MS_NODEV | MS_NOEXEC, options) == 0, "bounded workspace tmpfs");
    require(sethostname("ace3v-diag", 10) == 0, "private hostname");
    fprintf(stderr, "ISOLATION_NAMESPACES pid,net,mnt,cgroup,uts ipc=%s; tmpfs=16MiB/4096inodes; snapshot=%s\n", ipc ? "isolated" : "UNAVAILABLE", data >= 0 ? "sealed-FD3" : "none");
    require(chdir(work) == 0, "workspace cwd");
    struct rlimit nofile = {256, 256}, nproc = {64, 64}, core = {0, 0};
    require(setrlimit(RLIMIT_NOFILE, &nofile) == 0 && (host || setrlimit(RLIMIT_NPROC, &nproc) == 0) && setrlimit(RLIMIT_CORE, &core) == 0, "resource limits");
    drop(payload_uid, host);
    /* Kernel clears PDEATHSIG on setuid. Re-arm for the unprivileged supervisor. */
    require(prctl(PR_SET_PDEATHSIG, SIGKILL) == 0, "rearm parent-death");
    struct pollfd alive = {.fd = control[0], .events = POLLHUP};
    require(poll(&alive, 1, 0) == 0, "parent died during identity drop");
    close(control[0]);
    require(clearenv() == 0, "clear inherited environment");
    require(setenv("PATH", "/system_ext/bin/ace3v-ns:/system/bin", 1) == 0 && setenv("TMPDIR", work, 1) == 0, "environment");
    if (data >= 0) require(setenv("ACE3V_SNAPSHOT_FD", "3", 1) == 0, "snapshot environment");
    pid_t payload = fork(); if (payload < 0) die("payload fork");
    if (payload == 0) {
        if (!host) {
            int attr = open("/proc/self/attr/exec", O_WRONLY | O_CLOEXEC); if (attr < 0) die("SELinux exec context");
            const char *context = self ? "u:r:ace3v_self_probe:s0" : "u:r:ace3v_diag:s0";
            write_all(attr, context, strlen(context)); close(attr);
        }
        execv(argv[i], argv + i); die("payload exec transition");
    }
    supervised = payload;
    /* PID1 remains alive and reaps orphans; exiting kills all remaining namespace
       tasks. Mounts/tmpfs disappear with the namespace, also on SIGKILL. */
    int s, rc = 1; pid_t got;
    for (;;) { got = waitpid(-1, &s, 0); if (got < 0) { if (errno == EINTR) continue; die("PID1 reaper"); } if (got == payload) { rc = status(s); break; } }
    (void)kill(-1, SIGKILL);
    return rc;
}
