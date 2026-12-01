#!/usr/bin/env python3
"""PC-side Arch Linux offload runner for radar-pages, UAM-CoordDecrypt, and CFXF snapshots.

Connects to an adb-forwarded loopback socket or local AF_UNIX path (zero listening
TCP/UDP ports on the phone), decodes 4-byte BE length-prefixed frames (max 65536 B),
and serves radar-pages + WebSocket /radar-ws strictly on 127.0.0.1.
"""
import argparse
import base64
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
from pathlib import Path
import socket
import struct
import threading
import time

FRAME_LIMIT = 65536
TAG_UDP_WIRE = 0x01
TAG_CFXF_SNAPSHOT = 0x02
TAG_HWBP_SAMPLE = 0x03
TAG_RADAR_JSON = 0x04
WS_MAGIC_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def decode_framed_payload(payload: bytes) -> dict:
    """Decode one framed offload packet (tag byte + body)."""
    if not payload or len(payload) > FRAME_LIMIT:
        raise ValueError("invalid frame length")
    tag = payload[0]
    body = payload[1:]
    if tag == TAG_UDP_WIRE:
        return {"kind": "udp-wire", "bytes": len(body), "payload": body}
    if tag == TAG_CFXF_SNAPSHOT:
        if len(body) < 20:
            raise ValueError("truncated cfxf snapshot")
        magic, version, gen, count = struct.unpack("<IIQI", body[:20])
        if magic != 0x46584643:
            raise ValueError("invalid cfxf magic")
        return {"kind": "cfxf-snapshot", "version": version, "generation": gen, "bodies": count}
    if tag == TAG_HWBP_SAMPLE:
        if len(body) < 32:
            raise ValueError("truncated hwbp sample")
        ip, addr, ts, pid, tid = struct.unpack("<QQQII", body[:32])
        return {"kind": "hwbp-sample", "ip": ip, "addr": addr, "time_ns": ts, "pid": pid, "tid": tid}
    if tag == TAG_RADAR_JSON:
        text = body.decode("utf-8")
        json.loads(text)
        return {"kind": "radar-json", "text": text}
    raise ValueError(f"unknown frame tag: {tag}")


def read_frame(sock: socket.socket) -> bytes | None:
    """Read one 4-byte big-endian length-prefixed frame."""
    hdr = bytearray()
    while len(hdr) < 4:
        chunk = sock.recv(4 - len(hdr))
        if not chunk:
            if hdr:
                raise ValueError("truncated frame header")
            return None
        hdr.extend(chunk)
    (size,) = struct.unpack("!I", hdr)
    if size > FRAME_LIMIT:
        raise ValueError("frame exceeds limit")
    data = bytearray()
    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise ValueError("truncated frame body")
        data.extend(chunk)
    return bytes(data)


def encode_ws_text(text: str) -> bytes:
    """Encode an unmasked server-to-client RFC 6455 text frame."""
    raw = text.encode("utf-8")
    n = len(raw)
    if n < 126:
        return bytes([0x81, n]) + raw
    if n < 65536:
        return struct.pack("!BBH", 0x81, 126, n) + raw
    return struct.pack("!BBQ", 0x81, 127, n) + raw


def ws_accept_key(client_key: str) -> str:
    digest = hashlib.sha1((client_key.strip() + WS_MAGIC_GUID).encode("ascii")).digest()
    return base64.b64encode(digest).decode("ascii")


