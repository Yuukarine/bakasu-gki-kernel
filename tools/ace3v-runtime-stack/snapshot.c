#define _GNU_SOURCE
/* Transparent, self-only diagnostics. No target PID/address or payload API. */
#include <errno.h>
#include <fcntl.h>
#include <linux/memfd.h>
#include <poll.h>
#include <signal.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/mman.h>
#include <sys/time.h>
#include <sys/types.h>
#include <sys/un.h>
#include <unistd.h>

#ifndef ACE3V_SOCKET_NAME
#define ACE3V_SOCKET_NAME "ace3v_diagnostics_v1"
#endif

static int read_text(const char *path, char *b, size_t size) {
    b[0] = 0;
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    if (fd < 0) return errno;
    ssize_t n = read(fd, b, size - 1);
    int error = n < 0 ? errno : 0;
    close(fd);
    if (n < 0) { b[0] = 0; return error; }
    b[n] = 0;
    b[strcspn(b, "\n")] = 0;
    return 0;
}

static void quoted(FILE *out, const char *s) {
    fputc('"', out);
    for (const unsigned char *p = (const unsigned char *)s; *p; ++p) {
        if (*p == '"' || *p == '\\') fprintf(out, "\\%c", *p);
        else if (*p < 32 || *p >= 127) fprintf(out, "\\u%04x", *p);
        else fputc(*p, out);
    }
    fputc('"', out);
}

static void memfd(FILE *out) {
    int fd = memfd_create("ace3v-diagnostic-data", MFD_CLOEXEC | MFD_ALLOW_SEALING);
    int error = fd < 0 ? errno : 0, sealed = 0, denied = 0;
    if (fd >= 0) {
        if (write(fd, "D", 1) != 1) error = errno ? errno : EIO;
        else if (fcntl(fd, F_ADD_SEALS, F_SEAL_SEAL | F_SEAL_GROW | F_SEAL_SHRINK | F_SEAL_WRITE) < 0) error = errno;
        else {
            sealed = 1;
            errno = 0;
            denied = pwrite(fd, "X", 1, 0) == -1 && errno == EPERM;
        }
        close(fd);
    }
    fprintf(out, "\"memfd\":{\"errno\":%d,\"sealed\":%s,\"negative_write_denied\":%s},",
            error, sealed ? "true" : "false", denied ? "true" : "false");
}

static void smaps(FILE *out) {
    const char *keys[] = {"Rss", "Shared_Clean", "Shared_Dirty", "Private_Clean", "Private_Dirty", "Anonymous"};
    long values[6] = {0}; unsigned seen = 0;
    FILE *f = fopen("/proc/self/smaps_rollup", "re");
    int error = f ? 0 : errno;
    char line[512], key[128]; long value;
    if (f) {
        while (fgets(line, sizeof(line), f)) {
            if (sscanf(line, "%127[^:]: %ld kB", key, &value) != 2) continue;
            for (unsigned i = 0; i < 6; ++i) if (strcmp(key, keys[i]) == 0) {
                if ((seen & (1U << i)) || value < 0) error = EINVAL;
                values[i] = value; seen |= 1U << i;
            }
        }
        if (ferror(f)) error = EIO;
        fclose(f);
        if (seen != 63) error = EIO;
    }
    fprintf(out, "\"smaps\":{\"errno\":%d,\"unit\":\"kB\",\"values\":{", error);
    for (unsigned i = 0; i < 6; ++i) {
        if (i) fputc(',', out);
        quoted(out, keys[i]); fprintf(out, ":%ld", values[i]);
    }
    fputs("}},", out);
    f = fopen("/proc/self/maps", "re"); error = f ? 0 : errno;
    int found = 0;
    if (f) {
        while (fgets(line, sizeof(line), f)) if (strstr(line, "[uprobes]")) found = 1;
        if (ferror(f)) error = EIO;
        fclose(f);
    }
    fprintf(out, "\"self_maps\":{\"errno\":%d,\"uprobes_present\":%s},", error, found ? "true" : "false");
}

static int snapshot(FILE *out, const char *transport) {
    fprintf(out, "{\"schema\":1,\"scope\":\"self-only\",\"uid\":%u,\"pid\":%d,\"page_size\":%ld,\"transport\":",
            (unsigned)getuid(), (int)getpid(), sysconf(_SC_PAGESIZE));
    quoted(out, transport);
    fputs(",\"namespaces\":{", out);
    const char *names[] = {"pid", "net", "mnt"};
    for (unsigned i = 0; i < 3; ++i) {
        char path[128], b[128];
        snprintf(path, sizeof(path), "/proc/self/ns/%s", names[i]);
        ssize_t n = readlink(path, b, sizeof(b) - 1);
        int error = n < 0 ? errno : 0;
        if (n >= 0) b[n] = 0; else b[0] = 0;
        if (i) fputc(',', out);
        quoted(out, names[i]); fprintf(out, ":{\"errno\":%d,\"value\":", error); quoted(out, b); fputc('}', out);
    }
    fputs("},", out); memfd(out); smaps(out);
    char b[256]; int error = read_text("/proc/self/attr/current", b, sizeof(b));
    fprintf(out, "\"selinux_context\":{\"errno\":%d,\"value\":", error); quoted(out, b); fputs("},", out);
    error = read_text("/sys/fs/selinux/enforce", b, sizeof(b));
    fprintf(out, "\"selinux_enforce\":{\"errno\":%d,\"value\":", error); quoted(out, b);
    fputs("},\"audit_delivery\":\"UNVERIFIED\",\"network_functionality\":\"UNVERIFIED\"}\n", out);
    return fflush(out) == 0 && !ferror(out) ? 0 : 1;
}

