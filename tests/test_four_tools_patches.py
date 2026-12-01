#!/usr/bin/env python3
"""Verify patches/four-tools/*.patch, real C/C++/JS compiles, and pc_offload_runner.py RFC 6455 WS/AF_UNIX."""
import base64
import json
import os
from pathlib import Path
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
PATCH_DIR = ROOT / 'patches/four-tools'
TOOL_AUDIT = ROOT / '.tmp/tool-audit'
sys.path.insert(0, str(ROOT / 'tools/ace3v-runtime-stack'))
import pc_offload_runner as runner


def ws_send_masked(sock: socket.socket, opcode: int, payload: bytes) -> None:
    mask = os.urandom(4)
    n = len(payload)
    hdr = bytearray([0x80 | (opcode & 0x0F)])
    if n < 126:
        hdr.append(0x80 | n)
    elif n < 65536:
        hdr.extend(struct.pack('!BH', 0x80 | 126, n))
    else:
        hdr.extend(struct.pack('!BQ', 0x80 | 127, n))
    hdr.extend(mask)
    masked = bytes(b ^ mask[i & 3] for i, b in enumerate(payload))
    sock.sendall(bytes(hdr) + masked)


def ws_recv_frame(sock: socket.socket, rx_buf: bytearray) -> tuple[int, bytes]:
    def exact(need: int) -> bytes:
        while len(rx_buf) < need:
            chunk = sock.recv(4096)
            if not chunk:
                raise EOFError('ws closed')
            rx_buf.extend(chunk)
        out = bytes(rx_buf[:need])
        del rx_buf[:need]
        return out

    b0, b1 = exact(2)
    opcode = b0 & 0x0F
    length = b1 & 0x7F
    if length == 126:
        length, = struct.unpack('!H', exact(2))
    elif length == 127:
        length, = struct.unpack('!Q', exact(8))
    if b1 & 0x80:
        mask = exact(4)
        raw = exact(length)
        payload = bytes(b ^ mask[i & 3] for i, b in enumerate(raw))
    else:
        payload = exact(length)
    return opcode, payload


def ws_connect(host: str, port: int, path: str) -> tuple[socket.socket, bytearray, bytes]:
    family = socket.AF_INET6 if ':' in host else socket.AF_INET
    s = socket.socket(family, socket.SOCK_STREAM)
    s.settimeout(5.0)
    s.connect((host, port))
    key = base64.b64encode(b'0123456789abcdef').decode('ascii')
    host_hdr = f'[{host}]:{port}' if ':' in host else f'{host}:{port}'
    req = (
        f'GET {path} HTTP/1.1\r\n'
        f'Host: {host_hdr}\r\n'
        f'Upgrade: websocket\r\n'
        f'Connection: Upgrade\r\n'
        f'Sec-WebSocket-Key: {key}\r\n'
        f'Sec-WebSocket-Version: 13\r\n\r\n'
    ).encode('ascii')
    s.sendall(req)
    rx = bytearray()
    while b'\r\n\r\n' not in rx:
        chunk = s.recv(1024)
        if not chunk:
            break
        rx.extend(chunk)
    sep = rx.index(b'\r\n\r\n') + 4
    http_hdr = bytes(rx[:sep])
    del rx[:sep]
    return s, rx, http_hdr


def send_unix_frame(sock_path: Path, payload: bytes) -> None:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as c:
        c.settimeout(5.0)
        c.connect(str(sock_path))
        c.sendall(struct.pack('!I', len(payload)) + payload)


def extract_new_files_from_patch(patch_path: Path, dest: Path) -> None:
    """Materialize newly added files from a unified diff (for CI without .tmp/tool-audit)."""
    cur_file = None
    in_hunk = False
    lines = []
    for raw_line in patch_path.read_text().splitlines(keepends=True):
        if raw_line.startswith('diff --git '):
            if cur_file is not None and lines:
                out = dest / cur_file
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(''.join(lines))
            cur_file = None
            in_hunk = False
            lines = []
        elif raw_line.startswith('+++ b/'):
            cur_file = raw_line[6:].strip()
        elif raw_line.startswith('--- /dev/null'):
            lines = []
        elif raw_line.startswith('--- '):
            cur_file = None
        elif raw_line.startswith('@@ ') and cur_file is not None:
            in_hunk = True
        elif in_hunk and cur_file is not None and raw_line.startswith('+'):
            lines.append(raw_line[1:])
    if cur_file is not None and lines:
        out = dest / cur_file
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(''.join(lines))


