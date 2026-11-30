#!/usr/bin/env python3
"""Real host AF_UNIX/framing/memfd tests; all ADB operations are mocked."""
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import signal
import select
import socket
import struct
import subprocess
import tempfile
import threading
import time
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'tools/ace3v-runtime-stack'
spec = importlib.util.spec_from_file_location('bridge', SOURCE / 'bridge.py')
bridge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)
SEALS = fcntl.F_SEAL_WRITE | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_GROW | fcntl.F_SEAL_SEAL


def frame(data):
    return struct.pack('!I', len(data)) + data


def receive(sock):
    value = bytearray()
    while True:
        data = sock.recv(8192)
        if not data:
            return bytes(value)
        value.extend(data)


class Stream(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(dir=ROOT / 'artifacts', prefix='stream-test-')
        cls.directory = Path(cls.temp.name)
        cls.binary = cls.directory / 'ace3v-framed-stream'
        cls.name = 'ace3v-stream-test-' + str(os.getpid())
        cls.collector = cls.directory / 'snapshot'
        subprocess.run(['cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                        str(SOURCE / 'snapshot.c'), '-o', str(cls.collector)], check=True)
        subprocess.run(['cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                        '-DACE3V_STREAM_NAME="' + cls.name + '"', '-DACE3V_IDLE_SECONDS=1',
                        str(SOURCE / 'stream.c'), '-o', str(cls.binary)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def start(self, *args, pass_fds=()):
        p = subprocess.Popen([str(self.binary), *args], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, pass_fds=pass_fds)
        self.addCleanup(self.cleanup, p)
        self.assertIn(b'STREAM_LISTENING', p.stderr.readline())
        return p

    @staticmethod
    def cleanup(p):
        if p.poll() is None:
            p.kill()
        p.communicate(timeout=5)

    def connect(self):
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.addCleanup(s.close)
        s.settimeout(5)
        s.connect('\0' + self.name)
        return s

    def assert_unbound(self):
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            with self.assertRaises(OSError):
                s.connect('\0' + self.name)

    def test_c_full_duplex_binary_json_fragmented_coalesced_backpressure(self):
        p = self.start()
        s = self.connect()
        tx = b''.join(frame(v) for v in [b'', b'\x00\xffbinary', b'{"self":true}', b'x' * 65536] * 20)
        rx = b''.join(frame(v) for v in [b'{"ack":1}', b'\x00\xfe', b'y' * 65536] * 20)
        errors, got = [], []
        def peer():
            try:
                # Fragment both length and body; then send coalesced frames.
                for part in [rx[:1], rx[1:3], rx[3:8], rx[8:]]:
                    s.sendall(part)
                s.shutdown(socket.SHUT_WR)
            except Exception as exc:
                errors.append(exc)
        def drain():
            try:
                got.append(receive(s))
            except Exception as exc:
                errors.append(exc)
        sender = threading.Thread(target=peer)
        reader = threading.Thread(target=drain)
        sender.start(); reader.start()
        stdout, stderr = p.communicate(tx, timeout=10)
        sender.join(5); reader.join(5)
        self.assertFalse(sender.is_alive() or reader.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(p.returncode, 0, stderr)
        self.assertEqual(stdout, rx)
        self.assertEqual(got, [tx])
        self.assert_unbound()

    def test_c_truncated_oversize_in_both_directions(self):
        for data in [b'\x00', struct.pack('!I', 8) + b'bad', struct.pack('!I', 65537)]:
            for from_peer in [False, True]:
                p = self.start(); s = self.connect()
                if from_peer:
                    s.sendall(data)
                s.shutdown(socket.SHUT_WR)
                stdout, _ = p.communicate(b'' if from_peer else data, timeout=5)
                self.assertEqual(p.returncode, 1)
                self.assertEqual(stdout, b'')
                s.close()
                self.assert_unbound()

    def test_c_signals_accept_and_connected_cleanup(self):
        for sig in [signal.SIGINT, signal.SIGTERM]:
            for connected in [False, True]:
                p = self.start()
                if connected:
                    self.connect()
                p.send_signal(sig)
                p.communicate(timeout=5)
                self.assertEqual(p.returncode, 128 + sig)
                self.assert_unbound()

    def test_c_idle_timeout_and_no_unbounded_wait(self):
        p = self.start(); self.connect()
        p.wait(timeout=4)
        self.assertEqual(p.returncode, 1)
        self.assert_unbound()

    def test_memfd_all_seals_offset_unchanged_and_no_flash_file(self):
        for payload in [b'', b'\x00snapshot\xff', b'x' * 65536]:
            fd = os.memfd_create('self-snapshot', os.MFD_ALLOW_SEALING)
            try:
                os.write(fd, payload)
                fcntl.fcntl(fd, fcntl.F_ADD_SEALS, SEALS)
                offset = os.lseek(fd, 0, os.SEEK_CUR)
                with self.assertRaises(PermissionError):
                    os.pwrite(fd, b'x', 0)
                p = self.start('--memfd-fd', str(fd), pass_fds=(fd,))
                s = self.connect()
                s.shutdown(socket.SHUT_WR)
                values = []
                t = threading.Thread(target=lambda: values.append(receive(s)))
                t.start()
                stdout, stderr = p.communicate(frame(b'next'), timeout=5)
                t.join(5)
                self.assertEqual(p.returncode, 0, stderr)
                self.assertEqual(values, [frame(payload) + frame(b'next')])
                self.assertEqual(stdout, b'')
                self.assertEqual(os.lseek(fd, 0, os.SEEK_CUR), offset)
            finally:
                os.close(fd)

    def test_self_collector_sealed_memfd_handoff_to_sibling_stream(self):
        p = subprocess.Popen([str(self.collector), '--sealed-stream'], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.addCleanup(self.cleanup, p)
        self.assertIn(b'STREAM_LISTENING', p.stderr.readline())
        s = self.connect(); s.shutdown(socket.SHUT_WR)
        result = []
        t = threading.Thread(target=lambda: result.append(receive(s)))
        t.start()
        stdout, stderr = p.communicate(b'', timeout=5)
        t.join(5)
        self.assertEqual(p.returncode, 0, stderr)
        self.assertEqual(stdout, b'')
        size, = struct.unpack('!I', result[0][:4])
        self.assertEqual(size, len(result[0]) - 4)
        data = bridge.decode(result[0][4:])
        self.assertEqual(data['transport'], 'unix-framed-memfd')
        self.assertEqual(data['pid'], p.pid)
        self.assertEqual(data['audit_delivery'], 'UNVERIFIED')
        self.assert_unbound()

    def test_memfd_missing_each_seal_oversize_and_regular_file_rejected(self):
        # An unsealed memfd and each individually missing mandatory seal fail.
        for missing in [SEALS, fcntl.F_SEAL_WRITE, fcntl.F_SEAL_SHRINK,
                        fcntl.F_SEAL_GROW, fcntl.F_SEAL_SEAL, 0]:
            fd = os.memfd_create('negative', os.MFD_ALLOW_SEALING)
            try:
                os.ftruncate(fd, 65537 if not missing else 8)
                fcntl.fcntl(fd, fcntl.F_ADD_SEALS, SEALS & ~missing)
                result = subprocess.run([str(self.binary), '--memfd-fd', str(fd)],
                                        pass_fds=(fd,), capture_output=True, timeout=3)
                self.assertEqual(result.returncode, 1)
                self.assertIn(b'all four seals', result.stderr)
            finally:
                os.close(fd)
        with tempfile.TemporaryFile(dir=self.directory) as regular:
            result = subprocess.run([str(self.binary), '--memfd-fd', str(regular.fileno())],
                                    pass_fds=(regular.fileno(),), capture_output=True, timeout=3)
            self.assertEqual(result.returncode, 1)
        self.assert_unbound()

    def test_python_relay_real_socketpair_and_half_close(self):
        left, right = socket.socketpair()
        self.addCleanup(left.close); self.addCleanup(right.close)
        tx, rx = frame(b'\x00out') + frame(b'{"out":1}'), frame(b'\xffin') + frame(b'')
        with tempfile.TemporaryFile(dir=self.directory) as source, tempfile.TemporaryFile(dir=self.directory) as sink:
            source.write(tx); source.seek(0)
            errors = []
            def run():
                try:
                    bridge.relay(left, source.fileno(), sink.fileno(), threading.Event(), idle=2)
                except Exception as exc:
                    errors.append(exc)
            thread = threading.Thread(target=run)
            thread.start()
            for byte in rx:
                right.sendall(bytes([byte]))
            right.shutdown(socket.SHUT_WR)
            self.assertEqual(receive(right), tx)
            thread.join(5)
            self.assertFalse(thread.is_alive())
            self.assertEqual(errors, [])
            sink.seek(0); self.assertEqual(sink.read(), rx)
            self.assertTrue(os.get_blocking(source.fileno()))
            self.assertTrue(os.get_blocking(left.fileno()))

    def test_end_to_end_pc_tcp_to_android_unix_with_mock_adb_forward(self):
        p = self.start()
        unix = self.connect()
        tx, rx = frame(b'PC JSON {"self":true}') + frame(b'\x00pc'), frame(b'Android\xff')
        errors = []
        with socket.socket() as listener, tempfile.TemporaryFile(dir=self.directory) as source, \
                tempfile.TemporaryFile(dir=self.directory) as sink:
            listener.bind(('127.0.0.1', 0)); listener.listen(1); listener.settimeout(5)
            port = listener.getsockname()[1]
            source.write(tx); source.seek(0)
            def proxy():
                try:
                    tcp, _ = listener.accept()
                    with tcp:
                        active = {tcp: unix, unix: tcp}
                        while active:
                            ready, _, _ = select.select(list(active), [], [], 5)
                            if not ready:
                                raise TimeoutError('mock forward idle')
                            for src in ready:
                                data = src.recv(8192)
                                if data:
                                    active[src].sendall(data)
                                else:
                                    active[src].shutdown(socket.SHUT_WR)
                                    del active[src]
                except Exception as exc:
                    errors.append(exc)
            result = []
            def collector():
                try:
                    result.append(p.communicate(rx, timeout=5))
                except Exception as exc:
                    errors.append(exc)
            proxy_thread = threading.Thread(target=proxy)
            collector_thread = threading.Thread(target=collector)
            proxy_thread.start(); collector_thread.start()
            calls = []
            def command(args):
                calls.append(args)
                if '--list' in args:
                    return f'TEST tcp:{port} localabstract:{bridge.STREAM_NAME}'
                if args[0] == 'ss':
                    return f'LISTEN 0 4 127.0.0.1:{port} 0.0.0.0:*'
                return ''
            with mock.patch.object(bridge, 'command', side_effect=command), \
                    mock.patch.object(bridge.sys, 'stdin', source), \
                    mock.patch.object(bridge.sys, 'stdout', sink):
                bridge.stream('TEST', port, threading.Event())
            proxy_thread.join(5); collector_thread.join(5)
            self.assertFalse(proxy_thread.is_alive() or collector_thread.is_alive())
            self.assertEqual(errors, [])
            self.assertEqual(p.returncode, 0, result)
            self.assertEqual(result[0][0], tx)
            sink.seek(0); self.assertEqual(sink.read(), rx)
            self.assertIn('--remove', calls[-1])
        self.assert_unbound()

    def test_python_protocol_disconnect_timeout_and_stop(self):
        for data in [b'\x00', struct.pack('!I', 10) + b'x', struct.pack('!I', 65537)]:
            a, b = socket.socketpair()
            with a, b, tempfile.TemporaryFile(dir=self.directory) as source, tempfile.TemporaryFile(dir=self.directory) as sink:
                b.sendall(data); b.shutdown(socket.SHUT_WR)
                with self.assertRaises(ValueError):
                    bridge.relay(a, source.fileno(), sink.fileno(), threading.Event(), idle=0.3)
                self.assertEqual(sink.tell(), 0)
        a, b = socket.socketpair()
        with a, b, tempfile.TemporaryFile(dir=self.directory) as source, tempfile.TemporaryFile(dir=self.directory) as sink:
            with self.assertRaisesRegex(RuntimeError, 'timeout'):
                bridge.relay(a, source.fileno(), sink.fileno(), threading.Event(), idle=0.1)
            stop = threading.Event(); stop.set()
            bridge.relay(a, source.fileno(), sink.fileno(), stop)

    def test_forward_stream_ownership_and_signal_during_creation(self):
        for sig in [signal.SIGINT, signal.SIGTERM]:
            calls = []
            def command(args):
                calls.append(args)
                if '--no-rebind' in args:
                    os.kill(os.getpid(), sig)
                if '--list' in args:
                    return 'TEST tcp:28762 localabstract:' + bridge.STREAM_NAME
                if args[0] == 'ss':
                    return 'LISTEN 0 4 127.0.0.1:28762 0.0.0.0:*'
                return ''
            with mock.patch.object(bridge, 'command', side_effect=command), \
                    mock.patch.object(bridge.socket, 'create_connection') as connect, \
                    bridge.signal_stop() as (stop, received):
                bridge.stream('TEST', 28762, stop)
                self.assertEqual(received, [sig])
                connect.assert_not_called()
            self.assertIn('--remove', calls[-1])
            self.assertFalse(any('--remove-all' in c for c in calls))

    def test_pc_real_signal_during_active_relay_removes_mock_forward(self):
        # Child runs the actual CLI and real loopback stream, but ADB/ss are
        # replaced in-process before main() can invoke any external command.
        script = self.directory / 'mock_host.py'
        script.write_text("""import importlib.util, json, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location('bridge', sys.argv[1])
b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b)
log, port = Path(sys.argv[2]), sys.argv[3]
def command(args):
    with log.open('a') as f: f.write(json.dumps(args)+'\\n')
    if '--list' in args: return 'TEST tcp:'+port+' localabstract:'+b.STREAM_NAME
    if args[0] == 'ss': return 'LISTEN 0 4 127.0.0.1:'+port+' 0.0.0.0:*'
    return ''
b.command = command
sys.argv = ['bridge.py', 'stream', '--serial', 'TEST', '--port', port]
sys.exit(b.main())
""")
        for sig in [signal.SIGINT, signal.SIGTERM]:
            log = self.directory / ('commands-' + str(sig))
            with socket.socket() as listener:
                listener.bind(('127.0.0.1', 0)); listener.listen(1); listener.settimeout(5)
                port = str(listener.getsockname()[1])
                p = subprocess.Popen(['python3', str(script), str(SOURCE / 'bridge.py'), str(log), port],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                self.addCleanup(self.cleanup, p)
                client, _ = listener.accept()
                with client:
                    p.send_signal(sig)
                    stdout, stderr = p.communicate(timeout=5)
                self.assertEqual(p.returncode, 128 + sig, stderr)
                self.assertEqual(stdout, b'')
                calls = [json.loads(line) for line in log.read_text().splitlines()]
                self.assertIn('--no-rebind', calls[0])
                self.assertIn('--remove', calls[-1])

    def test_mock_forward_cleanup_on_relay_failure_and_replaced_mapping(self):
        for replaced in [False, True]:
            calls, lists = [], []
            def command(args):
                calls.append(args)
                if '--list' in args:
                    lists.append(1)
                    return 'TEST tcp:28762 localabstract:' + ('foreign' if replaced and len(lists) > 1 else bridge.STREAM_NAME)
                if args[0] == 'ss':
                    return 'LISTEN 0 4 127.0.0.1:28762 0.0.0.0:*'
                return ''
            with mock.patch.object(bridge, 'command', side_effect=command), \
                    mock.patch.object(bridge.socket, 'create_connection'), \
                    mock.patch.object(bridge, 'relay', side_effect=RuntimeError('disconnect')), \
                    self.assertRaises(RuntimeError):
                bridge.stream('TEST', 28762, threading.Event())
            self.assertEqual(any('--remove' in c for c in calls), not replaced)


if __name__ == '__main__':
    unittest.main()
