#!/usr/bin/env python3
"""Execute generated guard against hostile properties and wrong KMI, host only."""
import os
import pathlib
import subprocess
import tempfile
from gki_profiles import ROOT, require
from render_universal_ak3 import PROPERTIES


def verify(installer, p):
    (ROOT / '.tmp').mkdir(exist_ok=True)
    cases = []
    for key in PROPERTIES:
        cases.append((key, 'SaMsUnG', p['release'], False))
    cases += [('', '', '6.1.1-android99-0', False), ('', '', '6.1.1-android14evil-0', False),
              ('all', '', p['release'], False), ('', '', p['release'], True)]
    with tempfile.TemporaryDirectory(dir=ROOT / '.tmp', prefix='staging-guard-') as tmp:
        d = pathlib.Path(tmp)
        (d / 'tools').mkdir()
        (d / 'bin').mkdir()
        (d / 'anykernel.sh').write_text(installer)
        (d / 'tools/ak3-core.sh').write_text("echo CORE_TOUCHED\nsplit_boot() { echo SPLIT; }\nflash_boot() { echo FLASH; }\n")
        (d / 'bin/getprop').write_text('#!/bin/sh\n[ "$EMPTY_PROPERTY" != all ] || exit 0\n'
                                      'if [ "$1" = "$TEST_PROPERTY" ]; then printf "%s" "$TEST_VALUE"; else echo Google; fi\n')
        (d / 'bin/uname').write_text('#!/bin/sh\nprintf "%s\\n" "$TEST_RELEASE"\n')
        for path in (d / 'bin').iterdir():
            path.chmod(0o755)
        for key, value, release, allow in cases:
            env = dict(os.environ, PATH=str(d / 'bin') + ':' + os.environ['PATH'],
                       TEST_PROPERTY=key, TEST_VALUE=value, EMPTY_PROPERTY=key, TEST_RELEASE=release)
            r = subprocess.run(['sh', 'anykernel.sh'], cwd=d, env=env, capture_output=True, text=True)
            require(r.returncode == (0 if allow else 1), f'guard exit mismatch: {key}: {r.stdout} {r.stderr}')
            require(('CORE_TOUCHED' in r.stdout) == allow, 'guard touched core/partition before rejection')
            require(('FLASH' in r.stdout) == allow, 'flash after abort')
    return f'PASS: {len(cases)} executed host cases; 5 Samsung property negatives before core setup; wrong KMI rejected'