class OffloadHub:
    """Tracks latest offload state and broadcasts radar frames to loopback WS clients."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._clients: list[socket.socket] = []
        self.stats = {"udp_wire": 0, "cfxf_snapshot": 0, "hwbp_sample": 0, "radar_json": 0}
        self.latest_radar_json: str | None = None

    def register_ws(self, sock: socket.socket) -> None:
        with self._lock:
            self._clients.append(sock)

    def unregister_ws(self, sock: socket.socket) -> None:
        with self._lock:
            if sock in self._clients:
                self._clients.remove(sock)

    def ingest(self, payload: bytes) -> dict:
        decoded = decode_framed_payload(payload)
        kind_key = decoded["kind"].replace("-", "_")
        with self._lock:
            self.stats[kind_key] += 1
            if decoded["kind"] == "radar-json":
                self.latest_radar_json = decoded["text"]
            clients = list(self._clients)
        if decoded["kind"] == "radar-json" and clients:
            msg = encode_ws_text(json.dumps({
                "type": "event",
                "event": "frame",
                "data": decoded["text"],
            }))
            for c in clients:
                try:
                    c.sendall(msg)
                except OSError:
                    self.unregister_ws(c)
        return decoded


def make_handler(web_root: Path, hub: OffloadHub):
    class OffloadHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(web_root), **kwargs)

        def log_message(self, format, *args):  # noqa: A002
            return

        def do_GET(self):  # noqa: N802
            if self.path.startswith("/radar-ws") and self.headers.get("Upgrade", "").lower() == "websocket":
                key = self.headers.get("Sec-WebSocket-Key")
                if not key:
                    self.send_error(400, "missing Sec-WebSocket-Key")
                    return
                accept = ws_accept_key(key)
                resp = (
                    "HTTP/1.1 101 Switching Protocols\r\n"
                    "Upgrade: websocket\r\n"
                    "Connection: Upgrade\r\n"
                    f"Sec-WebSocket-Accept: {accept}\r\n\r\n"
                ).encode("ascii")
                try:
                    self.connection.sendall(
                        resp
                        + encode_ws_text(json.dumps({"type": "ready", "status": 200}))
                        + encode_ws_text(json.dumps({"type": "stream-open"}))
                    )
                    hub.register_ws(self.connection)
                    self.connection.settimeout(0.5)
                    while True:
                        try:
                            data = self.connection.recv(4096)
                            if not data:
                                break
                            if (data[0] & 0x0F) == 0x8:
                                break
                        except TimeoutError:
                            continue
                except OSError:
                    pass
                finally:
                    hub.unregister_ws(self.connection)
                return
            if self.path == "/healthz":
                body = json.dumps({"status": "ok", "stats": hub.stats}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            super().do_GET()

    return OffloadHandler


def ensure_loopback(host: str) -> str:
    addr = ipaddress.ip_address(host) if host != "localhost" else ipaddress.ip_address("127.0.0.1")
    if not addr.is_loopback:
        raise ValueError(f"refusing non-loopback bind: {host}")
    return str(addr)


def start_server(web_root: Path, host: str = "127.0.0.1", port: int = 0) -> tuple[ThreadingHTTPServer, OffloadHub]:
    safe_host = ensure_loopback(host)
    hub = OffloadHub()
    srv = ThreadingHTTPServer((safe_host, port), make_handler(web_root, hub))
    srv.daemon_threads = True
    return srv, hub


def drain_unix_socket(sock_path: Path, hub: OffloadHub, stop_event: threading.Event) -> None:
    if sock_path.exists():
        sock_path.unlink()
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
        listener.bind(str(sock_path))
        listener.listen(4)
        listener.settimeout(0.5)
        while not stop_event.is_set():
            try:
                conn, _ = listener.accept()
            except TimeoutError:
                continue
            with conn:
                while not stop_event.is_set():
                    frame = read_frame(conn)
                    if frame is None:
                        break
                    hub.ingest(frame)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--web-root", type=Path, default=Path(".tmp/tool-audit/radar-pages"))
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=18080)
    ap.add_argument("--unix-sock", type=Path, help="Local pathname AF_UNIX listener for incoming framed data")
    args = ap.parse_args()

    srv, hub = start_server(args.web_root.resolve(), args.host, args.port)
    stop_event = threading.Event()
    if args.unix_sock:
        t = threading.Thread(target=drain_unix_socket, args=(args.unix_sock, hub, stop_event), daemon=True)
        t.start()
    print(json.dumps({"listening": f"http://{srv.server_address[0]}:{srv.server_address[1]}/"}), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop_event.set()
        srv.shutdown()
        srv.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
