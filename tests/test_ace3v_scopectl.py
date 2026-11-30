#!/usr/bin/env python3
"""Host unit/mock tests for tools/ace3v-scopectl/ace3v-scopectl.c."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'tools/ace3v-scopectl/ace3v-scopectl.c'


class ScopectlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (ROOT / 'artifacts').mkdir(exist_ok=True)
        cls.tmp = tempfile.TemporaryDirectory(dir=ROOT / 'artifacts', prefix='scopectl-test-')
        cls.d = Path(cls.tmp.name)
        cls.mock_c = cls.d / 'mock_prctl.c'
        cls.mock_c.write_text(r'''
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

struct ace3v_scope_status {
    uint32_t version;
    uint32_t pid_count;
    uint32_t uid_count;
    uint32_t port_count;
    uint32_t mm_count;
    uint32_t session_count;
};

int prctl(int option, unsigned long arg2, unsigned long arg3,
          unsigned long arg4, unsigned long arg5)
{
    const char *log_path = getenv("ACE3V_MOCK_LOG");
    const char *fail_errno = getenv("ACE3V_MOCK_ERRNO");
    if (log_path) {
        FILE *f = fopen(log_path, "a");
        if (f) {
            fprintf(f, "0x%x %lu %lu %lu %lu\n", option, arg2, arg3, arg4, arg5);
            fclose(f);
        }
    }
    if (fail_errno) {
        errno = atoi(fail_errno);
        return -1;
    }
    if (arg2 == 9 && arg3 != 0) {
        struct ace3v_scope_status *st = (struct ace3v_scope_status *)(uintptr_t)arg3;
        st->version = 1;
        st->pid_count = 2;
        st->uid_count = 3;
        st->port_count = 4;
        st->mm_count = 5;
        st->session_count = 2;
    }
    return 0;
}
''')
        cls.bin = cls.d / 'ace3v-scopectl-test'
        subprocess.run([
            'cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
            '-DACE3V_SCOPE_TEST_MOCK',
            str(SRC), str(cls.mock_c), '-o', str(cls.bin)
        ], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_ctl(self, *args, env_extra=None):
        env = os.environ.copy()
        log_file = self.d / 'prctl.log'
        if log_file.exists():
            log_file.unlink()
        env['ACE3V_MOCK_LOG'] = str(log_file)
        if env_extra:
            env.update(env_extra)
        r = subprocess.run([str(self.bin), *args], capture_output=True, text=True, env=env, timeout=10)
        logged = log_file.read_text().strip() if log_file.exists() else ''
        return r, logged

    def test_all_commands_dispatch_expected_prctl(self):
        cases = [
            (('add-pid', '1234'), '0x41434533 1 1234 0 0'),
            (('del-pid', '1234'), '0x41434533 2 1234 0 0'),
            (('add-uid', '10123'), '0x41434533 3 10123 0 0'),
            (('del-uid', '10123'), '0x41434533 4 10123 0 0'),
            (('add-port', '8443'), '0x41434533 5 8443 0 0'),
            (('del-port', '8443'), '0x41434533 6 8443 0 0'),
            (('add-target', '4321'), '0x41434533 7 4321 0 0'),
            (('del-target', '4321'), '0x41434533 8 4321 0 0'),
            (('reset',), '0x41434533 10 0 0 0'),
        ]
        for args, expected in cases:
            r, logged = self.run_ctl(*args)
            self.assertEqual(r.returncode, 0, f'{args}: {r.stderr}')
            self.assertEqual(logged, expected)

    def test_status_prints_json_counts(self):
        r, logged = self.run_ctl('status')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(logged.startswith('0x41434533 9 '))
        data = json.loads(r.stdout)
        self.assertEqual(data, {
            'version': 1,
            'pid_count': 2,
            'uid_count': 3,
            'port_count': 4,
            'mm_count': 5,
            'session_count': 2,
        })

    def test_invalid_arguments_and_kernel_error_rejected(self):
        for bad in [(), ('unknown',), ('add-pid',), ('add-pid', '0'), ('add-pid', '-5'),
                    ('add-port', '0'), ('add-port', '65536'), ('add-uid', 'abc'), ('status', 'extra')]:
            r, logged = self.run_ctl(*bad)
            self.assertNotEqual(r.returncode, 0, f'expected failure for {bad}')
            self.assertEqual(logged, '')
        r, _ = self.run_ctl('add-pid', '42', env_extra={'ACE3V_MOCK_ERRNO': '1'})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('Operation not permitted', r.stderr)


if __name__ == '__main__':
    unittest.main(verbosity=2)
