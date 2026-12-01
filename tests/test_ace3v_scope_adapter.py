#!/usr/bin/env python3
"""TDD unit and mock-syscall tests for tools/ace3v-scope-adapter."""
import os
from pathlib import Path
import socket
import struct
import subprocess
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parent.parent
ADAPTER_DIR = ROOT / 'tools/ace3v-scope-adapter'
HWBP_SRC = ROOT / 'tools/ace3v-hwbp-pool/hwbp_pool.c'


class ScopeAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (ROOT / 'artifacts').mkdir(exist_ok=True)
        cls.tmp = tempfile.TemporaryDirectory(dir=ROOT / 'artifacts', prefix='adapter-test-')
        cls.d = Path(cls.tmp.name)
        # Create a deep directory path > 520 bytes to test getline() + (deleted) maps parsing.
        deep = cls.d
        for i in range(4):
            deep = deep / (f'seg{i}_' + ('x' * 120))
        deep.mkdir(parents=True)
        cls.long_mod = deep / 'longmod_ace3v.so'

        cls.harness_c = cls.d / 'test_harness.c'
        cls.harness_c.write_text(r'''
#define _GNU_SOURCE
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/perf_event.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/socket.h>
#include <sys/syscall.h>
#include <sys/uio.h>
#include <unistd.h>
#include "ace3v_scope_adapter.h"

struct mock_log_entry {
    int option;
    unsigned long a2, a3, a4, a5;
};

static struct mock_log_entry g_logs[64];
static int g_log_count = 0;
static unsigned long g_fail_cmd = 0;
static int g_fail_errno = 0;
static unsigned long g_eexist_cmd = 0;

static uintptr_t g_mock_fault_addr = 0;
static int g_mock_allow_read_mem = 1;
static int g_mock_allow_find_mod = 1;
static uid_t g_mock_euid = 0;
static int g_pvm_calls = 0;

uid_t geteuid(void)
{
    return g_mock_euid;
}

ssize_t process_vm_readv(pid_t pid, const struct iovec *local_iov, unsigned long liovcnt,
                         const struct iovec *remote_iov, unsigned long riovcnt,
                         unsigned long flags)
{
    g_pvm_calls++;
    return syscall(SYS_process_vm_readv, pid, local_iov, liovcnt, remote_iov, riovcnt, flags);
}

static void reset_mock(void)
{
    memset(g_logs, 0, sizeof(g_logs));
    g_log_count = 0;
    g_fail_cmd = 0;
    g_fail_errno = 0;
    g_eexist_cmd = 0;
    g_mock_allow_read_mem = 1;
    g_mock_allow_find_mod = 1;
    g_mock_euid = 0;
    g_pvm_calls = 0;
}

int prctl(int option, unsigned long arg2, unsigned long arg3,
          unsigned long arg4, unsigned long arg5)
{
    if (g_log_count < 64) {
        g_logs[g_log_count++] = (struct mock_log_entry){option, arg2, arg3, arg4, arg5};
    }
    if (g_fail_cmd && arg2 == g_fail_cmd) {
        errno = g_fail_errno;
        return -1;
    }
    if (g_eexist_cmd && arg2 == g_eexist_cmd) {
        errno = EEXIST;
        return -1;
    }
    if (arg2 == ACE3V_SCOPE_CMD_GET_STATUS && arg3 != 0) {
        struct ace3v_scope_status *st = (struct ace3v_scope_status *)(uintptr_t)arg3;
        st->version = ACE3V_SCOPE_STATUS_VERSION;
        st->pid_count = 1;
        st->uid_count = 1;
        st->port_count = 0;
        st->mm_count = 1;
        st->session_count = 1;
        return 0;
    }
    if (arg2 == ACE3V_SCOPE_CMD_READ_MEM) {
        if (!g_mock_allow_read_mem) {
            errno = EINVAL;
            return -1;
        }
        struct ace3v_scope_read_batch *b = (struct ace3v_scope_read_batch *)(uintptr_t)arg3;
        if (!b || !b->count || b->count > ACE3V_SCOPE_READ_MAX_OPS || !b->ops_ptr || !b->flags) {
            errno = EINVAL;
            return -1;
        }
        struct ace3v_scope_read_op *kops = (struct ace3v_scope_read_op *)(uintptr_t)b->ops_ptr;
        for (uint32_t i = 0; i < b->count; i++) {
            kops[i].bytes_read = 0;
            kops[i].err = 0;
            if (!kops[i].size)
                continue;
            if (kops[i].size > ACE3V_SCOPE_READ_MAX_OP_BYTES) {
                kops[i].err = -EINVAL;
                continue;
            }
            if (g_mock_fault_addr &&
                kops[i].remote_addr <= (uint64_t)g_mock_fault_addr &&
                kops[i].remote_addr + kops[i].size > (uint64_t)g_mock_fault_addr) {
                uint64_t partial = (uint64_t)g_mock_fault_addr - kops[i].remote_addr;
                if (partial > 0)
                    memcpy((void *)(uintptr_t)kops[i].local_buf,
                           (const void *)(uintptr_t)kops[i].remote_addr,
                           (size_t)partial);
                kops[i].bytes_read = partial;
                kops[i].err = -EFAULT;
                continue;
            }
            memcpy((void *)(uintptr_t)kops[i].local_buf,
                   (const void *)(uintptr_t)kops[i].remote_addr,
                   (size_t)kops[i].size);
            kops[i].bytes_read = kops[i].size;
        }
        return 0;
    }
    if (arg2 == ACE3V_SCOPE_CMD_FIND_MODULE) {
        if (!g_mock_allow_find_mod) {
            errno = EINVAL;
            return -1;
        }
        struct ace3v_scope_mod_query *q = (struct ace3v_scope_mod_query *)(uintptr_t)arg3;
        if (!q || q->pid <= 0 || q->flags != 0 || q->name[0] == '\0') {
            errno = EINVAL;
            return -1;
        }
        if (strcmp(q->name, "libkernel_virt.so") == 0) {
            q->start = 0x7abc001000ULL;
            q->end = 0x7abc201000ULL;
            return 0;
        }
        errno = ENOENT;
        return -1;
    }
    return 0;
}

static uint64_t g_test_vals[130];

int main(int argc, char **argv)
{
    if (argc < 3) return 2;
    const char *sock_path = argv[1];
    const char *long_mod_path = argv[2];
    long page_sz = sysconf(_SC_PAGESIZE);
    assert(page_sz > 0);

    for (size_t i = 0; i < 130; i++)
        g_test_vals[i] = 0x1122334455660000ULL + i;

    /* 1. Normal cloak init + status + cleanup (UID was added -> DEL_UID called once) */
    reset_mock();
    assert(scope_self_cloak_init(10250, 9999) == 0);
    assert(g_log_count == 3);
    assert(g_logs[0].option == ACE3V_SCOPE_PRCTL_OPTION && g_logs[0].a2 == ACE3V_SCOPE_CMD_ADD_PID);
    assert(g_logs[1].a2 == ACE3V_SCOPE_CMD_ADD_UID && g_logs[1].a3 == 10250UL);
    assert(g_logs[2].a2 == ACE3V_SCOPE_CMD_ADD_TARGET_MM && g_logs[2].a3 == 9999UL);

    struct ace3v_scope_status st;
    assert(scope_self_cloak_status(&st) == 0);
    assert(st.version == 1 && st.mm_count == 1);

    assert(scope_self_cloak_cleanup(10250, 9999) == 0);
    assert(g_log_count == 7);
    assert(g_logs[4].a2 == ACE3V_SCOPE_CMD_DEL_TARGET_MM && g_logs[4].a3 == 9999UL);
    assert(g_logs[5].a2 == ACE3V_SCOPE_CMD_DEL_UID && g_logs[5].a3 == 10250UL);
    assert(g_logs[6].a2 == ACE3V_SCOPE_CMD_DEL_PID);

    /* Second cleanup must NOT send DEL_UID again since UID is no longer tracked */
    reset_mock();
    assert(scope_self_cloak_cleanup(10250, 9999) == 0);
    assert(g_log_count == 2);
    assert(g_logs[0].a2 == ACE3V_SCOPE_CMD_DEL_TARGET_MM);
    assert(g_logs[1].a2 == ACE3V_SCOPE_CMD_DEL_PID);

    /* 1b. Negative prctl errnos + rollback on partial failure */
    reset_mock();
    g_fail_cmd = ACE3V_SCOPE_CMD_ADD_PID;
    g_fail_errno = EPERM;
    assert(scope_self_cloak_init(10250, 9999) == -EPERM);
    assert(g_log_count == 1);

    reset_mock();
    g_fail_cmd = ACE3V_SCOPE_CMD_ADD_UID;
    g_fail_errno = EPERM;
    assert(scope_self_cloak_init(10250, 9999) == -EPERM);
    assert(g_log_count == 3);
    assert(g_logs[0].a2 == ACE3V_SCOPE_CMD_ADD_PID);
    assert(g_logs[1].a2 == ACE3V_SCOPE_CMD_ADD_UID);
    assert(g_logs[2].a2 == ACE3V_SCOPE_CMD_DEL_PID);

    reset_mock();
    g_fail_cmd = ACE3V_SCOPE_CMD_ADD_TARGET_MM;
    g_fail_errno = ESRCH;
    assert(scope_self_cloak_init(10250, 9999) == -ESRCH);
    assert(g_log_count == 5);
    assert(g_logs[3].a2 == ACE3V_SCOPE_CMD_DEL_UID && g_logs[3].a3 == 10250UL);
    assert(g_logs[4].a2 == ACE3V_SCOPE_CMD_DEL_PID);

    /* 1c. Pre-registered UID (EEXIST) must NOT be deleted on failure or cleanup */
    reset_mock();
    g_eexist_cmd = ACE3V_SCOPE_CMD_ADD_UID;
    assert(scope_self_cloak_init(10251, 9999) == 0);
    assert(scope_self_cloak_cleanup(10251, 9999) == 0);
    for (int i = 0; i < g_log_count; i++)
        assert(g_logs[i].a2 != ACE3V_SCOPE_CMD_DEL_UID);

    /* 2. Cached module base: path >511 bytes + " (deleted)" + prefer offset == 0 */
    int modfd = open(long_mod_path, O_CREAT | O_RDWR | O_TRUNC, 0600);
    assert(modfd >= 0);
    uint8_t zeros[8192];
    memset(zeros, 0xAA, sizeof(zeros));
    assert(write(modfd, zeros, (size_t)(2 * page_sz)) == 2 * page_sz);
    /* Reserve 4 pages, map offset=page_sz at slot 0 (lower VA) and offset=0 at slot 2 (higher VA) */
    uint8_t *arena = mmap(NULL, (size_t)(4 * page_sz), PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    assert(arena != MAP_FAILED);
    void *m_nonzero = mmap(arena, (size_t)page_sz, PROT_READ, MAP_PRIVATE | MAP_FIXED, modfd, page_sz);
    void *m_zero = mmap(arena + 2 * page_sz, (size_t)page_sz, PROT_READ, MAP_PRIVATE | MAP_FIXED, modfd, 0);
    assert(m_nonzero == arena && m_zero == arena + 2 * page_sz);
    close(modfd);
    assert(unlink(long_mod_path) == 0);

    struct scope_module_cache cache;
    scope_module_cache_init(&cache);
    uintptr_t base1 = 0, base2 = 0;
    assert(scope_cached_module_base(&cache, getpid(), "longmod_ace3v.so", &base1) == 0);
    assert(base1 == (uintptr_t)m_zero);
    assert(scope_cached_module_base(&cache, getpid(), "longmod_ace3v.so", &base2) == 0);
    assert(base2 == base1);

    /* 2b. Zero-procfs kernel module lookup: strict fail-closed vs explicit _or_fallback */
    reset_mock();
    uintptr_t kbase = 0, kbase_cached = 0;
    assert(scope_kernel_find_module(&cache, 99999, "libkernel_virt.so", &kbase) == 0);
    assert(kbase == 0x7abc001000ULL && g_log_count == 1);
    assert(g_logs[0].a2 == ACE3V_SCOPE_CMD_FIND_MODULE);
    assert(scope_kernel_find_module(&cache, 99999, "libkernel_virt.so", &kbase_cached) == 0);
    assert(kbase_cached == kbase && g_log_count == 1); /* served from cache without prctl */

    /* Strict call with non-root geteuid() != 0 returns -EINVAL without prctl or /proc access */
    reset_mock();
    scope_module_cache_invalidate(&cache, getpid());
    g_mock_euid = 1000;
    assert(scope_kernel_find_module(&cache, getpid(), "longmod_ace3v.so", &kbase) == -EINVAL);
    assert(g_log_count == 0);

    /* Strict call NEVER falls back to /proc/<pid>/maps on -EINVAL or -ENOSYS (even if mapped!) */
    reset_mock();
    g_mock_allow_find_mod = 0;
    assert(scope_kernel_find_module(&cache, getpid(), "longmod_ace3v.so", &kbase) == -EINVAL);
    reset_mock();
    g_fail_cmd = ACE3V_SCOPE_CMD_FIND_MODULE;
    g_fail_errno = ENOSYS;
    assert(scope_kernel_find_module(&cache, getpid(), "longmod_ace3v.so", &kbase) == -ENOSYS);

    /* Explicit _or_fallback MUST still fail closed on -EPERM / -ESRCH / -ENOENT */
    reset_mock();
    g_fail_cmd = ACE3V_SCOPE_CMD_FIND_MODULE;
    g_fail_errno = EPERM;
    assert(scope_kernel_find_module_or_fallback(&cache, getpid(), "longmod_ace3v.so", &kbase) == -EPERM);
    reset_mock();
    g_fail_cmd = ACE3V_SCOPE_CMD_FIND_MODULE;
    g_fail_errno = ESRCH;
    assert(scope_kernel_find_module_or_fallback(&cache, getpid(), "longmod_ace3v.so", &kbase) == -ESRCH);
    reset_mock();
    assert(scope_kernel_find_module_or_fallback(&cache, getpid(), "longmod_ace3v.so", &kbase) == -ENOENT);

    /* Explicit _or_fallback falls back cleanly on -EINVAL / -ENOSYS */
    reset_mock();
    g_mock_allow_find_mod = 0;
    kbase = 0;
    assert(scope_kernel_find_module_or_fallback(&cache, getpid(), "longmod_ace3v.so", &kbase) == 0);
    assert(kbase == (uintptr_t)m_zero);
    reset_mock();
    scope_module_cache_invalidate(&cache, getpid());
    g_fail_cmd = ACE3V_SCOPE_CMD_FIND_MODULE;
    g_fail_errno = ENOSYS;
    kbase = 0;
    assert(scope_kernel_find_module_or_fallback(&cache, getpid(), "longmod_ace3v.so", &kbase) == 0);
    assert(kbase == (uintptr_t)m_zero);
    assert(scope_kernel_find_module_or_fallback(NULL, getpid(), "nonexistent.so", &kbase) == -EINVAL);
    munmap(arena, (size_t)(4 * page_sz));

    /* 3. Batch process_vm_readv: chunk >=2 failure must propagate negative -errno */
    uint64_t out[130];
    struct scope_vm_read_op ops[130];
    void *prot_none = mmap(NULL, (size_t)page_sz, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    assert(prot_none != MAP_FAILED);
    for (size_t i = 0; i < 130; i++) {
        out[i] = 0;
        ops[i].remote_addr = (i == 128) ? (uintptr_t)prot_none : (uintptr_t)&g_test_vals[i];
        ops[i].local_buf = &out[i];
        ops[i].size = sizeof(uint64_t);
        ops[i].ok = 0;
    }
    ssize_t batch_err = scope_batch_vm_read(getpid(), ops, 130);
    assert(batch_err == -EFAULT);
    assert(ops[0].ok == 1 && ops[127].ok == 1 && ops[128].ok == 0);

    /* Full valid >128 batch succeeds completely */
    ops[128].remote_addr = (uintptr_t)&g_test_vals[128];
    ssize_t total = scope_batch_vm_read(getpid(), ops, 130);
    assert(total == (ssize_t)(130 * sizeof(uint64_t)));
    for (size_t i = 0; i < 130; i++) {
        assert(ops[i].ok == 1);
        assert(out[i] == g_test_vals[i]);
    }
    munmap(prot_none, (size_t)page_sz);

    /* 3b. Kernel READ_MEM (>128 ops, unaligned cross-page 8192B, partial fault, strict fail-closed vs _or_fallback) */
    reset_mock();
    memset(out, 0, sizeof(out));
    for (size_t i = 0; i < 130; i++)
        ops[i].ok = 0;
    total = scope_kernel_batch_read(getpid(), ops, 130);
    assert(total == (ssize_t)(130 * sizeof(uint64_t)));
    assert(g_log_count == 2 && g_pvm_calls == 0);
    assert(g_logs[0].a2 == ACE3V_SCOPE_CMD_READ_MEM && g_logs[1].a2 == ACE3V_SCOPE_CMD_READ_MEM);
    for (size_t i = 0; i < 130; i++) {
        assert(ops[i].ok == 1);
        assert(out[i] == g_test_vals[i]);
    }

    /* Unaligned cross-page read (8192 bytes spanning 3 pages from page_sz + 137) */
    uint8_t *cross_src = mmap(NULL, (size_t)(4 * page_sz), PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    assert(cross_src != MAP_FAILED);
    uint8_t *cross_dst = malloc(8192);
    assert(cross_dst != NULL);
    for (size_t i = 0; i < (size_t)(4 * page_sz); i++)
        cross_src[i] = (uint8_t)(i * 17U + 3U);
    struct scope_vm_read_op cross_op = {
        .remote_addr = (uintptr_t)(cross_src + page_sz + 137U),
        .local_buf = cross_dst,
        .size = 8192,
        .ok = 0,
    };
    reset_mock();
    assert(scope_kernel_batch_read(getpid(), &cross_op, 1) == 8192);
    assert(cross_op.ok == 1 && g_pvm_calls == 0);
    assert(memcmp(cross_dst, cross_src + page_sz + 137U, 8192) == 0);

    /* Partial fault inside read batch */
    uint8_t partial_dst[256];
    uint64_t ok_val = 0;
    struct scope_vm_read_op part_ops[2] = {
        { (uintptr_t)&g_test_vals[5], &ok_val, sizeof(ok_val), 0 },
        { (uintptr_t)(cross_src + 64U), partial_dst, sizeof(partial_dst), 0 },
    };
    g_mock_fault_addr = (uintptr_t)(cross_src + 128U);
    assert(scope_kernel_batch_read(getpid(), part_ops, 2) == (ssize_t)(sizeof(ok_val) + 64U));
    assert(part_ops[0].ok == 1 && ok_val == g_test_vals[5]);
    assert(part_ops[1].ok == 0 && g_pvm_calls == 0);
    g_mock_fault_addr = 0;
    free(cross_dst);
    munmap(cross_src, (size_t)(4 * page_sz));

    /* Oversize op (>64K) rejected cleanly before prctl */
    struct scope_vm_read_op huge_op = { (uintptr_t)&g_test_vals[0], out, ACE3V_SCOPE_READ_MAX_OP_BYTES + 1U, 0 };
    assert(scope_kernel_batch_read(getpid(), &huge_op, 1) == -EMSGSIZE);

    /* Strict call MUST return -EINVAL/-ENOSYS on non-root/unpatched kernel with ZERO process_vm_readv! */
    reset_mock();
    g_mock_euid = 1000;
    assert(scope_kernel_batch_read(getpid(), &ops[0], 1) == -EINVAL);
    assert(g_log_count == 0 && g_pvm_calls == 0);

    reset_mock();
    g_mock_allow_read_mem = 0;
    assert(scope_kernel_batch_read(getpid(), &ops[0], 1) == -EINVAL);
    assert(g_pvm_calls == 0);

    reset_mock();
    g_fail_cmd = ACE3V_SCOPE_CMD_READ_MEM;
    g_fail_errno = ENOSYS;
    assert(scope_kernel_batch_read(getpid(), &ops[0], 1) == -ENOSYS);
    assert(g_pvm_calls == 0);

    /* Explicit _or_fallback MUST fail closed on -EPERM / -ESRCH without process_vm_readv */
    reset_mock();
    g_fail_cmd = ACE3V_SCOPE_CMD_READ_MEM;
    g_fail_errno = EPERM;
    assert(scope_kernel_batch_read_or_fallback(getpid(), &ops[0], 1) == -EPERM);
    assert(g_pvm_calls == 0);

    reset_mock();
    g_fail_cmd = ACE3V_SCOPE_CMD_READ_MEM;
    g_fail_errno = ESRCH;
    assert(scope_kernel_batch_read_or_fallback(getpid(), &ops[0], 1) == -ESRCH);
    assert(g_pvm_calls == 0);

    /* Explicit _or_fallback succeeds on -EINVAL / -ENOSYS via process_vm_readv */
    reset_mock();
    g_mock_allow_read_mem = 0;
    memset(out, 0, sizeof(out));
    ops[0].ok = 0;
    assert(scope_kernel_batch_read_or_fallback(getpid(), ops, 1) == (ssize_t)sizeof(uint64_t));
    assert(ops[0].ok == 1 && out[0] == g_test_vals[0] && g_pvm_calls == 1);

    reset_mock();
    g_fail_cmd = ACE3V_SCOPE_CMD_READ_MEM;
    g_fail_errno = ENOSYS;
    memset(out, 0, sizeof(out));
    ops[0].ok = 0;
    assert(scope_kernel_batch_read_or_fallback(getpid(), ops, 1) == (ssize_t)sizeof(uint64_t));
    assert(ops[0].ok == 1 && out[0] == g_test_vals[0] && g_pvm_calls == 1);

    /* 4. AF_UNIX EPIPE without SIGPIPE death (default SIG_DFL active!) */
    signal(SIGPIPE, SIG_DFL);
    int sv[2];
    assert(socketpair(AF_UNIX, SOCK_STREAM, 0, sv) == 0);
    close(sv[1]);
    assert(scope_pc_stream_send_fd(sv[0], "PING", 4) == -EPIPE);
    close(sv[0]);

    /* 5. Pathname AF_UNIX framed send + >4096B chunked memfd + non-memfd rejection */
    int reg_fd = open(sock_path, O_RDONLY); /* fail or open /dev/null */
    if (reg_fd >= 0) close(reg_fd);
    int devnull = open("/dev/null", O_RDONLY);
    assert(devnull >= 0);
    assert(scope_pc_stream_send_memfd(sock_path, devnull) == -EINVAL);
    close(devnull);

    const char payload[] = "ACE3V_ADAPTER_FRAME";
    assert(scope_pc_stream_send(sock_path, payload, sizeof(payload) - 1) == 0);
    uint8_t big_payload[16384];
    for (size_t i = 0; i < sizeof(big_payload); i++)
        big_payload[i] = (uint8_t)(i * 31U + 7U);
    int mfd = scope_create_sealed_memfd("adapter-test", big_payload, sizeof(big_payload));
    assert(mfd >= 0);
    assert(scope_pc_stream_send_memfd(sock_path, mfd) == 0);
    close(mfd);

    /* 6. HWBP watch validation + synthetic PERF_RECORD_LOST & oversize record reporting */
    struct scope_hwbp_watch w;
    assert(scope_hwbp_arm64_watch_open(&w, getpid(), (enum hwbp_kind)99, 0x1000, 4, 1) == -EINVAL);
    assert(scope_hwbp_arm64_watch_open(&w, getpid(), HWBP_WRITE, 0x1000, 4,
                                       (SIZE_MAX / (size_t)page_sz) + 1U) == -EOVERFLOW);

    size_t syn_len = (size_t)(2 * page_sz);
    uint8_t *syn_map = mmap(NULL, syn_len, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    assert(syn_map != MAP_FAILED);
    memset(syn_map, 0, syn_len);
    int dummy_fd = open("/dev/null", O_RDONLY);
    assert(dummy_fd >= 0);
    memset(&w, 0, sizeof(w));
    w.fd = dummy_fd;
    w.mmap_base = syn_map;
    w.mmap_len = syn_len;
    w.page_size = (size_t)page_sz;
    w.data_size = (size_t)page_sz;
    w.reg_mask = 0;
    w.slot_kind = HWBP_WRITE;

    struct perf_event_mmap_page *meta = (struct perf_event_mmap_page *)syn_map;
    uint8_t *ring = syn_map + page_sz;
    size_t pos = 0;

    /* Record 1: PERF_RECORD_SAMPLE (hdr 8B + ip 8B + pid/tid 8B + time 8B + addr 8B = 40B) */
    struct perf_event_header h_sample = { PERF_RECORD_SAMPLE, 0, 40 };
    uint64_t s_ip = 0x401000ULL, s_ts = 123456ULL, s_addr = 0x7000ULL;
    uint32_t s_pid = 42, s_tid = 43;
    memcpy(ring + pos, &h_sample, 8);
    memcpy(ring + pos + 8, &s_ip, 8);
    memcpy(ring + pos + 16, &s_pid, 4);
    memcpy(ring + pos + 20, &s_tid, 4);
    memcpy(ring + pos + 24, &s_ts, 8);
    memcpy(ring + pos + 32, &s_addr, 8);
    pos += 40;

    /* Record 2: PERF_RECORD_LOST (hdr 8B + id 8B + lost 8B = 24B) */
    struct perf_event_header h_lost = { PERF_RECORD_LOST, 0, 24 };
    uint64_t lost_id = 1, lost_cnt = 5;
    memcpy(ring + pos, &h_lost, 8);
    memcpy(ring + pos + 8, &lost_id, 8);
    memcpy(ring + pos + 16, &lost_cnt, 8);
    pos += 24;

    /* Record 3: Oversize PERF_RECORD_SAMPLE (hdr.size = 600 > sizeof(rec_buf)) */
    struct perf_event_header h_over = { PERF_RECORD_SAMPLE, 0, 600 };
    memcpy(ring + pos, &h_over, 8);
    pos += 600;

    __atomic_store_n(&meta->data_head, (uint64_t)pos, __ATOMIC_RELEASE);

    struct scope_hwbp_sample samples[4];
    assert(scope_hwbp_arm64_watch_poll(&w, samples, 4) == 1);
    assert(samples[0].ip == s_ip && samples[0].addr == s_addr && samples[0].tid == 43);
    assert(scope_hwbp_arm64_watch_poll(&w, samples, 4) == -EOVERFLOW);
    assert(w.lost_events == 5);
    assert(scope_hwbp_arm64_watch_poll(&w, samples, 4) == -EMSGSIZE);
    assert(w.oversize_events == 1);
    assert(scope_hwbp_arm64_watch_poll(&w, samples, 4) == 0);
    scope_hwbp_arm64_watch_close(&w);

    printf("SCOPE_ADAPTER_HARNESS_PASS\n");
    return 0;
}
''')
        cls.bin = cls.d / 'adapter-test'
        subprocess.run([
            'cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
            '-DACE3V_SCOPE_TEST_MOCK',
            '-I', str(ADAPTER_DIR),
            '-I', str(ROOT / 'tools/ace3v-hwbp-pool'),
            str(ADAPTER_DIR / 'ace3v_scope_adapter.c'),
            str(HWBP_SRC),
            str(cls.harness_c),
            '-o', str(cls.bin),
        ], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_adapter_cloak_batch_read_and_unix_stream(self):
        sock_path = self.d / 'hidden.sock'
        received = []
        ready = threading.Event()

        def server():
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as srv:
                srv.bind(str(sock_path))
                srv.listen(4)
                srv.settimeout(5.0)
                ready.set()
                for _ in range(2):
                    conn, _ = srv.accept()
                    with conn:
                        hdr = conn.recv(4)
                        length, = struct.unpack('!I', hdr)
                        data = bytearray()
                        while len(data) < length:
                            chunk = conn.recv(length - len(data))
                            if not chunk:
                                break
                            data.extend(chunk)
                        received.append(bytes(data))

        t = threading.Thread(target=server, daemon=True)
        t.start()
        self.assertTrue(ready.wait(timeout=2.0))
        r = subprocess.run([str(self.bin), str(sock_path), str(self.long_mod)],
                           capture_output=True, text=True, timeout=10)
        t.join(timeout=5.0)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('SCOPE_ADAPTER_HARNESS_PASS', r.stdout)
        expected_big = bytes((i * 31 + 7) & 0xFF for i in range(16384))
        self.assertEqual(received, [b'ACE3V_ADAPTER_FRAME', expected_big])

    def test_step_pc_removed_and_no_64k_stack_buf(self):
        hdr = (ADAPTER_DIR / 'ace3v_scope_adapter.h').read_text()
        src = (ADAPTER_DIR / 'ace3v_scope_adapter.c').read_text()
        smoke = (ADAPTER_DIR / 'smoke_android.c').read_text()
        self.assertNotIn('scope_hwbp_arm64_step_pc', hdr)
        self.assertNotIn('scope_hwbp_arm64_step_pc', src)
        self.assertNotIn('buf[ACE3V_SCOPE_FRAME_LIMIT]', src)
        self.assertIn('MSG_NOSIGNAL', src)
        self.assertLess(hdr.index('#include <signal.h>'), hdr.index('#include "hwbp_pool.h"'))
        for tok in (
            'ACE3V_SCOPE_CMD_READ_MEM = 11',
            'ACE3V_SCOPE_CMD_FIND_MODULE = 12',
            'scope_kernel_batch_read',
            'scope_kernel_find_module',
            'scope_kernel_batch_read_or_fallback',
            'scope_kernel_find_module_or_fallback',
        ):
            self.assertIn(tok, hdr)
        self.assertIn('ACE3V_SCOPE_CMD_READ_MEM', src)
        self.assertIn('ACE3V_SCOPE_CMD_FIND_MODULE', src)
        self.assertIn('scope_kernel_batch_read_or_fallback', smoke)
        self.assertIn('scope_kernel_find_module_or_fallback', smoke)

        standalone_c = self.d / 'standalone_hdr.c'
        standalone_o = self.d / 'standalone_hdr.o'
        standalone_c.write_text('#include "ace3v_scope_adapter.h"\nint dummy_fn(void) { return ACE3V_SCOPE_CMD_READ_MEM; }\n')
        subprocess.run([
            'cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
            '-I', str(ADAPTER_DIR),
            '-I', str(ROOT / 'tools/ace3v-hwbp-pool'),
            '-c', str(standalone_c), '-o', str(standalone_o),
        ], check=True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
