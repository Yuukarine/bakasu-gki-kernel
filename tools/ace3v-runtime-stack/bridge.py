#!/usr/bin/env python3
"""One-shot, localhost-only transport for a fixed self-diagnostic snapshot.

Never starts a phone process, accepts a target/payload, opens public listeners,
loads SELinux policy or saves device identifiers. No third-party tool adapters.
"""
import argparse
import ipaddress
import json
import re
import socket
import subprocess
import sys

NAME = 'ace3v_diagnostics_v1'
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
    if data['transport'] not in ('stdout', 'unix-abstract'):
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


def fetch(serial, port):
    adb = ['adb', '-s', serial]
    local = 'tcp:' + str(port)
    created = False
    def owned():
        entries = [line.split() for line in command(adb + ['forward', '--list']).splitlines()]
        return [serial, local, 'localabstract:' + NAME] in entries
    try:
        command(adb + ['forward', '--no-rebind', local, 'localabstract:' + NAME])
        created = True
        if not owned():
            raise RuntimeError('forward ownership not established')
        check_loopback(command(['ss', '-H', '-ltn']), port)
        with socket.create_connection(('127.0.0.1', port), timeout=5) as connection:
            raw = bytearray()
            while True:
                chunk = connection.recv(min(4096, LIMIT + 1 - len(raw)))
                if not chunk:
                    break
                raw.extend(chunk)
                if len(raw) > LIMIT:
                    raise ValueError('snapshot size limit')
        data = decode(bytes(raw))
        if data['transport'] != 'unix-abstract':
            raise ValueError('unexpected remote transport')
        return data
    finally:
        if created:
            if not owned():
                raise RuntimeError('forward ownership changed; foreign mapping left untouched')
            command(adb + ['forward', '--remove', local])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='mode', required=True)
    remote = sub.add_parser('fetch', help='read one already-started self collector; remove forward on exit')
    remote.add_argument('--serial', required=True)
    remote.add_argument('--port', type=int, default=28761)
    local = sub.add_parser('verify', help='verify a local self snapshot; no device access')
    local.add_argument('file')
    args = parser.parse_args()
    try:
        if args.mode == 'fetch':
            if not re.fullmatch(r'[A-Za-z0-9._:-]{1,128}', args.serial) or not 1024 <= args.port <= 65535:
                raise ValueError('invalid serial/port')
            data = fetch(args.serial, args.port)
        else:
            with open(args.file, 'rb') as stream:
                data = decode(stream.read(LIMIT + 1))
        print(json.dumps(data, indent=2))
        return 0
    except (OSError, ValueError, TypeError, KeyError, RuntimeError) as exc:
        # Fixed diagnostic messages only. Never echo raw input/file/serial.
        print('DIAGNOSTIC_FAIL: ' + (str(exc) if isinstance(exc, RuntimeError) else 'invalid or unavailable self snapshot'), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
