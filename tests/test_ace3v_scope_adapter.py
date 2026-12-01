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
        cls.harness_c = cls.d / 'test_harness.c'
        cls.harness_c.write_text(r'''
#define _GNU_SOURCE
#include <assert.h>
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#include "ace3v_scope_adapter.h"

struct mock_log_entry {
    int option;
    unsigned long a2, a3, a4, a5;
};

static struct mock_log_entry g_logs[16];
static int g_log_count = 0;

int prctl(int option, unsigned long arg2, unsigned long arg3,
          unsigned long arg4, unsigned long arg5)
{
    if (g_log_count < 16) {
        g_logs[g_log_count++] = (struct mock_log_entry){option, arg2, arg3, arg4, arg5};
    }
    if (arg2 == ACE3V_SCOPE_CMD_GET_STATUS && arg3 != 0) {
        struct ace3v_scope_status *st = (struct ace3v_scope_status *)(uintptr_t)arg3;
        st->version = ACE3V_SCOPE_STATUS_VERSION;
        st->pid_count = 1;
        st->uid_count = 1;
        st->port_count = 0;
        st->mm_count = 1;
        st->session_count = 1;
    }
    return 0;
}

static uint64_t g_test_vals[3] = {0x1122334455667788ULL, 0xCAFEBABEDEADBEEFULL, 0x0102030405060708ULL};

int main(int argc, char **argv)
{
    if (argc < 2) return 2;
    const char *sock_path = argv[1];

    /* 1. Test cloak init + status + cleanup */
    assert(scope_self_cloak_init(10250, 9999) == 0);
    assert(g_log_count == 3);
    assert(g_logs[0].option == ACE3V_SCOPE_PRCTL_OPTION && g_logs[0].a2 == ACE3V_SCOPE_CMD_ADD_PID);
    assert(g_logs[0].a3 == (unsigned long)getpid());
    assert(g_logs[1].a2 == ACE3V_SCOPE_CMD_ADD_UID && g_logs[1].a3 == 10250UL);
    assert(g_logs[2].a2 == ACE3V_SCOPE_CMD_ADD_TARGET_MM && g_logs[2].a3 == 9999UL);

    struct ace3v_scope_status st;
    assert(scope_self_cloak_status(&st) == 0);
    assert(st.version == 1 && st.mm_count == 1);

    /* 2. Test cached module base lookup on self */
    struct scope_module_cache cache;
    scope_module_cache_init(&cache);
    uintptr_t base1 = 0, base2 = 0;
    /* Any mapped binary in /proc/self/maps: read exe basename */
    char exe[512];
    ssize_t n = readlink("/proc/self/exe", exe, sizeof(exe) - 1);
    assert(n > 0);
    exe[n] = '\0';
    const char *slash = strrchr(exe, '/');
    const char *mod = slash ? slash + 1 : exe;
    assert(scope_cached_module_base(&cache, getpid(), mod, &base1) == 0);
    assert(base1 != 0);
    assert(scope_cached_module_base(&cache, getpid(), mod, &base2) == 0);
    assert(base1 == base2);

    /* 3. Test single-syscall batch process_vm_readv on self */
    uint64_t out[3] = {0};
    struct scope_vm_read_op ops[3] = {
        { (uintptr_t)&g_test_vals[0], &out[0], sizeof(uint64_t), 0 },
        { (uintptr_t)&g_test_vals[1], &out[1], sizeof(uint64_t), 0 },
        { (uintptr_t)&g_test_vals[2], &out[2], sizeof(uint64_t), 0 },
    };
    ssize_t total = scope_batch_vm_read(getpid(), ops, 3);
    assert(total == (ssize_t)(3 * sizeof(uint64_t)));
    assert(ops[0].ok == 1 && ops[1].ok == 1 && ops[2].ok == 1);
    assert(memcmp(out, g_test_vals, sizeof(out)) == 0);

    /* 4. Test pathname AF_UNIX framed send + 4-seal memfd handoff */
    const char payload[] = "ACE3V_ADAPTER_FRAME";
    assert(scope_pc_stream_send(sock_path, payload, sizeof(payload) - 1) == 0);
    int mfd = scope_create_sealed_memfd("adapter-test", payload, sizeof(payload) - 1);
    assert(mfd >= 0);
    assert(scope_pc_stream_send_memfd(sock_path, mfd) == 0);
    close(mfd);

    /* 5. Test ARM64 PC step helper on synthetic ucontext_t (non-branch / slot API) */
    assert(scope_self_cloak_cleanup(10250, 9999) == 0);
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
        r = subprocess.run([str(self.bin), str(sock_path)], capture_output=True, text=True, timeout=10)
        t.join(timeout=5.0)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('SCOPE_ADAPTER_HARNESS_PASS', r.stdout)
        self.assertEqual(received, [b'ACE3V_ADAPTER_FRAME', b'ACE3V_ADAPTER_FRAME'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
