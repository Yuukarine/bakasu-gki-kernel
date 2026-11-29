#!/usr/bin/env python3
"""Exact end-of-init marker plus KSU/SUSFS init evidence, not just a banner."""
import pathlib
import re
import sys


def check(text):
    bad = re.search(r'Kernel panic|Oops:|BUG:|WARNING:|Call trace:|Unknown symbol|disagrees about version', text, re.I)
    if bad:
        raise ValueError('kernel diagnostic: ' + bad.group())
    for token in ('Linux version ', 'KTOOL_INIT_OK', 'KTOOL_POWEROFF'):
        if token not in text:
            raise ValueError('missing QEMU boot evidence: ' + token)
    if 'SUSFS_RUNTIME_FAIL' in text or not re.search(
            r'(KernelSU|BakaSU|\bksu\b).*?(init|version|initialized)', text, re.I):
        raise ValueError('KSU/SUSFS runtime failure or missing KernelSU initialization')
    evidence = re.search(
        r'^SUSFS_RUNTIME_VERSION=v2\.4\.0\r?\n'
        r'SUSFS_RUNTIME_VARIANT=GKI\r?\n'
        r'SUSFS_RUNTIME_FEATURES_BEGIN\r?\n(?P<features>(?:CONFIG_[A-Z0-9_]+\r?\n)+)'
        r'SUSFS_RUNTIME_FEATURES_END\r?\nSUSFS_RUNTIME_PASS status=0 queries=3\r?$', text, re.M)
    reply = re.search(r'^SUSFS_QUERY version_rc=-?\d+ errno=\d+ status=0 features_rc=-?\d+ errno=\d+ status=0 variant_rc=-?\d+ errno=\d+ status=0\r?$', text, re.M)
    if not evidence or not reply:
        raise ValueError('missing successful active SUSFS UAPI queries')
    features = evidence['features'].splitlines()
    for name in ('SUS_PATH', 'SUS_MOUNT', 'SUS_KSTAT', 'SPOOF_UNAME',
                 'SPOOF_CMDLINE_OR_BOOTCONFIG', 'OPEN_REDIRECT', 'SUS_MAP'):
        if 'CONFIG_KSU_SUSFS_' + name not in features:
            raise ValueError('missing runtime feature: ' + name)
    if 'CONFIG_KSU_SUSFS_ENABLE_LOG' in features:
        raise ValueError('SUSFS runtime logging enabled')
    if not text.index('KTOOL_INIT_OK') < reply.start() < evidence.start() < text.index('KTOOL_POWEROFF'):
        raise ValueError('out-of-order SUSFS runtime evidence')
    return 'QEMU ARM64 CHECK: PASS (init completed, KSU initialized, active SUSFS UAPI PASS, no panic/oops/warning)'


if __name__ == '__main__':
    try:
        print(check(pathlib.Path(sys.argv[1]).read_text(errors='replace')))
    except (ValueError, OSError) as error:
        print('QEMU ARM64 CHECK: FAIL: ' + str(error), file=sys.stderr)
        sys.exit(1)
