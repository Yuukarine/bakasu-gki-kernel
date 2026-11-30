#!/usr/bin/env python3
"""Loopback-only snapshot/framed data transport; never executes received data.

No phone process startup, public listener, policy loading or device-ID storage.
"""
import argparse
from contextlib import contextmanager
import os
import select
import signal
import struct
import threading
import time
import ipaddress
import json
import re
import socket
import subprocess
import sys

NAME = 'ace3v_diagnostics_v1'
STREAM_NAME = 'ace3v_stream_v1'
LIMIT = 65536
SMAPS = {'Rss', 'Shared_Clean', 'Shared_Dirty', 'Private_Clean', 'Private_Dirty', 'Anonymous'}


def no_duplicates(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError('duplicate JSON key')
        out[key] = value
    return out


def validate(data):
    expected = {'schema', 'scope', 'uid', 'pid', 'page_size', 'transport', 'namespaces',
                'memfd', 'smaps', 'self_maps', 'selinux_context', 'selinux_enforce',
                'audit_delivery', 'network_functionality'}
    if not isinstance(data, dict) or set(data) != expected:
        raise ValueError('unexpected snapshot schema')
    if type(data['schema']) is not int or data['schema'] != 1 or data['scope'] != 'self-only':
        raise ValueError('snapshot is not self-only')
    for key in ('uid', 'pid', 'page_size'):
        if type(data[key]) is not int or data[key] < (0 if key == 'uid' else 1):
            raise ValueError('invalid identity/page field')
    if data['transport'] not in ('stdout', 'unix-abstract', 'unix-framed-memfd'):
        raise ValueError('invalid transport')
    ns = data['namespaces']
    if not isinstance(ns, dict) or set(ns) != {'pid', 'net', 'mnt'}:
        raise ValueError('invalid namespace fields')
    for name, value in ns.items():
        if set(value) != {'errno', 'value'} or type(value['errno']) is not int:
            raise ValueError('invalid namespace status')
        if value['errno'] != 0 or not re.fullmatch(name + r':\[\d+\]', value['value']):
            raise ValueError('namespace read failed')
    memfd = data['memfd']
    if (memfd != {'errno': 0, 'sealed': True, 'negative_write_denied': True}
            or type(memfd['sealed']) is not bool or type(memfd['negative_write_denied']) is not bool):
        raise ValueError('memfd positive/negative control failed')
    smaps = data['smaps']
    if set(smaps) != {'errno', 'unit', 'values'} or smaps['errno'] != 0 or smaps['unit'] != 'kB':
        raise ValueError('smaps read failed')
    counters = smaps['values']
    if set(counters) != SMAPS or any(type(v) is not int or v < 0 for v in counters.values()):
        raise ValueError('invalid smaps counters')
    if counters['Rss'] != sum(counters[k] for k in ('Shared_Clean', 'Shared_Dirty', 'Private_Clean', 'Private_Dirty')):
        raise ValueError('smaps sample RSS accounting mismatch; preserve raw sample')
    if data['self_maps'] != {'errno': 0, 'uprobes_present': False}:
        raise ValueError('self maps unavailable or contains uprobes; no hiding attempted')
    for key in ('selinux_context', 'selinux_enforce'):
        value = data[key]
        if set(value) != {'errno', 'value'} or type(value['errno']) is not int or value['errno'] < 0:
            raise ValueError('invalid SELinux observation')
        if not isinstance(value['value'], str) or len(value['value']) > 255:
            raise ValueError('invalid SELinux text')
    if data['audit_delivery'] != 'UNVERIFIED' or data['network_functionality'] != 'UNVERIFIED':
        raise ValueError('unsupported audit/network proof claim')
    return data


def decode(raw):
    if len(raw) > LIMIT:
        raise ValueError('snapshot size limit')
    return validate(json.loads(raw, object_pairs_hook=no_duplicates))


def command(args):
    # Do not put serials or raw adb/ss output in diagnostics.
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError('host dependency unavailable or timed out') from exc
    if result.returncode:
        raise RuntimeError('host transport command failed (device details omitted)')
    return result.stdout


def check_loopback(text, port):
    endpoints = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 5:
            continue
        address = parts[3]
        host, sep, endpoint_port = address.rpartition(':')
        if sep and endpoint_port == str(port):
            endpoints.append(host.strip('[]'))
    if not endpoints:
        raise RuntimeError('forward listener not observed')
    for host in endpoints:
        try:
            address = ipaddress.ip_address(host)
        except ValueError as exc:
            raise RuntimeError('unrecognized listener bind') from exc
        if not address.is_loopback:
            raise RuntimeError('refusing non-loopback host listener')


class Stopped(Exception):
    def __init__(self, signum):
        self.signum = signum


@contextmanager
def signal_stop():
    # Defer interruption until setup commands finish, so a successful forward
    # cannot be orphaned between subprocess completion and ownership recording.
    stop = threading.Event()
    received = []
    def handler(signum, _frame):
        received.append(signum)
        stop.set()
    old = {sig: signal.signal(sig, handler) for sig in (signal.SIGINT, signal.SIGTERM)}
    try:
        yield stop, received
    finally:
        for sig, previous in old.items():
            signal.signal(sig, previous)


@contextmanager
def forwarded(serial, port, name):
    adb = ['adb', '-s', serial]
    local = 'tcp:' + str(port)
    remote = 'localabstract:' + name
    created = False
    def owned():
        entries = [line.split() for line in command(adb + ['forward', '--list']).splitlines()]
        return [serial, local, remote] in entries
    try:
        command(adb + ['forward', '--no-rebind', local, remote])
        created = True
        if not owned():
            raise RuntimeError('forward ownership not established')
        check_loopback(command(['ss', '-H', '-ltn']), port)
        yield
    finally:
        if created:
            if not owned():
                raise RuntimeError('forward ownership changed; foreign mapping left untouched')
            command(adb + ['forward', '--remove', local])


def fetch(serial, port, stop=None):
    with forwarded(serial, port, NAME):
        if stop is not None and stop.is_set():
            return None
        with socket.create_connection(('127.0.0.1', port), timeout=5) as connection:
            connection.settimeout(0.1)
            deadline = time.monotonic() + 5
            raw = bytearray()
            while True:
                if stop is not None and stop.is_set():
                    return None
                if time.monotonic() > deadline:
                    raise RuntimeError('snapshot receive timeout')
                try:
                    chunk = connection.recv(min(4096, LIMIT + 1 - len(raw)))
                except socket.timeout:
                    continue
                if not chunk:
                    break
                raw.extend(chunk)
                if len(raw) > LIMIT:
                    raise ValueError('snapshot size limit')
        data = decode(bytes(raw))
        if data['transport'] != 'unix-abstract':
            raise ValueError('unexpected remote transport')
        return data


class Frame:
    """One u32 big-endian length + opaque bytes, bounded before forwarding."""
    def __init__(self):
        self.data = bytearray()
        self.goal = 4
        self.sent = 0
        self.eof = False

    @property
    def complete(self):
        return len(self.data) == self.goal

    def read(self, fd):
        chunk = os.read(fd, self.goal - len(self.data))
        if not chunk:
            if self.data:
                raise ValueError('truncated frame')
            self.eof = True
        else:
            self.data.extend(chunk)
            if len(self.data) == 4 and self.goal == 4:
                size, = struct.unpack('!I', self.data)
                if size > LIMIT:
                    raise ValueError('frame size limit')
                self.goal = size + 4

    def write(self, fd):
        count = os.write(fd, memoryview(self.data)[self.sent:])
        if count == 0:
            raise RuntimeError('stream write failed')
        self.sent += count
        if self.sent == len(self.data):
            self.__init__()


def relay(connection, input_fd, output_fd, stop, idle=30):
    """Full duplex with at most one frame buffered per direction; half-close EOF.

    Descriptors are borrowed. Restore their blocking modes even on disconnect.
    Nothing parses, evaluates, logs or executes the opaque frame contents.
    """
    outgoing, incoming = Frame(), Frame()
    peer = connection.fileno()
    descriptors = set((input_fd, output_fd, peer))
    modes = {fd: os.get_blocking(fd) for fd in descriptors}
    last = time.monotonic()
    shut = False
    try:
        for fd in descriptors:
            os.set_blocking(fd, False)
        while not stop.is_set():
            if outgoing.eof and not shut:
                connection.shutdown(socket.SHUT_WR)
                shut = True
            if outgoing.eof and incoming.eof:
                return
            reads, writes = [], []
            if not outgoing.eof and not outgoing.complete:
                reads.append(input_fd)
            if not incoming.eof and not incoming.complete:
                reads.append(peer)
            if outgoing.complete:
                writes.append(peer)
            if incoming.complete:
                writes.append(output_fd)
            readable, writable, _ = select.select(reads, writes, [], 0.1)
            if time.monotonic() - last > idle:
                raise RuntimeError('stream idle timeout')
            for fd, frame in ((input_fd, outgoing), (peer, incoming)):
                if fd in readable:
                    try:
                        frame.read(fd)
                    except BlockingIOError:
                        continue
                    last = time.monotonic()
            for fd, frame in ((peer, outgoing), (output_fd, incoming)):
                if fd in writable:
                    try:
                        frame.write(fd)
                    except BlockingIOError:
                        continue
                    last = time.monotonic()
    finally:
        for fd, blocking in modes.items():
            os.set_blocking(fd, blocking)


def stream(serial, port, stop):
    with forwarded(serial, port, STREAM_NAME):
        if stop.is_set():
            return
        with socket.create_connection(('127.0.0.1', port), timeout=5) as connection:
            relay(connection, sys.stdin.fileno(), sys.stdout.fileno(), stop)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='mode', required=True)
    remote = sub.add_parser('fetch', help='read one already-started self collector; remove forward on exit')
    remote.add_argument('--serial', required=True)
    remote.add_argument('--port', type=int, default=28761)
    duplex = sub.add_parser('stream', help='relay framed stdin/stdout; data only, no execution')
    duplex.add_argument('--serial', required=True)
    duplex.add_argument('--port', type=int, default=28762)
    local = sub.add_parser('verify', help='verify a local self snapshot; no device access')
    local.add_argument('file')
    args = parser.parse_args()
    try:
        if args.mode in ('fetch', 'stream'):
            if not re.fullmatch(r'[A-Za-z0-9._:-]{1,128}', args.serial) or not 1024 <= args.port <= 65535:
                raise ValueError('invalid serial/port')
            with signal_stop() as (stop, received):
                if args.mode == 'stream':
                    stream(args.serial, args.port, stop)
                else:
                    data = fetch(args.serial, args.port, stop)
                if received:
                    raise Stopped(received[0])
            if args.mode == 'stream':
                return 0
        else:
            with open(args.file, 'rb') as snapshot_file:
                data = decode(snapshot_file.read(LIMIT + 1))
        print(json.dumps(data, indent=2))
        return 0
    except Stopped as exc:
        return 128 + exc.signum
    except (OSError, ValueError, TypeError, KeyError, RuntimeError) as exc:
        # Fixed diagnostic messages only. Never echo raw input/file/serial.
        print('DIAGNOSTIC_FAIL: ' + (str(exc) if isinstance(exc, RuntimeError) else 'invalid or unavailable self snapshot'), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
