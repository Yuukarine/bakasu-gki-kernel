/* Read-only UAPI pinned to BakaSU cac1e793 and SUSFS v2.4.0.
 * supercall/supercall.c + dispatch.c; linux/susfs{,_def}.h.
 * Invalid Linux reboot magics: these queries cannot request a host reboot.
 * syscall return may be EINVAL after an inline hook; the authoritative reply
 * is the kernel-written err and buffer, initialized to failure sentinels.
 */
#ifndef KTOOL_SUSFS_RUNTIME_PROBE_H
#define KTOOL_SUSFS_RUNTIME_PROBE_H
#include <errno.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/syscall.h>
#include <unistd.h>
#define KTOOL_SUSFS_VERSION_CMD 0x555e1
#define KTOOL_SUSFS_FEATURES_CMD 0x555e2
#define KTOOL_SUSFS_VARIANT_CMD 0x555e3
struct probe_string { char text[16]; int err; };
struct probe_features { char text[8192]; int err; };
_Static_assert(offsetof(struct probe_string, err) == 16, "SUSFS version UAPI");
_Static_assert(offsetof(struct probe_features, err) == 8192, "SUSFS features UAPI");
#ifndef KTOOL_SUSFS_QUERY
#define KTOOL_SUSFS_QUERY(cmd, ptr) syscall(SYS_reboot, 0xDEADBEEFUL, 0xFAFAFAFAUL, (unsigned long)(cmd), (ptr))
#endif
static int susfs_runtime_probe(void) {
    struct probe_string version = { .err = 126 }, variant = { .err = 126 };
    struct probe_features features = { .err = 126 };
    errno = 0;
    long rv = KTOOL_SUSFS_QUERY(KTOOL_SUSFS_VERSION_CMD, &version);
    int ev = errno;
    errno = 0;
    long rf = KTOOL_SUSFS_QUERY(KTOOL_SUSFS_FEATURES_CMD, &features);
    int ef = errno;
    errno = 0;
    long rt = KTOOL_SUSFS_QUERY(KTOOL_SUSFS_VARIANT_CMD, &variant);
    int et = errno;
    printf("SUSFS_QUERY version_rc=%ld errno=%d status=%d features_rc=%ld errno=%d status=%d variant_rc=%ld errno=%d status=%d\n",
           rv, ev, version.err, rf, ef, features.err, rt, et, variant.err);
    if (version.err || features.err || variant.err ||
        !memchr(version.text, 0, sizeof(version.text)) ||
        !memchr(features.text, 0, sizeof(features.text)) ||
        !memchr(variant.text, 0, sizeof(variant.text)) ||
        strcmp(version.text, "v2.4.0") || strcmp(variant.text, "GKI")) {
        puts("SUSFS_RUNTIME_FAIL: absent/uninitialized/invalid UAPI reply"); return 1;
    }
    const char *required[] = {
        "CONFIG_KSU_SUSFS_SUS_PATH\n", "CONFIG_KSU_SUSFS_SUS_MOUNT\n",
        "CONFIG_KSU_SUSFS_SUS_KSTAT\n", "CONFIG_KSU_SUSFS_SPOOF_UNAME\n",
        "CONFIG_KSU_SUSFS_SPOOF_CMDLINE_OR_BOOTCONFIG\n",
        "CONFIG_KSU_SUSFS_OPEN_REDIRECT\n", "CONFIG_KSU_SUSFS_SUS_MAP\n"
    };
    for (size_t i = 0; i < sizeof(required) / sizeof(required[0]); ++i) {
        if (!strstr(features.text, required[i])) {
            puts("SUSFS_RUNTIME_FAIL: missing required feature"); return 1;
        }
    }
    if (strstr(features.text, "CONFIG_KSU_SUSFS_ENABLE_LOG\n")) {
        puts("SUSFS_RUNTIME_FAIL: logging enabled"); return 1;
    }
    printf("SUSFS_RUNTIME_VERSION=%s\nSUSFS_RUNTIME_VARIANT=%s\n", version.text, variant.text);
    printf("SUSFS_RUNTIME_FEATURES_BEGIN\n%sSUSFS_RUNTIME_FEATURES_END\n", features.text);
    puts("SUSFS_RUNTIME_PASS status=0 queries=3");
    return 0;
}
#endif
