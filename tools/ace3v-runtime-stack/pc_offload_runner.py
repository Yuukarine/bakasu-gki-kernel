#!/usr/bin/env python3
"""PC-side Arch Linux offload runner for radar-pages, UAM-CoordDecrypt, and CFXF snapshots.

Connects to an adb-forwarded loopback socket or local AF_UNIX path (zero listening
TCP/UDP ports on the phone), decodes 4-byte BE length-prefixed frames (max 65536 B),
and serves radar-pages + RFC 6455 WebSocket /radar-ws strictly on loopback (127.0.0.1 / ::1).
"""
import argparse
import base64
from dataclasses import dataclass, field
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
import mimetypes
from pathlib import Path
import socket
import struct
import threading
import urllib.parse

FRAME_LIMIT = 65536
TAG_UDP_WIRE = 0x01
TAG_CFXF_SNAPSHOT = 0x02
TAG_HWBP_SAMPLE = 0x03
TAG_RADAR_JSON = 0x04
WS_MAGIC_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
WS_OP_CONT = 0x0
WS_OP_TEXT = 0x1
WS_OP_BIN = 0x2
WS_OP_CLOSE = 0x8
WS_OP_PING = 0x9
WS_OP_PONG = 0xA


def _decode_cfxf_bodies(body: bytes, body_count: int) -> list[dict]:
    """Decode CFXF v2 rigid body + shape summary records packed after the 20-byte header."""
    offset = 20
    summaries: list[dict] = []
    for _ in range(body_count):
        if offset + 68 > len(body):
            raise ValueError("truncated cfxf body record")
        unpacked = struct.unpack_from("<QII12fI", body, offset)
        offset += 68
        actor = unpacked[0]
        body_gen = unpacked[1]
        group = unpacked[2]
        pose = [round(float(x), 6) for x in unpacked[3:15]]
        shape_count = unpacked[15]
        shapes: list[dict] = []
        for _ in range(shape_count):
            if offset + 48 > len(body):
                raise ValueError("truncated cfxf shape record")
            (
                geom_type,
                status_byte,
                dim_count,
                has_pose,
                has_mesh,
                r0, r1, r2, r3,
                tx, ty, tz,
                d0, d1, d2,
            ) = struct.unpack_from("<IBBBB4f3f3f", body, offset)
            offset += 48
            dims_tuple = (d0, d1, d2)
            dims_used = [round(float(x), 6) for x in dims_tuple[: min(dim_count, 3)]]
            shapes.append({
                "geometry_type": geom_type if geom_type != 0xFFFFFFFF else None,
                "status": status_byte,
                "dimension_count": dim_count,
                "has_pose": bool(has_pose),
                "has_mesh": bool(has_mesh),
                "rotation_xyzw": [round(float(r0), 6), round(float(r1), 6), round(float(r2), 6), round(float(r3), 6)],
                "translation": [round(float(tx), 6), round(float(ty), 6), round(float(tz), 6)],
                "dimensions": dims_used,
            })
        summaries.append({
            "actor": actor,
            "generation": body_gen,
            "group": group,
            "pose": pose,
            "shapes": shapes,
        })
    return summaries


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
        magic, version, gen, count = struct.unpack_from("<IIQI", body, 0)
        if magic != 0x46584643:
            raise ValueError("invalid cfxf magic")
        decoded: dict = {"kind": "cfxf-snapshot", "version": version, "generation": gen, "bodies": count}
        if version >= 2 and len(body) > 20:
            decoded["body_summaries"] = _decode_cfxf_bodies(body, count)
        return decoded
    if tag == TAG_HWBP_SAMPLE:
        if len(body) < 32:
            raise ValueError("truncated hwbp sample")
        ip, addr, ts, pid, tid = struct.unpack_from("<QQQII", body, 0)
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


