"""Real Linux namespace smoke; not Android SELinux or radio-runtime evidence."""
import os
import pathlib
import socket
import sys

proc = pathlib.Path('/proc')
parent_ids = sys.argv[1:4]
for ns, old in zip(('pid', 'net', 'mnt'), parent_ids):
    new = os.readlink(proc / 'self/ns' / ns)
    assert old != new, (ns, old, new)
    print(f'{ns}: {old} -> {new}', flush=True)
assert os.getpid() == 1
assert os.getuid() == int(sys.argv[5]), 'payload UID differs from explicit smoke identity'
assert os.readlink(proc / 'self/ns/pid') == os.readlink(proc / '1/ns/pid')
status = (proc / 'self/status').read_text()
for line in status.splitlines():
    if line.startswith(('CapInh:', 'CapPrm:', 'CapEff:', 'CapBnd:', 'CapAmb:')):
        assert int(line.split()[1], 16) == 0, line
assert 'NoNewPrivs:\t1' in status
assert socket.if_nameindex() == [(1, 'lo')]
port = int(sys.argv[4])
tcp = (proc / 'net/tcp').read_text()
assert f':{port:04X} ' not in tcp, 'host socket visible in new netns'
smaps = (proc / 'self/smaps').read_text()
assert 'Private_Dirty:' in smaps and 'Anonymous:' in smaps
parts = rss = count = 0
for line in smaps.splitlines():
    if line and line.split()[0].count('-') == 1 and ':' not in line.split()[0]:
        if count:
            assert rss == parts
        rss = parts = 0
    elif line.startswith('Rss:'):
        rss = int(line.split()[1]); count += 1
    elif line.startswith(('Private_Clean:', 'Private_Dirty:', 'Shared_Clean:', 'Shared_Dirty:')):
        parts += int(line.split()[1])
assert count and rss == parts
print('HOST_NAMESPACE_SMOKE_PASS (real unshare; no Android policy/runtime claim)', flush=True)
