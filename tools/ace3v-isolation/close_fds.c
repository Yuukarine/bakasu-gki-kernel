#define _GNU_SOURCE
#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <string.h>
#include <sys/syscall.h>
#include <unistd.h>

/* No custom kernel ABI: close_range(2) is available on the target Linux 6.1. */
int main(int argc, char **argv)
{
    if (argc < 2 || argv[1][0] != '/') {
        fputs("close-fds: absolute executable required\n", stderr);
        return 2;
    }
    if (syscall(SYS_close_range, 3U, UINT_MAX, 0U) != 0) {
        fprintf(stderr, "close-fds: close_range: %s\n", strerror(errno));
        return 1;
    }
    execv(argv[1], argv + 1);
    fprintf(stderr, "close-fds: execv: %s\n", strerror(errno));
    return 1;
}
