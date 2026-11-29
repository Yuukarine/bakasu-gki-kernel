#!/usr/bin/env python3
"""Host-only Android boot v3/v4 bounds/compression inspection; never flashes."""
import argparse
import gzip
import json
import pathlib
import struct
import subprocess
import sys


def inspect(data):
    if len(data) < 4096 or data[:8] != b'ANDROID!':
        raise ValueError('missing Android boot header')
    kernel, ramdisk, os_version, header_size = struct.unpack_from('<4I', data, 8)
    version = struct.unpack_from('<I', data, 40)[0]
    expected = {3: 1580, 4: 1584}
    if version not in expected or header_size != expected[version] or kernel == 0:
        raise ValueError('invalid boot v3/v4 header/empty kernel')
    align = lambda n: (n + 4095) // 4096 * 4096
    end = 4096 + align(kernel) + align(ramdisk)
    signature = struct.unpack_from('<I', data, 1580)[0] if version == 4 else 0
    if end + signature > len(data):
        raise ValueError('truncated boot image')
    payload = data[4096:4096 + kernel]
    if payload.startswith(b'\x1f\x8b'):
        compression = 'gzip'
        raw = gzip.decompress(payload)
    elif payload.startswith((b'\x04\x22\x4d\x18', b'\x02\x21\x4c\x18')):
        compression = 'lz4-legacy' if payload.startswith(b'\x02\x21\x4c\x18') else 'lz4'
        result = subprocess.run(['lz4', '-d', '-c'], input=payload, capture_output=True)
        if result.returncode:
            raise ValueError('invalid lz4 kernel payload')
        raw = result.stdout
    else:
        compression, raw = 'raw', payload
    if raw is not None and raw[56:60] != b'ARMd':
        raise ValueError('payload lacks ARM64 magic')
    return dict(header_version=version, header_size=header_size, kernel_size=kernel,
                ramdisk_size=ramdisk, os_version=os_version, compression=compression,
                compression_owner='native AK3/magiskboot repack', signature_size=signature)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('boot')
    ap.add_argument('--partition-size', type=int)
    ns = ap.parse_args()
    try:
        data = pathlib.Path(ns.boot).read_bytes()
        if ns.partition_size is not None and len(data) > ns.partition_size:
            raise ValueError('boot exceeds partition size')
        print(json.dumps(inspect(data), sort_keys=True))
    except (ValueError, OSError, EOFError, struct.error) as error:
        print(f'BOOT PAYLOAD CHECK: FAIL: {error}', file=sys.stderr)
        sys.exit(1)