def encode_ws_frame(opcode: int, raw: bytes) -> bytes:
    """Encode an unmasked server-to-client RFC 6455 frame."""
    n = len(raw)
    lead = 0x80 | (opcode & 0x0F)
    if n < 126:
        return bytes([lead, n]) + raw
    if n < 65536:
        return struct.pack("!BBH", lead, 126, n) + raw
    return struct.pack("!BBQ", lead, 127, n) + raw


def encode_ws_text(text: str) -> bytes:
    """Encode an unmasked server-to-client RFC 6455 text frame."""
    return encode_ws_frame(WS_OP_TEXT, text.encode("utf-8"))


def _ws_recv_exact(sock: socket.socket, rx_buf: bytearray, need: int, allow_idle_timeout: bool) -> bytes:
    while len(rx_buf) < need:
        try:
            chunk = sock.recv(4096)
        except TimeoutError:
            if allow_idle_timeout and not rx_buf:
                raise
            continue
        if not chunk:
            raise EOFError("ws closed")
        rx_buf.extend(chunk)
    out = bytes(rx_buf[:need])
    del rx_buf[:need]
    return out


def recv_ws_frame(sock: socket.socket, rx_buf: bytearray) -> tuple[bool, int, bytes]:
    """Read one RFC 6455 frame from a client socket (unmasking if masked)."""
    hdr = _ws_recv_exact(sock, rx_buf, 2, allow_idle_timeout=True)
    b0, b1 = hdr[0], hdr[1]
    fin = bool(b0 & 0x80)
    opcode = b0 & 0x0F
    masked = bool(b1 & 0x80)
    if not masked:
        raise ValueError("client ws frame must be masked")
    length = b1 & 0x7F
    if length == 126:
        (length,) = struct.unpack("!H", _ws_recv_exact(sock, rx_buf, 2, allow_idle_timeout=False))
    elif length == 127:
        (length,) = struct.unpack("!Q", _ws_recv_exact(sock, rx_buf, 8, allow_idle_timeout=False))
    if length > FRAME_LIMIT * 4:
        raise ValueError("client ws frame exceeds limit")
    mask = _ws_recv_exact(sock, rx_buf, 4, allow_idle_timeout=False)
    raw = _ws_recv_exact(sock, rx_buf, length, allow_idle_timeout=False)
    payload = bytes(b ^ mask[i & 3] for i, b in enumerate(raw))
    return fin, opcode, payload


def ws_accept_key(client_key: str) -> str:
    digest = hashlib.sha1((client_key.strip() + WS_MAGIC_GUID).encode("ascii")).digest()
    return base64.b64encode(digest).decode("ascii")


@dataclass(eq=False)
class WsClient:
    """Serialized WebSocket client state protected by a per-client send lock."""
    sock: socket.socket
    path: str
    subscribed: bool = False
    send_lock: threading.Lock = field(default_factory=threading.Lock)

    def send_bytes(self, data: bytes) -> bool:
        with self.send_lock:
            try:
                self.sock.sendall(data)
                return True
            except OSError:
                return False

    def send_json(self, obj: dict) -> bool:
        return self.send_bytes(encode_ws_text(json.dumps(obj)))


