/* Minimal ARM64 QEMU PID1; build with cross GCC, not the kernel toolchain. */
#include "susfs_runtime_probe.h"
#include <stdio.h>
#include <fcntl.h>
#include <stdlib.h>
#include <sys/mount.h>
#include <sys/reboot.h>
#include <unistd.h>
int main(void) {
    if (mount("devtmpfs", "/dev", "devtmpfs", 0, NULL) ||
        mount("proc", "/proc", "proc", 0, NULL) ||
        mount("sysfs", "/sys", "sysfs", 0, NULL)) {
        puts("KTOOL_INIT_FAILURE"); fflush(stdout); return 1;
    }
    int console = open("/dev/console", O_RDWR);
    if (console < 0) return 1;
    for (int fd = 0; fd < 3; ++fd) {
        if (dup2(console, fd) < 0) return 1;
    }
    if (console > 2) close(console);
    sleep(3);
    puts("KTOOL_INIT_OK");
    if (susfs_runtime_probe()) { fflush(stdout); return 1; }
    puts("KTOOL_POWEROFF"); fflush(stdout);
    reboot(RB_POWER_OFF);
    return 1;
}
