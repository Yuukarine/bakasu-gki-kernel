/* Transparent, bounded data transport only. Never executes frame contents. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <time.h>
#include <unistd.h>

#ifndef ACE3V_STREAM_NAME
#define ACE3V_STREAM_NAME "ace3v_stream_v1"
#endif
#ifndef ACE3V_IDLE_SECONDS
#define ACE3V_IDLE_SECONDS 30
#endif
#define LIMIT 65536U
#define SEALS (F_SEAL_WRITE | F_SEAL_SHRINK | F_SEAL_GROW | F_SEAL_SEAL)
static volatile sig_atomic_t stopped;
static void stop(int sig) { stopped = sig; }
struct frame {
    unsigned char bytes[LIMIT + 4];
    size_t used, goal, sent;
    int eof;
};
static void init_frame(struct frame *f) { memset(f, 0, sizeof(*f)); f->goal = 4; }
static double now(void)
{
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) return 0;
    return (double)t.tv_sec + (double)t.tv_nsec / 1e9;
}
/* Only a complete, bounded frame is ever made visible to the sink. */
static int receive_frame(struct frame *f, int fd)
{
    ssize_t n = read(fd, f->bytes + f->used, f->goal - f->used);
    if (n < 0) return errno == EINTR || errno == EAGAIN ? 0 : -1;
    if (!n) {
        if (f->used) { errno = EPROTO; return -1; }
        f->eof = 1; return 1;
    }
    f->used += (size_t)n;
    if (f->used == 4 && f->goal == 4) {
        uint32_t len = ((uint32_t)f->bytes[0] << 24) | ((uint32_t)f->bytes[1] << 16)
                     | ((uint32_t)f->bytes[2] << 8) | (uint32_t)f->bytes[3];
        if (len > LIMIT) { errno = EMSGSIZE; return -1; }
        f->goal = (size_t)len + 4;
    }
    return 1;
}
static int send_frame(struct frame *f, int fd)
{
    ssize_t n = write(fd, f->bytes + f->sent, f->used - f->sent);
    if (n < 0) return errno == EINTR || errno == EAGAIN ? 0 : -1;
    if (!n) { errno = EIO; return -1; }
    f->sent += (size_t)n;
    if (f->sent == f->used) init_frame(f);
    return 1;
}
static int memfd_frame(struct frame *f, int fd)
{
    struct stat st;
    char path[64], link[256];
    int copy = fcntl(fd, F_DUPFD_CLOEXEC, 3);
    if (copy < 0) return -1;
    int seals = fcntl(copy, F_GET_SEALS);
    snprintf(path, sizeof(path), "/proc/self/fd/%d", copy);
    ssize_t n = readlink(path, link, sizeof(link) - 1);
    if (n >= 0) link[n] = '\0';
    if (seals < 0 || (seals & SEALS) != SEALS || n < 0 ||
        strncmp(link, "/memfd:", 7) || fstat(copy, &st) ||
        !S_ISREG(st.st_mode) || st.st_size < 0 || st.st_size > LIMIT) {
        close(copy); errno = EINVAL; return -1;
    }
    uint32_t len = (uint32_t)st.st_size;
    f->bytes[0] = (unsigned char)(len >> 24); f->bytes[1] = (unsigned char)(len >> 16);
    f->bytes[2] = (unsigned char)(len >> 8); f->bytes[3] = (unsigned char)len;
    size_t done = 0;
    while (done < len) {
        ssize_t got = pread(copy, f->bytes + 4 + done, len - done, (off_t)done);
        if (got < 0 && errno == EINTR) continue;
        if (got <= 0) { close(copy); errno = EIO; return -1; }
        done += (size_t)got;
    }
    close(copy); f->used = f->goal = (size_t)len + 4;
    return 0;
}
static int relay(int peer, struct frame *out)
{
    struct frame in;
    init_frame(&in);
    int fds[] = {STDIN_FILENO, STDOUT_FILENO, peer};
    int flags[3] = {-1, -1, -1}, result = -1, shut = 0;
    double last = now();
    for (int i = 0; i < 3; i++) {
        flags[i] = fcntl(fds[i], F_GETFL);
        if (flags[i] < 0 || fcntl(fds[i], F_SETFL, flags[i] | O_NONBLOCK)) goto done;
    }
    while (!stopped) {
        int oc = out->used == out->goal, ic = in.used == in.goal;
        if (out->eof && !shut) {
            if (shutdown(peer, SHUT_WR)) goto done;
            shut = 1;
        }
        if (out->eof && in.eof) { result = 0; break; }
        short events = (short)((!in.eof && !ic ? POLLIN : 0) | (oc ? POLLOUT : 0));
        struct pollfd p[] = {
            {out->eof || oc ? -1 : STDIN_FILENO, POLLIN, 0},
            {ic ? STDOUT_FILENO : -1, POLLOUT, 0},
            {events ? peer : -1, events, 0}
        };
        int ready = poll(p, 3, 100);
        if (ready < 0) { if (errno == EINTR) continue; goto done; }
        if (now() - last > ACE3V_IDLE_SECONDS) { errno = ETIMEDOUT; goto done; }
        int progress = 0, n;
        if (p[0].revents & (POLLIN | POLLHUP)) {
            n = receive_frame(out, STDIN_FILENO); if (n < 0) goto done; progress |= n;
        }
        if (p[1].revents & POLLOUT) {
            n = send_frame(&in, STDOUT_FILENO); if (n < 0) goto done; progress |= n;
        }
        if (!in.eof && !ic && (p[2].revents & (POLLIN | POLLHUP))) {
            n = receive_frame(&in, peer); if (n < 0) goto done; progress |= n;
        }
        if (oc && (p[2].revents & POLLOUT)) {
            n = send_frame(out, peer); if (n < 0) goto done; progress |= n;
        }
        for (int i = 0; i < 3; i++) {
            if (p[i].revents & (POLLERR | POLLNVAL)) { errno = EIO; goto done; }
        }
        if (p[1].revents & POLLHUP) { errno = EPIPE; goto done; }
        if (progress) last = now();
    }
done:
    for (int i = 0; i < 3; i++) if (flags[i] >= 0) (void)fcntl(fds[i], F_SETFL, flags[i]);
    return result;
}
int main(int argc, char **argv)
{
    struct frame out;
    init_frame(&out);
    int inherited = -1, listener = -1, peer = -1, result = 1;
    if (argc == 3 && !strcmp(argv[1], "--memfd-fd")) {
        char *end;
        errno = 0;
        long value = strtol(argv[2], &end, 10);
        if (errno || !*argv[2] || *end || value < 3 || value > 1048576) return 2;
        inherited = (int)value;
    } else if (argc != 1) {
        fprintf(stderr, "usage: ace3v-framed-stream [--memfd-fd INHERITED_FD]\n"); return 2;
    }
    struct sigaction sa;
    memset(&sa, 0, sizeof(sa)); sa.sa_handler = stop; sigemptyset(&sa.sa_mask);
    if (sigaction(SIGINT, &sa, NULL) || sigaction(SIGTERM, &sa, NULL)) return 1;
    signal(SIGPIPE, SIG_IGN);
    if (inherited >= 0 && memfd_frame(&out, inherited)) {
        fprintf(stderr, "STREAM_FAIL: require bounded memfd with all four seals\n"); return 1;
    }
    if (inherited >= 0) close(inherited);
    listener = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);
    if (listener < 0) goto done;
    struct sockaddr_un address;
    memset(&address, 0, sizeof(address)); address.sun_family = AF_UNIX;
    _Static_assert(sizeof(ACE3V_STREAM_NAME) < sizeof(address.sun_path), "socket name too long");
    memcpy(address.sun_path + 1, ACE3V_STREAM_NAME, sizeof(ACE3V_STREAM_NAME) - 1);
    if (bind(listener, (struct sockaddr *)&address,
             (socklen_t)(offsetof(struct sockaddr_un, sun_path) + sizeof(ACE3V_STREAM_NAME))) ||
        listen(listener, 1)) goto done;
    fprintf(stderr, "STREAM_LISTENING: abstract AF_UNIX; framed data only\n");
    double start = now();
    while (!stopped && now() - start < 15) {
        struct pollfd p = {listener, POLLIN, 0};
        int n = poll(&p, 1, 100);
        if (n < 0 && errno == EINTR) continue;
        if (n < 0) goto done;
        if (n > 0) { peer = accept4(listener, NULL, NULL, SOCK_CLOEXEC); break; }
    }
    if (peer < 0) goto done;
    struct ucred cred;
    socklen_t size = sizeof(cred);
    if (getsockopt(peer, SOL_SOCKET, SO_PEERCRED, &cred, &size) ||
        (cred.uid != getuid() && cred.uid != 0 && cred.uid != 2000)) goto done;
    close(listener); listener = -1;
    result = relay(peer, &out) ? 1 : 0;
done:
    if (peer >= 0) close(peer);
    if (listener >= 0) close(listener);
    if (stopped) return 128 + stopped;
    if (result) fprintf(stderr, "STREAM_FAIL: transport/protocol/timeout\n");
    return result;
}