class OffloadHub:
    """Tracks latest offload state and broadcasts frames to subscribed loopback WS clients."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._clients: list[WsClient] = []
        self.stats = {"udp_wire": 0, "cfxf_snapshot": 0, "hwbp_sample": 0, "radar_json": 0}
        self.latest_radar_json: str | None = None
        self.latest_cfxf_snapshot: dict | None = None
        self.latest_udp_wire: dict | None = None
        self.latest_hwbp_sample: dict | None = None

    def register_ws(self, client: WsClient) -> None:
        with self._lock:
            self._clients.append(client)

    def unregister_ws(self, client: WsClient) -> None:
        with self._lock:
            if client in self._clients:
                self._clients.remove(client)

    def set_subscribed(self, client: WsClient, subscribed: bool) -> None:
        with self._lock:
            client.subscribed = subscribed

    def client_count(self) -> int:
        with self._lock:
            return len(self._clients)

    def snapshot_state(self) -> dict:
        with self._lock:
            return {
                "status": "ok",
                "stats": dict(self.stats),
                "viewers": len(self._clients),
                "latest_radar_json": self.latest_radar_json,
                "latest_cfxf_snapshot": self.latest_cfxf_snapshot,
                "latest_udp_wire": self.latest_udp_wire,
                "latest_hwbp_sample": self.latest_hwbp_sample,
            }

    def ingest(self, payload: bytes) -> dict:
        decoded = decode_framed_payload(payload)
        kind = decoded["kind"]
        kind_key = kind.replace("-", "_")
        if kind == "radar-json":
            event_data_str = decoded["text"]
            json_state = event_data_str
        elif kind == "udp-wire":
            json_state = {
                "kind": "udp-wire",
                "bytes": decoded["bytes"],
                "payload_b64": base64.b64encode(decoded["payload"]).decode("ascii"),
            }
            event_data_str = json.dumps(json_state)
        elif kind == "cfxf-snapshot":
            json_state = dict(decoded)
            event_data_str = json.dumps(json_state)
        else:
            json_state = dict(decoded)
            event_data_str = json.dumps(json_state)

        with self._lock:
            self.stats[kind_key] += 1
            if kind == "radar-json":
                self.latest_radar_json = json_state
            elif kind == "cfxf-snapshot":
                self.latest_cfxf_snapshot = json_state
            elif kind == "udp-wire":
                self.latest_udp_wire = json_state
            elif kind == "hwbp-sample":
                self.latest_hwbp_sample = json_state
            targets = [c for c in self._clients if c.subscribed]

        if targets:
            wire_bundle = (
                encode_ws_text(json.dumps({"type": "event", "event": "frame", "data": event_data_str}))
                + encode_ws_text(json.dumps({"type": "event", "event": "message", "data": event_data_str}))
            )
            for c in targets:
                if not c.send_bytes(wire_bundle):
                    self.unregister_ws(c)
        return decoded


def resolve_get_resource(web_root: Path, hub: OffloadHub, raw_path: str) -> tuple[int, str, str] | None:
    """Resolve virtual offload JSON routes or static files strictly inside web_root."""
    path_only = urllib.parse.urlsplit(raw_path).path
    state = hub.snapshot_state()
    if path_only == "/healthz":
        return 200, "application/json", json.dumps({"status": "ok", "stats": state["stats"], "viewers": state["viewers"]})
    if path_only == "/offload/state.json":
        return 200, "application/json", json.dumps(state)
    if path_only == "/cfxf/snapshot.json":
        if state["latest_cfxf_snapshot"] is None:
            return 404, "application/json", json.dumps({"error": "no cfxf snapshot"})
        return 200, "application/json", json.dumps(state["latest_cfxf_snapshot"])
    if path_only == "/hwbp/samples.json":
        if state["latest_hwbp_sample"] is None:
            return 404, "application/json", json.dumps({"error": "no hwbp sample"})
        return 200, "application/json", json.dumps(state["latest_hwbp_sample"])
    if path_only == "/offload/udp.json":
        if state["latest_udp_wire"] is None:
            return 404, "application/json", json.dumps({"error": "no udp wire packet"})
        return 200, "application/json", json.dumps(state["latest_udp_wire"])
    if path_only == "/api/worker/online":
        return 200, "application/json", json.dumps({"v": 1, "online": True, "viewers": state["viewers"]})

    rel = path_only.lstrip("/") or "index.html"
    root_real = web_root.resolve()
    candidate = (root_real / rel).resolve()
    if not candidate.is_relative_to(root_real) or not candidate.is_file():
        return None
    ctype = mimetypes.guess_type(str(candidate))[0] or "application/octet-stream"
    try:
        return 200, ctype, candidate.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return 415, "application/json", json.dumps({"error": "binary resource not supported over json get"})


def make_handler(web_root: Path, hub: OffloadHub):
    class OffloadHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(web_root), **kwargs)

        def log_message(self, format, *args):  # noqa: A002
            return

        def _send_ws_handshake(self) -> WsClient | None:
            key = self.headers.get("Sec-WebSocket-Key")
            if not key:
                self.send_error(400, "missing Sec-WebSocket-Key")
                return None
            accept = ws_accept_key(key)
            resp = (
                "HTTP/1.1 101 Switching Protocols\r\n"
                "Upgrade: websocket\r\n"
                "Connection: Upgrade\r\n"
                f"Sec-WebSocket-Accept: {accept}\r\n\r\n"
            ).encode("ascii")
            client = WsClient(sock=self.connection, path=urllib.parse.urlsplit(self.path).path)
            if not client.send_bytes(resp):
                return None
            return client

        def _serve_ws_status(self, client: WsClient) -> None:
            if not client.send_json({"type": "viewer-count", "total": hub.client_count()}):
                return
            self.connection.settimeout(0.5)
            rx_buf = bytearray()
            while True:
                try:
                    _fin, opcode, payload = recv_ws_frame(self.connection, rx_buf)
                except TimeoutError:
                    continue
                except (EOFError, OSError, ValueError):
                    break
                if opcode == WS_OP_PING:
                    if not client.send_bytes(encode_ws_frame(WS_OP_PONG, payload)):
                        break
                elif opcode == WS_OP_CLOSE:
                    client.send_bytes(encode_ws_frame(WS_OP_CLOSE, payload[:2]))
                    break
                elif opcode == WS_OP_TEXT:
                    try:
                        msg = json.loads(payload.decode("utf-8"))
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        continue
                    if isinstance(msg, dict) and msg.get("type") == "get":
                        res = resolve_get_resource(web_root, hub, str(msg.get("path", "")))
                        status, ctype, body = res if res else (404, "text/plain", "not found")
                        client.send_json({
                            "type": "response",
                            "id": msg.get("id"),
                            "status": status,
                            "contentType": ctype,
                            "body": body,
                        })

        def _serve_ws_stream(self, client: WsClient) -> None:
            hub.register_ws(client)
            rx_buf = bytearray()
            frag_chunks: list[bytes] = []
            try:
                if not client.send_json({"type": "ready", "status": 200}):
                    return
                self.connection.settimeout(0.5)
                while True:
                    try:
                        fin, opcode, payload = recv_ws_frame(self.connection, rx_buf)
                    except TimeoutError:
                        continue
                    except (EOFError, OSError, ValueError):
                        break
                    if opcode == WS_OP_PING:
                        if not client.send_bytes(encode_ws_frame(WS_OP_PONG, payload)):
                            break
                        continue
                    if opcode == WS_OP_PONG:
                        continue
                    if opcode == WS_OP_CLOSE:
                        client.send_bytes(encode_ws_frame(WS_OP_CLOSE, payload[:2]))
                        break
                    if opcode in (WS_OP_TEXT, WS_OP_CONT):
                        frag_chunks.append(payload)
                        if not fin:
                            continue
                        full_payload = b"".join(frag_chunks)
                        frag_chunks.clear()
                    else:
                        continue

                    try:
                        msg = json.loads(full_payload.decode("utf-8"))
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        continue
                    if not isinstance(msg, dict):
                        continue
                    mtype = msg.get("type")
                    if mtype == "subscribe":
                        hub.set_subscribed(client, True)
                        if not client.send_json({"type": "stream-open"}):
                            break
                    elif mtype == "unsubscribe":
                        hub.set_subscribed(client, False)
                    elif mtype == "ping":
                        if not client.send_json({"type": "pong"}):
                            break
                    elif mtype == "get":
                        res = resolve_get_resource(web_root, hub, str(msg.get("path", "")))
                        status, ctype, body = res if res else (404, "text/plain", "not found")
                        if not client.send_json({
                            "type": "response",
                            "id": msg.get("id"),
                            "status": status,
                            "contentType": ctype,
                            "body": body,
                        }):
                            break
            finally:
                hub.unregister_ws(client)

        def do_GET(self):  # noqa: N802
            req_path = urllib.parse.urlsplit(self.path).path
            if (req_path == "/radar-ws" or req_path.startswith("/radar-ws/")) and \
               self.headers.get("Upgrade", "").lower() == "websocket":
                client = self._send_ws_handshake()
                if client is None:
                    return
                if req_path in ("/radar-ws/status", "/radar-ws/viewer-count"):
                    self._serve_ws_status(client)
                else:
                    self._serve_ws_stream(client)
                return

            if req_path in ("/healthz", "/offload/state.json", "/cfxf/snapshot.json",
                            "/hwbp/samples.json", "/offload/udp.json", "/api/worker/online"):
                res = resolve_get_resource(web_root, hub, req_path)
                status, ctype, body_text = res if res else (404, "application/json", '{"error":"not found"}')
                raw = body_text.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return

            super().do_GET()

    return OffloadHandler


def ensure_loopback(host: str) -> str:
    stripped = host.strip()
    if stripped.startswith("[") and stripped.endswith("]"):
        stripped = stripped[1:-1]
    addr = ipaddress.ip_address("127.0.0.1") if stripped == "localhost" else ipaddress.ip_address(stripped)
    if not addr.is_loopback:
        raise ValueError(f"refusing non-loopback bind: {host}")
    return str(addr)


def start_server(web_root: Path, host: str = "127.0.0.1", port: int = 0) -> tuple[ThreadingHTTPServer, OffloadHub]:
    safe_host = ensure_loopback(host)
    addr = ipaddress.ip_address(safe_host)
    hub = OffloadHub()

    class LoopbackOffloadServer(ThreadingHTTPServer):
        address_family = socket.AF_INET6 if addr.version == 6 else socket.AF_INET
        allow_reuse_address = True
        daemon_threads = True

    srv = LoopbackOffloadServer((safe_host, port), make_handler(web_root, hub))
    return srv, hub


def drain_unix_socket(sock_path: Path, hub: OffloadHub, stop_event: threading.Event) -> None:
    if sock_path.exists():
        sock_path.unlink()
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
        listener.bind(str(sock_path))
        sock_path.chmod(0o600)
        listener.listen(8)
        listener.settimeout(0.5)
        try:
            while not stop_event.is_set():
                try:
                    conn, _ = listener.accept()
                except TimeoutError:
                    continue
                except OSError:
                    break
                with conn:
                    conn.settimeout(0.5)
                    while not stop_event.is_set():
                        try:
                            frame = read_frame(conn)
                        except TimeoutError:
                            continue
                        except (ValueError, OSError):
                            break
                        if frame is None:
                            break
                        try:
                            hub.ingest(frame)
                        except (ValueError, UnicodeDecodeError, json.JSONDecodeError, OSError):
                            break
        finally:
            if sock_path.exists():
                try:
                    sock_path.unlink()
                except OSError:
                    pass


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--web-root", type=Path, default=Path(".tmp/tool-audit/radar-pages"))
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=18080)
    ap.add_argument("--unix-sock", type=Path, help="Local pathname AF_UNIX listener for incoming framed data")
    args = ap.parse_args()

    srv, hub = start_server(args.web_root.resolve(), args.host, args.port)
    stop_event = threading.Event()
    t_unix = None
    if args.unix_sock:
        t_unix = threading.Thread(target=drain_unix_socket, args=(args.unix_sock, hub, stop_event), daemon=True)
        t_unix.start()
    bind_host = f"[{srv.server_address[0]}]" if ":" in str(srv.server_address[0]) else str(srv.server_address[0])
    print(json.dumps({"listening": f"http://{bind_host}:{srv.server_address[1]}/"}), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop_event.set()
        if t_unix is not None:
            t_unix.join(timeout=2.0)
        srv.shutdown()
        srv.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