/* Explicit opt-in collector -> sibling bridge handoff. Snapshot stays in RAM;
 * the inherited descriptor contains data, never executable code. */
static int sealed_stream(void) {
    char executable[4096], number[32];
    ssize_t n = readlink("/proc/self/exe", executable, sizeof(executable) - 1);
    if (n < 0 || (size_t)n >= sizeof(executable) - 1) return 1;
    executable[n] = 0;
    char *slash = strrchr(executable, '/');
    if (!slash || (size_t)(slash - executable) + sizeof("/ace3v-framed-stream") > sizeof(executable)) return 1;
    strcpy(slash, "/ace3v-framed-stream");
    int fd = memfd_create("ace3v-self-snapshot", MFD_CLOEXEC | MFD_ALLOW_SEALING);
    if (fd < 0) return 1;
    int writer = dup(fd);
    if (writer < 0) { close(fd); return 1; }
    FILE *out = fdopen(writer, "w");
    if (!out) { close(writer); close(fd); return 1; }
    int result = snapshot(out, "unix-framed-memfd");
    if (fclose(out)) result = 1;
    if (result || fcntl(fd, F_ADD_SEALS, F_SEAL_WRITE | F_SEAL_SHRINK | F_SEAL_GROW | F_SEAL_SEAL) < 0 ||
        fcntl(fd, F_SETFD, 0) < 0) { close(fd); return 1; }
    snprintf(number, sizeof(number), "%d", fd);
    char *args[] = {executable, "--memfd-fd", number, NULL};
    execv(executable, args);
    close(fd);
    fputs("DIAGNOSTIC_FAIL: sibling framed stream unavailable\n", stderr);
    return 1;
}

int main(int argc, char **argv) {
    if (argc == 2 && strcmp(argv[1], "--sealed-stream") == 0) return sealed_stream();
    if (argc == 2 && strcmp(argv[1], "--snapshot") == 0) return snapshot(stdout, "stdout");
    if (argc != 2 || strcmp(argv[1], "--once") != 0) {
        fputs("usage: ace3v-diagnostic-snapshot --snapshot | --once | --sealed-stream\n", stderr); return 2;
    }
    signal(SIGPIPE, SIG_IGN);
    int fd = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);
    if (fd < 0) { perror("socket"); return 1; }
    struct sockaddr_un addr = {.sun_family = AF_UNIX};
    const char *name = ACE3V_SOCKET_NAME; size_t n = strlen(name);
    if (n > sizeof(addr.sun_path) - 2) { close(fd); return 1; }
    memcpy(addr.sun_path + 1, name, n);
    if (bind(fd, (struct sockaddr *)&addr, (socklen_t)(offsetof(struct sockaddr_un, sun_path) + 1 + n)) < 0 || listen(fd, 1) < 0) {
        perror("bind/listen"); close(fd); return 1;
    }
    fputs("DIAGNOSTIC_LISTENING unix-abstract, one snapshot, timeout=15s\n", stderr); fflush(stderr);
    struct pollfd p = {.fd = fd, .events = POLLIN};
    int ready = poll(&p, 1, 15000);
    if (ready <= 0) { fputs("DIAGNOSTIC_TIMEOUT_OR_INTERRUPTED\n", stderr); close(fd); return 1; }
    int client = accept4(fd, NULL, NULL, SOCK_CLOEXEC); close(fd);
    if (client < 0) { perror("accept"); return 1; }
    struct ucred cred; socklen_t size = sizeof(cred);
    if (getsockopt(client, SOL_SOCKET, SO_PEERCRED, &cred, &size) < 0 ||
        (cred.uid != getuid() && cred.uid != 0 && cred.uid != 2000)) {
        fputs("DIAGNOSTIC_PEER_DENIED\n", stderr); close(client); return 1;
    }
    struct timeval timeout = {.tv_sec = 5};
    if (setsockopt(client, SOL_SOCKET, SO_SNDTIMEO, &timeout, sizeof(timeout)) < 0) { close(client); return 1; }
    FILE *out = fdopen(client, "w");
    if (!out) { close(client); return 1; }
    int result = snapshot(out, "unix-abstract");
    if (fclose(out) != 0) result = 1;
    fputs("DIAGNOSTIC_EXIT no persistent service\n", stderr);
    return result;
}
