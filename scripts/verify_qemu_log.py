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
    # These are deliberately not fabricated by init. Golden-stack logging can
    # suppress upstream markers; such a build stays blocked until a real runtime
    # read-only verifier is supplied, rather than claiming init from IKCONFIG.
    for pattern in (r'(KernelSU|BakaSU|\bksu\b).*?(init|version|initialized)',
                    r'susfs.*?(init|version|initialized)'):
        if not re.search(pattern, text, re.I):
            raise ValueError('KSU/SUSFS initialization not demonstrated: ' + pattern)
    return 'QEMU ARM64 CHECK: PASS (init completed, KSU/SUSFS initialized, no panic/oops/warning)'


if __name__ == '__main__':
    try:
        print(check(pathlib.Path(sys.argv[1]).read_text(errors='replace')))
    except (ValueError, OSError) as error:
        print('QEMU ARM64 CHECK: FAIL: ' + str(error), file=sys.stderr)
        sys.exit(1)
