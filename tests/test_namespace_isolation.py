#!/usr/bin/env python3
"""Host fixtures, real namespace smoke, C helper and CIL compiler controls."""
import json
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
from verify_namespace_isolation import FLAGS, validate  # noqa: E402


class NamespaceIsolation(unittest.TestCase):
    def setUp(self):
        (ROOT / 'artifacts').mkdir(exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(prefix='namespace-test-', dir=ROOT / 'artifacts')
        self.addCleanup(self.tmp.cleanup)
        self.d = pathlib.Path(self.tmp.name)
        self.profile = ROOT / 'profiles/isolation/ace3v-namespace.json'
        self.good = self.d / 'config'
        self.good.write_text(''.join('CONFIG_' + flag + '=y\n' for flag in FLAGS))

    def command(self, *args, **kwargs):
        return subprocess.run(args, capture_output=True, text=True, cwd=ROOT, timeout=45, **kwargs)

    def test_profile_is_userspace_only_and_original_profile_pinned(self):
        result = validate(self.profile, self.good)
        self.assertEqual(result['config_gate'], 'PASS')
        self.assertFalse(result['kernel_modified'])
        p = json.loads(self.profile.read_text())
        golden = json.loads((ROOT / p['kernel_profile']).read_text())
        self.assertEqual(golden['oplus']['protected_remaining'], 330)
        self.assertEqual(golden['oplus']['allowlist'], {'rfkill': 15, 'tipc': 4})
        for file in (ROOT / 'profiles').rglob('*.yaml'):
            self.assertNotIn('CUSTOM_TOOL_CLOAK', file.read_text())

    def test_config_negative_all_required_flags_and_duplicates(self):
        scripts = ('launch-ace3v-isolated.sh', 'verify-ace3v-cloak-runtime.sh')
        for script in scripts:
            result = self.command('sh', str(ROOT / 'scripts' / script), '--check-config', str(self.good))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, 'ISOLATION_CONFIG_PASS\n')
        good = self.good.read_text()
        for flag in FLAGS:
            self.good.write_text(good.replace('CONFIG_' + flag + '=y', '# CONFIG_' + flag + ' is not set'))
            self.assertEqual(validate(self.profile, self.good)['missing'], ['CONFIG_' + flag])
            for script in scripts:
                result = self.command('sh', str(ROOT / 'scripts' / script), '--check-config', str(self.good))
                self.assertEqual(result.returncode, 1)
                self.assertIn('CONFIG_' + flag, result.stderr)
        self.good.write_text(good + 'CONFIG_PID_NS=y\n')
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            validate(self.profile, self.good)
        for script in scripts:
            self.assertEqual(self.command('sh', str(ROOT / 'scripts' / script), '--check-config', str(self.good)).returncode, 1)

    def test_modified_base_profile_rejected(self):
        p = json.loads(self.profile.read_text())
        p['kernel_profile_sha256'] = '0' * 64
        bad = self.d / 'bad.json'; bad.write_text(json.dumps(p))
        with self.assertRaisesRegex(ValueError, 'hash changed'):
            validate(bad, self.good)

    def test_production_launcher_fail_closed_contract(self):
        s = (ROOT / 'scripts/launch-ace3v-isolated.sh').read_text()
        native = (ROOT / 'tools/ace3v-isolation/isolate.c').read_text()
        for token in ('CLONE_NEWNS', 'CLONE_NEWNET', 'CLONE_NEWPID', 'CLONE_NEWCGROUP',
                      'CLONE_NEWUTS', 'CLONE_NEWIPC', 'MS_PRIVATE', 'MS_RDONLY', 'MS_NOSUID',
                      'MS_NODEV', 'MS_NOEXEC', 'PR_SET_NO_NEW_PRIVS', 'PR_CAPBSET_DROP',
                      'PR_CAP_AMBIENT_CLEAR_ALL', 'setgroups(0, NULL)', 'SYS_capset',
                      'ace3v_diag_launcher:s0', 'SYS_close_range', 'F_SEAL_WRITE'):
            self.assertIn(token, native)
        self.assertIn('exec "$TOOLS/ace3v-isolate"', s)
        for forbidden in ('nsenter', 'setenforce', 'supolicy', 'magiskpolicy', 'setns', 'iptables'):
            self.assertNotIn(forbidden, '\n'.join(l for l in s.splitlines() if not l.startswith('#')))
        self.assertNotEqual(self.command('sh', 'scripts/launch-ace3v-isolated.sh').returncode, 0)

    def test_policy_does_not_suppress_audit_or_grant_payload_caps(self):
        s = (ROOT / 'policy/ace3v-namespace/ace3v_diag.cil').read_text()
        active = '\n'.join(l for l in s.splitlines() if not l.lstrip().startswith(';'))
        for forbidden in ('dontaudit', 'typepermissive', 'dyntransition'):
            self.assertNotIn(forbidden, active)
        self.assertNotRegex(active, r'\(allow ace3v_diag .*\(capability')
        self.assertNotRegex(active, r'\(allow .*untrusted_app')
        self.assertIn('(neverallow ace3v_diag domain (process (ptrace)))', active)
        self.assertIn('(process2 (nnp_transition))', active)

    def test_cil_compile_and_negative_neverallow(self):
        compiler = os.environ.get('SECILC_BIN') or shutil.which('secilc')
        self.assertTrue(compiler, 'secilc is mandatory for this suite')
        policy = ROOT / 'policy/ace3v-namespace/ace3v_diag.cil'
        fixture = ROOT / 'tests/fixtures/namespace-platform.cil'
        args = [compiler, '-m', '-M', 'true', '-c', '33', '-o', str(self.d / 'policy'),
                '-f', str(self.d / 'file_contexts'), str(fixture), str(policy)]
        result = self.command(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        malicious = self.d / 'bad.cil'
        malicious.write_text('(allow ace3v_diag self (capability (sys_admin)))\n')
        result = self.command(*args, str(malicious))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('neverallow', result.stderr.lower())

    def test_close_fds_compiles_and_closes_inherited_fd(self):
        binary = self.d / 'close-fds'
        result = self.command('cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                              'tools/ace3v-isolation/close_fds.c', '-o', str(binary))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.command(str(binary), 'relative').returncode, 2)
        with (self.d / 'secret').open('w') as stream:
            code = ('import os,sys\nfd=int(sys.argv[1])\ntry:\n os.fstat(fd)\n'
                    'except OSError:\n print("FD_CLOSED")\nelse:\n raise SystemExit(1)\n')
            result = self.command(str(binary), sys.executable, '-c', code, str(stream.fileno()), pass_fds=(stream.fileno(),))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, 'FD_CLOSED\n')

    def test_real_host_namespace_smoke(self):
        old = [os.readlink('/proc/self/ns/' + n) for n in ('pid', 'net', 'mnt')]
        mode = os.environ.get('NAMESPACE_SMOKE_MODE', 'userns')
        self.assertIn(mode, ('userns', 'sudo'))
        command = ['unshare']
        if mode == 'userns':
            command += ['--user', '--map-root-user']
        else:
            command = ['sudo', '-n'] + command
        command += ['--mount', '--net', '--pid', '--fork', '--kill-child=SIGKILL',
                    '--propagation', 'private', '--mount-proc', '--',
                    'setpriv']
        # After sudo, UID 0 without DAC capabilities cannot traverse runner-owned
        # mode-0700 workspaces. Drop to the original checkout owner, not world-writable
        # permissions or retained root capabilities. userns mode maps that owner to 0.
        if mode == 'sudo':
            command += [f'--reuid={os.getuid()}', f'--regid={os.getgid()}', '--clear-groups']
        command += ['--bounding-set=-all', '--inh-caps=-all', '--ambient-caps=-all', '--no-new-privs',
                    sys.executable, str(ROOT / 'tests/fixtures/namespace_smoke.py')]
        with socket.socket() as host:
            host.bind(('127.0.0.1', 0)); host.listen(1)
            result = self.command(*command, *old, str(host.getsockname()[1]),
                                  str(os.getuid() if mode == 'sudo' else 0), stdin=subprocess.DEVNULL)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('HOST_NAMESPACE_SMOKE_PASS', result.stdout)
        self.assertEqual(old, [os.readlink('/proc/self/ns/' + n) for n in ('pid', 'net', 'mnt')])
        print(result.stdout, end='')

    def test_smaps_and_audit_are_only_read(self):
        text = (ROOT / 'scripts/verify-ace3v-cloak-runtime.sh').read_text()
        self.assertNotRegex(text, r'>\s*/(proc|sys|dev)')
        self.assertIn('AUDIT_RUNTIME_DELIVERY=UNVERIFIED', text)
        self.assertIn('Private_Dirty', text)
        self.assertNotIn('Private_Dirty == 0', text)

    def test_runtime_accounting_and_capability_negative_fixtures(self):
        text = (ROOT / 'scripts/verify-ace3v-cloak-runtime.sh').read_text()
        programs = dict((path, code) for code, path in re.findall(
            r'"\$BB" awk \'([^\']*)\' (/proc/self/(?:status|smaps))', text, re.S))
        self.assertEqual(set(programs), {'/proc/self/status', '/proc/self/smaps'})
        caps = ''.join(name + ':\t0000000000000000\n' for name in
                       ('CapInh', 'CapPrm', 'CapEff', 'CapBnd', 'CapAmb')) + 'NoNewPrivs:\t1\n'
        smaps = ('1000-2000 r-xp 00000000 00:00 0 [uprobes]\nRss: 20 kB\n'
                 'Shared_Clean: 0 kB\nShared_Dirty: 0 kB\nPrivate_Clean: 4 kB\n'
                 'Private_Dirty: 16 kB\nAnonymous: 16 kB\n')
        for path, positive, negative in [
                ('/proc/self/status', caps, caps.replace('NoNewPrivs:\t1', 'NoNewPrivs:\t0')),
                ('/proc/self/smaps', smaps, smaps.replace('Rss: 20', 'Rss: 19'))]:
            self.assertEqual(self.command('awk', programs[path], input=positive).returncode, 0)
            self.assertEqual(self.command('awk', programs[path], input=negative).returncode, 1)
            self.assertEqual(self.command('awk', programs[path], input='').returncode, 1)
        self.assertEqual(self.command('awk', programs['/proc/self/status'],
                                     input=caps.replace('CapEff:\t0000000000000000', 'CapEff:\t0000000000000001')).returncode, 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