def find_mbedtls3_cmake_args() -> list[str] | None:
    arch_dir = Path('/usr/lib/mbedtls3/cmake/MbedTLS')
    if arch_dir.is_dir():
        return [f'-DMbedTLS_DIR={arch_dir}']
    if Path('/usr/include/mbedtls/gcm.h').is_file():
        return []
    return None


class FourToolsAndOffloadTests(unittest.TestCase):
    def test_four_patches_exist_and_have_valid_unified_diffs(self):
        expected = {
            'arm64-virtual-page-breakpoint.patch': [
                'hwbp_ring_collector.h', 'hwbp_ring_collector.c', 'hwbp_collector_main.c',
            ],
            'UAM-CoordDecrypt.patch': [
                'UdpReplicaTransport.cpp', 'UdpReplicaCapture.cpp', 'UdpReplicaRuntime.cpp', 'uam_unit_tests.cpp',
            ],
            'cfxf-physx-collision-reader.patch': [
                'collision_reader.h', 'collision_reader.cpp', 'cfxf_offload_cli.cpp', 'cfxf_collision_tests.cpp',
            ],
            'radar-pages.patch': [
                'transport.js', 'lolm/transport.js', 'radar-portal.js', 'chat/index.html', 'chat/room-join.js',
            ],
        }
        for name, tokens in expected.items():
            path = PATCH_DIR / name
            self.assertTrue(path.is_file(), f'missing patch: {path}')
            text = path.read_text()
            self.assertIn('diff --git ', text)
            self.assertIn('@@ ', text)
            for tok in tokens:
                self.assertIn(tok, text, f'{tok} missing in {name}')

    def test_standalone_hwbp_ring_collector_compiles_and_passes(self):
        (ROOT / 'artifacts').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / 'artifacts', prefix='hwbp-ring-ci-') as td:
            d = Path(td)
            extract_new_files_from_patch(PATCH_DIR / 'arm64-virtual-page-breakpoint.patch', d)
            subprocess.run(['make', '-C', str(d), 'test'], check=True)
            help_res = subprocess.run([str(d / 'hwbp-ring-collector'), '--help'],
                                      capture_output=True, text=True, check=True)
            self.assertIn('--unix-sock', help_res.stderr + help_res.stdout)

    def test_pc_offload_runner_rfc6455_ipv6_unix_recovery_and_all_tags(self):
        with self.assertRaises(ValueError):
            runner.ensure_loopback('0.0.0.0')

        (ROOT / 'artifacts').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / 'artifacts', prefix='offload-test-') as tmp:
            web_dir = Path(tmp)
            (web_dir / 'index.html').write_text('<h1>ok</h1>')
            sock_path = web_dir / 'offload.sock'

            # Verify AF_INET6 ::1 binding works cleanly
            srv6, _ = runner.start_server(web_dir, '::1', 0)
            t6 = threading.Thread(target=srv6.serve_forever, daemon=True)
            t6.start()
            try:
                port6 = srv6.server_address[1]
                s6, rx6, hdr6 = ws_connect('::1', port6, '/radar-ws/viewer-count')
                with s6:
                    self.assertIn(b'101 Switching Protocols', hdr6)
                    op, pl = ws_recv_frame(s6, rx6)
                    self.assertEqual(op, 0x1)
                    self.assertEqual(json.loads(pl), {'type': 'viewer-count', 'total': 0})
                    ws_send_masked(s6, 0x9, b'v6ping')
                    op_pong, pl_pong = ws_recv_frame(s6, rx6)
                    self.assertEqual((op_pong, pl_pong), (0xA, b'v6ping'))
                    ws_send_masked(s6, 0x8, struct.pack('!H', 1000))
                    op_close, _ = ws_recv_frame(s6, rx6)
                    self.assertEqual(op_close, 0x8)
            finally:
                srv6.shutdown()
                srv6.server_close()

            # Start IPv4 server + AF_UNIX drain thread
            srv, hub = runner.start_server(web_dir, '127.0.0.1', 0)
            stop_ev = threading.Event()
            t_srv = threading.Thread(target=srv.serve_forever, daemon=True)
            t_unix = threading.Thread(target=runner.drain_unix_socket,
                                      args=(sock_path, hub, stop_ev), daemon=True)
            t_srv.start()
            t_unix.start()
            try:
                port = srv.server_address[1]
                for _ in range(50):
                    if sock_path.exists():
                        break
                    time.sleep(0.02)
                self.assertTrue(sock_path.exists())

                with urllib.request.urlopen(f'http://127.0.0.1:{port}/index.html', timeout=3) as resp:
                    self.assertEqual(resp.read(), b'<h1>ok</h1>')

                # Connect RFC 6455 stream WS client
                ws, rx, hdr = ws_connect('127.0.0.1', port, '/radar-ws/uam/1234')
                with ws:
                    self.assertIn(b'101 Switching Protocols', hdr)
                    op, pl = ws_recv_frame(ws, rx)
                    self.assertEqual((op, json.loads(pl)), (0x1, {'type': 'ready', 'status': 200}))

                    # Viewer count endpoint sees 1 active stream client
                    vs, vrx, _ = ws_connect('127.0.0.1', port, '/radar-ws/status')
                    with vs:
                        vop, vpl = ws_recv_frame(vs, vrx)
                        self.assertEqual(vop, 0x1)
                        self.assertEqual(json.loads(vpl)['type'], 'viewer-count')
                        self.assertGreaterEqual(json.loads(vpl)['total'], 1)
                        ws_send_masked(vs, 0x8, struct.pack('!H', 1000))

                    # Masked PING -> PONG
                    ws_send_masked(ws, 0x9, b'hb')
                    op, pl = ws_recv_frame(ws, rx)
                    self.assertEqual((op, pl), (0xA, b'hb'))

                    # Masked subscribe -> stream-open
                    ws_send_masked(ws, 0x1, json.dumps({'type': 'subscribe'}).encode())
                    op, pl = ws_recv_frame(ws, rx)
                    self.assertEqual((op, json.loads(pl)), (0x1, {'type': 'stream-open'}))

                    # Send a MALFORMED frame to AF_UNIX first -> drain_unix_socket MUST survive!
                    send_unix_frame(sock_path, b'\x7Fbadframe')
                    time.sleep(0.05)

                    # Send all 4 frame tags over AF_UNIX and verify both 'frame' and 'message' events
                    cfxf = struct.pack('<BIIQI', runner.TAG_CFXF_SNAPSHOT, 0x46584643, 1, 42, 3)
                    udp = bytes([runner.TAG_UDP_WIRE]) + b'\xDE\xAD\xBE\xEF'
                    hwbp = struct.pack('<BQQQII', runner.TAG_HWBP_SAMPLE, 0x1000, 0x2000, 999, 10, 11)
                    radar = bytes([runner.TAG_RADAR_JSON]) + json.dumps({'game': 'uam-mobile', 'e': []}).encode()
                    for pkt in (cfxf, udp, hwbp, radar):
                        send_unix_frame(sock_path, pkt)

                    events = []
                    for _ in range(8):
                        _, epl = ws_recv_frame(ws, rx)
                        events.append(json.loads(epl))
                    event_names = [e['event'] for e in events]
                    self.assertEqual(event_names.count('frame'), 4)
                    self.assertEqual(event_names.count('message'), 4)

                    # Masked {"type":"get"} -> {"type":"response"}
                    ws_send_masked(ws, 0x1, json.dumps({'type': 'get', 'id': 17, 'path': '/cfxf/snapshot.json'}).encode())
                    _, rpl = ws_recv_frame(ws, rx)
                    resp_obj = json.loads(rpl)
                    self.assertEqual(resp_obj['type'], 'response')
                    self.assertEqual(resp_obj['id'], 17)
                    self.assertEqual(resp_obj['status'], 200)
                    self.assertEqual(json.loads(resp_obj['body'])['bodies'], 3)

                    ws_send_masked(ws, 0x1, json.dumps({'type': 'get', 'id': 18, 'path': '/api/worker/online'}).encode())
                    _, opl = ws_recv_frame(ws, rx)
                    online_resp = json.loads(opl)
                    self.assertEqual((online_resp['id'], online_resp['status']), (18, 200))
                    self.assertEqual(json.loads(online_resp['body'])['v'], 1)

                    # Masked CLOSE -> CLOSE
                    ws_send_masked(ws, 0x8, struct.pack('!H', 1000))
                    cop, _ = ws_recv_frame(ws, rx)
                    self.assertEqual(cop, 0x8)
            finally:
                stop_ev.set()
                t_unix.join(timeout=3.0)
                srv.shutdown()
                srv.server_close()

    def test_apply_compile_and_e2e_cpp_to_ws_when_audit_clones_present(self):
        if not TOOL_AUDIT.is_dir():
            self.skipTest('.tmp/tool-audit absent (CI clean checkout)')
        (ROOT / 'artifacts').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / 'artifacts', prefix='four-tools-e2e-') as td:
            scratch = Path(td)

            # 1. arm64-virtual-page-breakpoint
            bp_repo = scratch / 'arm64-bp'
            shutil.copytree(TOOL_AUDIT / 'arm64-virtual-page-breakpoint', bp_repo)
            subprocess.run(['git', '-C', str(bp_repo), 'apply', '--check',
                            str(PATCH_DIR / 'arm64-virtual-page-breakpoint.patch')], check=True)
            subprocess.run(['git', '-C', str(bp_repo), 'apply',
                            str(PATCH_DIR / 'arm64-virtual-page-breakpoint.patch')], check=True)
            subprocess.run(['make', '-C', str(bp_repo), 'test'], check=True)

            # 2. cfxf-physx-collision-reader
            cfxf_repo = scratch / 'cfxf'
            shutil.copytree(TOOL_AUDIT / 'cfxf-physx-collision-reader', cfxf_repo)
            subprocess.run(['git', '-C', str(cfxf_repo), 'apply', '--check',
                            str(PATCH_DIR / 'cfxf-physx-collision-reader.patch')], check=True)
            subprocess.run(['git', '-C', str(cfxf_repo), 'apply',
                            str(PATCH_DIR / 'cfxf-physx-collision-reader.patch')], check=True)
            cfxf_build = scratch / 'cfxf-build'
            subprocess.run(['cmake', '-S', str(cfxf_repo), '-B', str(cfxf_build),
                            '-DCMAKE_CXX_FLAGS=-Wall -Wextra -Werror'], check=True)
            subprocess.run(['cmake', '--build', str(cfxf_build), '-j'], check=True)
            subprocess.run(['ctest', '--test-dir', str(cfxf_build), '--output-on-failure'], check=True)

            # 3. UAM-CoordDecrypt (if cmake + mbedtls3 present)
            mbed_args = find_mbedtls3_cmake_args()
            if mbed_args is not None:
                uam_repo = scratch / 'uam'
                shutil.copytree(TOOL_AUDIT / 'UAM-CoordDecrypt', uam_repo)
                subprocess.run(['git', '-C', str(uam_repo), 'apply', '--check',
                                str(PATCH_DIR / 'UAM-CoordDecrypt.patch')], check=True)
                subprocess.run(['git', '-C', str(uam_repo), 'apply',
                                str(PATCH_DIR / 'UAM-CoordDecrypt.patch')], check=True)
                uam_build = scratch / 'uam-build'
                subprocess.run([
                    'cmake', '-S', str(uam_repo), '-B', str(uam_build),
                    *mbed_args, '-DUAM_UDP_BUILD_TESTS=ON',
                    '-DCMAKE_CXX_FLAGS=-Wall -Wextra -Werror',
                ], check=True)
                subprocess.run(['cmake', '--build', str(uam_build), '-j'], check=True)
                subprocess.run(['ctest', '--test-dir', str(uam_build), '--output-on-failure'], check=True)

            # 4. radar-pages: patch, verify zero 103.236.84.5, node --check, and E2E C++ CFXF -> runner -> WS!
            rp_repo = scratch / 'radar-pages'
            shutil.copytree(TOOL_AUDIT / 'radar-pages', rp_repo)
            subprocess.run(['git', '-C', str(rp_repo), 'apply', '--check',
                            str(PATCH_DIR / 'radar-pages.patch')], check=True)
            subprocess.run(['git', '-C', str(rp_repo), 'apply',
                            str(PATCH_DIR / 'radar-pages.patch')], check=True)
            for p in rp_repo.rglob('*'):
                if p.is_file() and '.git' not in p.parts:
                    try:
                        self.assertNotIn('103.236.84.5', p.read_text(), str(p))
                    except UnicodeDecodeError:
                        pass
            if shutil.which('node'):
                for rel in [
                    'transport.js', 'lolm/transport.js', 'radar-portal.js',
                    'chat/room-join.js', 'chat/room.js', 'chat/peer-chat.js',
                    'uam/map-pack.js', 'uam/model-pack.js', 'uam/color-pack.js', 'uam/avatar-pack.js',
                    'dfm/scene.js', 'dfm/room.mjs', 'lolm/radar-unit-icons.js',
                    'SGAME/radar-protocol.mjs', 'SGAME/radar.js',
                ]:
                    subprocess.run(['node', '--check', str(rp_repo / rel)], check=True)

            # End-to-end: C++ cfxf_offload_collector (1000 bodies >= 964) -> AF_UNIX -> pc_offload_runner -> WS!
            srv, hub = runner.start_server(rp_repo, '127.0.0.1', 0)
            stop_ev = threading.Event()
            sock_path = scratch / 'cfxf-e2e.sock'
            t_srv = threading.Thread(target=srv.serve_forever, daemon=True)
            t_unix = threading.Thread(target=runner.drain_unix_socket,
                                      args=(sock_path, hub, stop_ev), daemon=True)
            t_srv.start()
            t_unix.start()
            try:
                port = srv.server_address[1]
                for _ in range(50):
                    if sock_path.exists():
                        break
                    time.sleep(0.02)
                ws, rx, _ = ws_connect('127.0.0.1', port, '/radar-ws/uam/4321')
                with ws:
                    ws_recv_frame(ws, rx)  # ready
                    ws_send_masked(ws, 0x1, json.dumps({'type': 'subscribe'}).encode())
                    ws_recv_frame(ws, rx)  # stream-open
                    subprocess.run([str(cfxf_build / 'cfxf_offload_collector'),
                                    '--emit-sample', '1000', str(sock_path)], check=True)
                    got_chunks = []
                    for _ in range(4):
                        _, pl = ws_recv_frame(ws, rx)
                        ev = json.loads(pl)
                        if ev.get('event') == 'message':
                            got_chunks.append(json.loads(ev['data']))
                    self.assertGreaterEqual(len(got_chunks), 2)
                    self.assertEqual(sum(c['bodies'] for c in got_chunks), 1000)
                    self.assertEqual(got_chunks[0]['version'], 2)
                    self.assertIn('body_summaries', got_chunks[0])
                    self.assertEqual(got_chunks[0]['body_summaries'][0]['shapes'][0]['dimensions'],
                                     [10.0, 20.0, 30.0])

                    ws_send_masked(ws, 0x1, json.dumps({'type': 'get', 'id': 99, 'path': '/cfxf/snapshot.json'}).encode())
                    for _ in range(4):
                        _, rpl = ws_recv_frame(ws, rx)
                        robj = json.loads(rpl)
                        if robj.get('type') == 'response':
                            self.assertEqual((robj['id'], robj['status']), (99, 200))
                            break
                    else:
                        self.fail('no response for WS get /cfxf/snapshot.json')

                    with urllib.request.urlopen(f'http://127.0.0.1:{port}/chat/index.html', timeout=3) as resp:
                        self.assertNotIn(b'103.236.84.5', resp.read())
            finally:
                stop_ev.set()
                t_unix.join(timeout=3.0)
                srv.shutdown()
                srv.server_close()


if __name__ == '__main__':
    unittest.main(verbosity=2)
