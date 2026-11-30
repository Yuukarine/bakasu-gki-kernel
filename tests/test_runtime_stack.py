#!/usr/bin/env python3
"""Host self-only execution and mock-ADB transport tests. Never touches a phone."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('bridge', ROOT / 'tools/ace3v-runtime-stack/bridge.py')
bridge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)


class RuntimeStack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (ROOT / 'artifacts').mkdir(exist_ok=True)
        cls.temp = tempfile.TemporaryDirectory(dir=ROOT / 'artifacts', prefix='runtime-test-')
        cls.dir = Path(cls.temp.name)
        cls.binary = cls.dir / 'snapshot'
        cls.name = 'ace3v-test-' + str(os.getpid())
        subprocess.run(['cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                        '-DACE3V_SOCKET_NAME="' + cls.name + '"',
                        str(ROOT / 'tools/ace3v-runtime-stack/snapshot.c'), '-o', str(cls.binary)], check=True)
        result = subprocess.run([str(cls.binary), '--snapshot'], text=True, capture_output=True, check=True)
        cls.sample = json.loads(result.stdout)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_self_snapshot_and_honest_counters(self):
        value = bridge.validate(self.sample)
        self.assertEqual(value['uid'], os.getuid())
        self.assertEqual(value['page_size'], os.sysconf('SC_PAGESIZE'))
        self.assertEqual(value['audit_delivery'], 'UNVERIFIED')
        self.assertEqual(value['network_functionality'], 'UNVERIFIED')
        for name in ('pid', 'net', 'mnt'):
            self.assertEqual(value['namespaces'][name]['value'], os.readlink('/proc/self/ns/' + name))

    def test_no_foreign_pid_address_payload_api(self):
        for args in ([], ['--pid', '1'], ['--address', '0x1'], ['--payload', '/bin/true']):
            self.assertEqual(subprocess.run([str(self.binary), *args], capture_output=True).returncode, 2)

    def start(self):
        process = subprocess.Popen([str(self.binary), '--once'], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertIn(b'DIAGNOSTIC_LISTENING', process.stderr.readline())
        return process

    def test_real_unix_abstract_and_cleanup(self):
        p = self.start()
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                client.settimeout(5)
                client.connect('\0' + self.name)
                raw = bytearray()
                while True:
                    chunk = client.recv(4096)
                    if not chunk:
                        break
                    raw.extend(chunk)
            value = bridge.decode(bytes(raw))
            self.assertEqual(value['transport'], 'unix-abstract')
            self.assertEqual(value['pid'], p.pid)
            stdout, stderr = p.communicate(timeout=5)
            self.assertEqual(p.returncode, 0, stderr)
            self.assertEqual(stdout, b'')
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                with self.assertRaises(OSError):
                    client.connect('\0' + self.name)
        finally:
            if p.poll() is None:
                p.kill()
                p.communicate()

    def test_termination_removes_abstract_socket(self):
        p = self.start()
        p.send_signal(signal.SIGTERM)
        p.communicate(timeout=5)
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            with self.assertRaises(OSError):
                client.connect('\0' + self.name)

    def test_fail_closed_claims_and_bad_smaps(self):
        for path, replacement in [(('audit_delivery',), 'PASS'),
                                  (('scope',), 'target-process'),
                                  (('self_maps', 'uprobes_present'), True),
                                  (('memfd', 'negative_write_denied'), False),
                                  (('smaps', 'values', 'Rss'), -1)]:
            data = copy.deepcopy(self.sample)
            entry = data
            for k in path[:-1]:
                entry = entry[k]
            entry[path[-1]] = replacement
            with self.assertRaises(ValueError):
                bridge.validate(data)
        data = copy.deepcopy(self.sample)
        data['smaps']['values']['Rss'] += 1
        with self.assertRaises(ValueError):
            bridge.validate(data)

    def test_duplicate_oversize_unknown_keys_rejected(self):
        for value in (b'{"schema":1,"schema":1}', b'x' * (bridge.LIMIT + 1)):
            with self.assertRaises(ValueError):
                bridge.decode(value)
        data = copy.deepcopy(self.sample)
        data['target_pid'] = 1
        with self.assertRaises(ValueError):
            bridge.validate(data)

    def test_loopback_positive_and_public_bind_negative(self):
        for address in ('127.0.0.1', '[::1]'):
            bridge.check_loopback(f'LISTEN 0 4 {address}:28761 0.0.0.0:*', 28761)
        for address in ('0.0.0.0', '*', '[::]', '192.0.2.1'):
            with self.assertRaises(RuntimeError):
                bridge.check_loopback(f'LISTEN 0 4 {address}:28761 0.0.0.0:*', 28761)
        with self.assertRaises(RuntimeError):
            bridge.check_loopback('', 28761)

    def mocked_fetch(self, public=False, corrupt=False, fail_create=False):
        calls = []
        data = copy.deepcopy(self.sample)
        data['transport'] = 'unix-abstract'
        connection = mock.MagicMock()
        connection.__enter__.return_value = connection
        connection.recv.side_effect = [b'not JSON' if corrupt else json.dumps(data).encode(), b'']

        def command(args):
            calls.append(args)
            if '--no-rebind' in args and fail_create:
                raise RuntimeError('existing forward')
            if '--list' in args:
                return 'TESTSERIAL tcp:28761 localabstract:' + bridge.NAME + '\n'
            if args[0] == 'ss':
                return 'LISTEN 0 4 ' + ('0.0.0.0' if public else '127.0.0.1') + ':28761 0.0.0.0:*\n'
            return ''
        return calls, data, mock.patch.object(bridge, 'command', side_effect=command), mock.patch.object(bridge.socket, 'create_connection', return_value=connection)

    def test_mock_transport_success_removes_only_its_forward(self):
        calls, expected, cmd, sock = self.mocked_fetch()
        with cmd, sock:
            self.assertEqual(bridge.fetch('TESTSERIAL', 28761), expected)
        self.assertEqual(calls[-1], ['adb', '-s', 'TESTSERIAL', 'forward', '--remove', 'tcp:28761'])
        self.assertIn('--no-rebind', calls[0])
        self.assertFalse(any('--remove-all' in call or 'shell' in call for call in calls))

    def test_transport_public_or_corrupt_still_cleans_forward(self):
        for kwargs in ({'public': True}, {'corrupt': True}):
            calls, _, cmd, sock = self.mocked_fetch(**kwargs)
            with cmd, sock, self.assertRaises((RuntimeError, ValueError)):
                bridge.fetch('TESTSERIAL', 28761)
            self.assertIn('--remove', calls[-1])

    def test_existing_forward_not_removed(self):
        calls, _, cmd, sock = self.mocked_fetch(fail_create=True)
        with cmd, sock, self.assertRaises(RuntimeError):
            bridge.fetch('TESTSERIAL', 28761)
        self.assertEqual(len(calls), 1)

    def test_replaced_forward_not_removed(self):
        calls, _, cmd, sock = self.mocked_fetch()
        with cmd as patched, sock:
            original = patched.side_effect
            lists = 0
            def changed(args):
                nonlocal lists
                if '--list' in args:
                    lists += 1
                    if lists > 1:
                        calls.append(args)
                        return 'TESTSERIAL tcp:28761 localabstract:someone_else\n'
                return original(args)
            patched.side_effect = changed
            with self.assertRaisesRegex(RuntimeError, 'ownership changed'):
                bridge.fetch('TESTSERIAL', 28761)
        self.assertFalse(any('--remove' in call for call in calls))

    def test_host_verifier_read_only_and_no_device_access(self):
        path = self.dir / 'self.json'
        path.write_text(json.dumps(self.sample))
        result = subprocess.run(['bash', str(ROOT / 'tools/ace3v-runtime-stack/verify_stack.sh'), str(path)],
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), self.sample)


if __name__ == '__main__':
    unittest.main()
