#!/usr/bin/env python3
"""Native launcher/probe tests; host results never count as Android runtime proof."""
import errno
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parent.parent


class NativeTools(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (ROOT / 'artifacts').mkdir(exist_ok=True)
        cls.tmp = tempfile.TemporaryDirectory(dir=ROOT / 'artifacts', prefix='native-tools-')
        cls.d = Path(cls.tmp.name)
        cls.mode = os.environ.get('NAMESPACE_SMOKE_MODE', 'userns')
        uid = os.getuid() if cls.mode == 'sudo' else 0
        for source, name, flags in [('tools/ace3v-isolation/isolate.c', 'ace3v-isolate-test',
                                     ['-DACE3V_HOST_TEST', '-DACE3V_TEST_UID=' + str(uid)]),
                                    ('tools/ace3v-env-probe/probe.c', 'env-probe', [])]:
            subprocess.run(['cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', *flags,
                            str(ROOT / source), '-lz', '-o', str(cls.d / name)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_cmd(self, *args, **kw):
        return subprocess.run(args, cwd=ROOT, capture_output=True, text=True, timeout=30, **kw)

    def native_cmd(self, *args):
        prefix = ['sudo', '-n'] if self.mode == 'sudo' else ['unshare', '--user', '--map-root-user']
        return prefix + [str(self.d / 'ace3v-isolate-test'), '--host-smoke', *args]

    def test_static_builder_pins_bionic_and_api(self):
        s = (ROOT / 'scripts/build_ace3v_android_tools.sh').read_text()
        for token in ('27\\.3\\.13750724', 'aarch64-linux-android30-clang', '-static', 'INTERP|NEEDED', '-Werror'):
            self.assertIn(token, s)
        # Optional local/CI cross-built binaries are inspected by the build script.
        self.assertNotIn('aarch64-linux-gnu-gcc', s)

    def test_native_release_preflight_and_invalid_cli(self):
        binary = str(self.d / 'ace3v-isolate-test')
        for release in ['6.1.118-android14-11-o-g8c2b4f1a9d3e', '6.1.118-android14-11-o-custom']:
            self.assertEqual(self.run_cmd(binary, '--check-release', release).returncode, 0)
        for release in ['6.1.118-android14-11-o-', '6.6.1-android15-0', '5.15.1-android13-0']:
            self.assertEqual(self.run_cmd(binary, '--check-release', release).returncode, 1)
        self.assertEqual(self.run_cmd(binary).returncode, 1)

    def test_native_namespaces_sealed_snapshot_fd_and_cleanup(self):
        snapshot = self.d / 'snapshot'; snapshot.write_text('cooperative offline snapshot\n'); snapshot.chmod(0o600)
        # sudo-mode source owner must match the actual root setup owner.
        if self.mode == 'sudo':
            subprocess.run(['sudo', '-n', 'chown', '0:0', str(snapshot)], check=True)
        old = {n: os.readlink('/proc/self/ns/' + n) for n in ('pid', 'net', 'mnt', 'cgroup', 'ipc', 'uts')}
        with socket.socket() as host:
            host.bind(('127.0.0.1', 0)); host.listen(1)
            result = self.run_cmd(*self.native_cmd('--snapshot', str(snapshot), '--', sys.executable,
                                   str(ROOT / 'tests/fixtures/native_namespace_smoke.py'), json.dumps(old),
                                   str(host.getsockname()[1])), pass_fds=(host.fileno(),), stdin=subprocess.DEVNULL)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('NATIVE_NAMESPACE_SMOKE_PASS', result.stdout)
        self.assertEqual(old, {n: os.readlink('/proc/self/ns/' + n) for n in old})
        self.assertFalse(Path('/tmp/native-cleanup-proof').exists())
        print(result.stdout, end='')

    def test_snapshot_symlink_writable_and_oversize_rejected(self):
        snapshot = self.d / 'bad'; snapshot.write_text('x'); snapshot.chmod(0o666)
        r = self.run_cmd(*self.native_cmd('--snapshot', str(snapshot), '--', '/bin/true'))
        self.assertEqual(r.returncode, 1); self.assertIn('snapshot owner/type/mode', r.stderr)
        link = self.d / 'link'; link.symlink_to(snapshot)
        r = self.run_cmd(*self.native_cmd('--snapshot', str(link), '--', '/bin/true'))
        self.assertEqual(r.returncode, 1)
        snapshot.chmod(0o600)
        with snapshot.open('wb') as f: f.truncate(8 * 1024 * 1024 + 1)
        if self.mode == 'sudo': subprocess.run(['sudo', '-n', 'chown', '0:0', str(snapshot)], check=True)
        r = self.run_cmd(*self.native_cmd('--snapshot', str(snapshot), '--', '/bin/true'))
        self.assertEqual(r.returncode, 1); self.assertIn('snapshot size', r.stderr)

    def test_host_network_stdout_socket_rejected(self):
        with socket.socket() as sock:
            cmd = self.native_cmd('--', '/bin/true')
            r = subprocess.run(cmd, cwd=ROOT, stdout=sock, stderr=subprocess.PIPE, text=True, timeout=20)
        self.assertEqual(r.returncode, 1); self.assertIn('stdout/stderr', r.stderr)

    def test_supervisor_termination_cleans_namespace(self):
        old = self.d / 'supervisor.out'
        cmd = self.native_cmd('--', '/bin/sleep', '300')
        with old.open('w') as log:
            p = subprocess.Popen(cmd, cwd=ROOT, stdout=log, stderr=log, start_new_session=True)
            try:
                for _ in range(100):
                    if 'ISOLATION_NAMESPACES' in old.read_text(): break
                    if p.poll() is not None: break
                    time.sleep(.05)
                self.assertIn('ISOLATION_NAMESPACES', old.read_text())
                os.killpg(p.pid, signal.SIGTERM)
                p.wait(timeout=10)
            finally:
                if p.poll() is None: os.killpg(p.pid, signal.SIGKILL); p.wait()
        self.assertNotEqual(p.returncode, 0)

    def test_self_probe_json_and_no_external_target(self):
        binary = str(self.d / 'env-probe'); r = self.run_cmd(binary)
        self.assertEqual(r.returncode, 0, r.stderr); d = json.loads(r.stdout)
        self.assertEqual(d['scope'], 'self-thread-only')
        self.assertEqual(d['hardware_scope'], 'CURRENT_EXECUTION_ONLY')
        self.assertTrue(d['memfd']['sealed']); self.assertTrue(d['memfd']['negative_write_denied'])
        for k in ('brp', 'wrp'):
            self.assertIn(d[k]['status'], ('ENOSPC', 'DENIED_OR_ERROR', 'TRIAL_CAP_REACHED'))
            self.assertTrue(0 <= d[k]['admitted'] <= 64)
            if d[k]['status'] == 'ENOSPC': self.assertEqual(d[k]['errno'], errno.ENOSPC)
        old = os.sched_getaffinity(0)
        r = self.run_cmd(binary, '--cpu', str(min(old)))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)['affinity'], [min(old)])
        self.assertEqual(os.sched_getaffinity(0), old)
        for args in [('--pid', '1'), ('--address', '0x1'), ('--cpu', '-1')]:
            self.assertEqual(self.run_cmd(binary, *args).returncode, 2)

    def test_two_cil_profiles_and_negative_controls(self):
        compiler = os.environ.get('SECILC_BIN') or shutil.which('secilc')
        self.assertTrue(compiler)
        base = ROOT / 'policy/ace3v-namespace'
        args = [compiler, '-m', '-M', 'true', '-c', '33', '-o', str(self.d/'p'), '-f', str(self.d/'fc'),
                str(ROOT/'tests/fixtures/namespace-platform.cil'), str(base/'ace3v_diag.cil'),
                str(base/'ace3v_diag_offline.cil'), str(base/'ace3v_diag_self_probe.cil')]
        r = self.run_cmd(*args); self.assertEqual(r.returncode, 0, r.stderr)
        for rule in ['(allow ace3v_diag self (perf_event (open)))',
                     '(allow ace3v_diag self (tcp_socket (create)))',
                     '(allow ace3v_self_probe self (perf_event (kernel)))',
                     '(allow ace3v_self_probe self (capability (sys_ptrace)))',
                     '(allow ace3v_self_probe init (process (ptrace)))',
                     '(allow ace3v_self_probe init (perf_event (open)))',
                     '(allow ace3v_self_probe self (capability2 (perfmon)))']:
            bad = self.d/'bad.cil'; bad.write_text(rule+'\n')
            r = self.run_cmd(*args,str(bad)); self.assertNotEqual(r.returncode, 0, rule)
            self.assertIn('neverallow',r.stderr.lower())
        for f in base.glob('*.cil'):
            active = '\n'.join(l for l in f.read_text().splitlines() if not l.startswith(';'))
            for forbidden in ('dontaudit', 'typepermissive', 'dyntransition'):
                self.assertNotIn(forbidden, active)


if __name__ == '__main__':
    unittest.main(verbosity=2)
