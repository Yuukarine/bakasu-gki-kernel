#!/usr/bin/env bash
# Build a host-created, static ARM64 PID 1. No target/phone access.
set -Eeuo pipefail
output=${1:?usage: make_qemu_initramfs.sh OUTPUT}
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
mkdir -p "$root/.tmp"
tmp=$(mktemp -d "$root/.tmp/qemu-init.XXXXXX")
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/root/"{dev,proc,sys}
aarch64-linux-gnu-gcc -static -Os -Wall -Wextra -Werror "$root/tests/fixtures/qemu_init.c" -o "$tmp/root/init"
# Include device nodes in newc without privileged mknod on the host. Kernel
# opens /dev/console before PID1; an empty /dev would lose the init markers.
python3 - "$tmp/root/init" "$output" <<'PYCPIO'
import gzip, pathlib, stat, sys
archive = bytearray()
def add(name, mode, data=b'', major=0, minor=0):
    encoded = name.encode() + b'\0'
    fields = [1, mode, 0, 0, 1, 0, len(data), 0, 0, major, minor, len(encoded), 0]
    archive.extend(b'070701' + ''.join(f'{n:08x}' for n in fields).encode())
    archive.extend(encoded)
    archive.extend(bytes((-len(archive)) % 4))
    archive.extend(data)
    archive.extend(bytes((-len(archive)) % 4))
for name in ('.', 'dev', 'proc', 'sys'):
    add(name, stat.S_IFDIR | 0o755)
add('dev/console', stat.S_IFCHR | 0o600, major=5, minor=1)
add('dev/null', stat.S_IFCHR | 0o666, major=1, minor=3)
add('init', stat.S_IFREG | 0o755, pathlib.Path(sys.argv[1]).read_bytes())
add('TRAILER!!!', 0)
pathlib.Path(sys.argv[2]).write_bytes(gzip.compress(archive, mtime=0))
PYCPIO
