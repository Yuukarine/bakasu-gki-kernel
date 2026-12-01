#!/usr/bin/env python3
"""Verify patches/four-tools/*.patch format and pc_offload_runner.py loopback/framing."""
import base64
import json
from pathlib import Path
import socket
import struct
import sys
import tempfile
import threading
import unittest
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
PATCH_DIR = ROOT / 'patches/four-tools'
sys.path.insert(0, str(ROOT / 'tools/ace3v-runtime-stack'))
import pc_offload_runner as runner


class FourToolsAndOffloadTests(unittest.TestCase):
    def test_four_patches_exist_and_have_valid_unified_diffs(self):
        expected = {
            'arm64-virtual-page-breakpoint.patch': ['hwbp_ring_collector.h', 'hwbp_ring_collector.c'],
            'UAM-CoordDecrypt.patch': ['UdpReplicaTransport.cpp', 'UdpReplicaCapture.cpp', 'UdpReplicaRuntime.cpp'],
            'cfxf-physx-collision-reader.patch': ['collision_reader.h', 'collision_reader.cpp'],
            'radar-pages.patch': ['transport.js', 'lolm/transport.js', 'radar-portal.js'],
        }
        for name, tokens in expected.items():
            path = PATCH_DIR / name
            self.assertTrue(path.is_file(), f'missing patch: {path}')
            text = path.read_text()
            self.assertIn('diff --git ', text)
            self.assertIn('@@ ', text)
            for tok in tokens:
                self.assertIn(tok, text, f'{tok} missing in {name}')

    def test_pc_offload_runner_rejects_non_loopback_and_handles_frames(self):
        with self.assertRaises(ValueError):
            runner.ensure_loopback('0.0.0.0')
        with tempfile.TemporaryDirectory(dir=ROOT / 'artifacts', prefix='offload-test-') as tmp:
            web_dir = Path(tmp)
            (web_dir / 'index.html').write_text('<h1>ok</h1>')
            srv, hub = runner.start_server(web_dir, '127.0.0.1', 0)
            t = threading.Thread(target=srv.serve_forever, daemon=True)
            t.start()
            try:
                port = srv.server_address[1]
                # Test HTTP static + /healthz
                with urllib.request.urlopen(f'http://127.0.0.1:{port}/index.html', timeout=3) as resp:
                    self.assertEqual(resp.read(), b'<h1>ok</h1>')
                # Test frame ingest (CFXF + HWBP + RADAR_JSON)
                cfxf = struct.pack('<BIIQI', runner.TAG_CFXF_SNAPSHOT, 0x46584643, 1, 42, 3)
                self.assertEqual(hub.ingest(cfxf)['bodies'], 3)
                hwbp = struct.pack('<BQQQII', runner.TAG_HWBP_SAMPLE, 0x1000, 0x2000, 999, 10, 11)
                self.assertEqual(hub.ingest(hwbp)['tid'], 11)
                radar = bytes([runner.TAG_RADAR_JSON]) + json.dumps({'game': 'uam-mobile', 'e': []}).encode()
                self.assertEqual(hub.ingest(radar)['kind'], 'radar-json')
                # Test WebSocket handshake on 127.0.0.1
                key = base64.b64encode(b'0123456789abcdef').decode('ascii')
                with socket.create_connection(('127.0.0.1', port), timeout=3) as ws:
                    req = (
                        f'GET /radar-ws/uam/1234 HTTP/1.1\r\n'
                        f'Host: 127.0.0.1:{port}\r\n'
                        f'Upgrade: websocket\r\n'
                        f'Connection: Upgrade\r\n'
                        f'Sec-WebSocket-Key: {key}\r\n'
                        f'Sec-WebSocket-Version: 13\r\n\r\n'
                    ).encode('ascii')
                    ws.sendall(req)
                    raw = bytearray()
                    while b'"status": 200' not in raw:
                        chunk = ws.recv(1024)
                        if not chunk:
                            break
                        raw.extend(chunk)
                    self.assertIn(b'101 Switching Protocols', raw)
                    self.assertIn(b'"status": 200', raw)
            finally:
                srv.shutdown()
                srv.server_close()


if __name__ == '__main__':
    unittest.main(verbosity=2)
