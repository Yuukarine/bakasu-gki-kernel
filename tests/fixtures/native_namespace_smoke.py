#!/usr/bin/env python3
"""Inside native launcher's real namespaces. Never modifies host resources."""
import errno
import fcntl
import json
import os
import pathlib
import socket
import sys

old = json.loads(sys.argv[1])
for name, value in old.items():
    assert os.readlink('/proc/self/ns/' + name) != value, name
assert os.getpid() == 2
assert pathlib.Path('/proc/1/comm').read_text().strip().startswith('ace3v')
assert pathlib.Path('/proc/sys/kernel/hostname').read_text().strip() == 'ace3v-diag'
status = pathlib.Path('/proc/self/status').read_text().splitlines()
for key in ['CapInh', 'CapPrm', 'CapEff', 'CapBnd', 'CapAmb']:
    assert int(next(l.split(':', 1)[1].strip() for l in status if l.startswith(key + ':')), 16) == 0
assert 'NoNewPrivs:\t1' in status
assert os.getcwd() == '/tmp'
vfs = os.statvfs('/tmp')
assert vfs.f_blocks * vfs.f_frsize <= 16 * 1024 * 1024
assert vfs.f_files <= 4096
assert all(line.split(':')[0].strip() == 'lo' for line in pathlib.Path('/proc/net/dev').read_text().splitlines()[2:])
with socket.socket() as s:
    s.settimeout(1)
    assert s.connect_ex(('127.0.0.1', int(sys.argv[2]))) != 0
fd = int(os.environ['ACE3V_SNAPSHOT_FD'])
assert fd == 3
assert os.read(fd, 100) == b'cooperative offline snapshot\n'
assert fcntl.fcntl(fd, fcntl.F_GET_SEALS) & 15 == 15
try:
    os.pwrite(fd, b'X', 0)
except OSError as e:
    assert e.errno == errno.EPERM
else:
    raise AssertionError('sealed snapshot accepted writes')
for fdname in os.listdir('/proc/self/fd'):
    try:
        target = os.readlink('/proc/self/fd/' + fdname)
    except FileNotFoundError:
        continue
    assert not target.startswith('socket:'), (fdname, target)
pathlib.Path('/tmp/native-cleanup-proof').write_text('namespace local only')
print('NATIVE_NAMESPACE_SMOKE_PASS (6 namespaces, sealed FD3, no inherited socket, bounded tmpfs, zero caps)')
