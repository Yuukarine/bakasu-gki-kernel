#!/usr/bin/env python3
"""AOSP-only exact BakaSU/SUSFS integration. No Oplus patches or exceptions."""
import argparse
import pathlib
import re
import sys
from gki_profiles import ROOT, profile, require, run
from prepare_profile_sources import fetch



def verify_nolog_compat(text):
    # Gate only: never rewrite upstream C or enable logging to hide a compile failure.
    block = re.search(r'#ifdef CONFIG_KSU_SUSFS_ENABLE_LOG\n(.*?)#else\n(.*?)#endif', text, re.S)
    require(block is not None, 'SUSFS no-log macro contract not recognized')
    required = set(re.findall(r'\b(SUSFS_LOG[A-Z_]+)\(', text[block.end():]))
    disabled = set(re.findall(r'^#define (SUSFS_LOG[A-Z_]+)\(', block.group(2), re.M))
    require(required <= disabled, 'upstream SUSFS no-log build unsupported: missing disabled macro(s): '
            + ','.join(sorted(required - disabled)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('profile')
    ap.add_argument('--source', required=True)
    ns = ap.parse_args()
    p = profile(ns.profile)
    require(p['route'] == 'aosp' and p['patches']['qualified'], 'branch-specific patch stack not yet qualified')
    src = pathlib.Path(ns.source).resolve()
    require(run('git', '-C', src, 'rev-parse', 'HEAD').strip() == p['source']['commit'], 'source mismatch')
    require(not run('git', '-C', src, 'status', '--porcelain').strip(), 'integration requires pristine source')
    base = ROOT / '.tmp/multi-gki-build'
    for name in ('bakasu', 'susfs'):
        fetch(p['patches'][name], base / name)
    susfs = base / 'susfs/kernel_patches'
    patch = susfs / p['patches']['patch']
    verify_nolog_compat((susfs / 'fs/susfs.c').read_text())
    # No fuzz, offset reconciliation, or ignored failure. A moved baseline must
    # be consciously requalified, never silently inherit another branch's hooks.
    run('git', '-C', src, 'apply', '--check', patch)
    run('git', '-C', src, 'apply', patch)
    for folder in ('fs', 'include/linux'):
        for path in (susfs / folder).glob('*'):
            if path.is_file():
                import shutil
                shutil.copy2(path, src / folder / path.name)
    (src / 'drivers/kernelsu').symlink_to(base / 'bakasu/kernel', target_is_directory=True)
    with (src / 'drivers/Makefile').open('a') as f:
        f.write('\nobj-$(CONFIG_KSU) += kernelsu/\n')
    with (src / 'drivers/Kconfig').open('a') as f:
        f.write('\nsource "drivers/kernelsu/Kconfig"\n')
    print('AOSP STACK: integrated pinned upstream stack; zero-CRC and QEMU gates remain mandatory')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError) as error:
        print('AOSP STACK: FAIL: ' + str(error), file=sys.stderr)
        sys.exit(1)
