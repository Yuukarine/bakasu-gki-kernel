#!/usr/bin/env python3
"""AOSP-only exact BakaSU/SUSFS integration. No Oplus patches or exceptions."""
import argparse
import pathlib
import re
import sys
from gki_profiles import ROOT, profile, require, run
from prepare_profile_sources import fetch



def nolog_contract(text):
    blocks = list(re.finditer(
        r'^#ifdef CONFIG_KSU_SUSFS_ENABLE_LOG\n'
        r'(?P<on>(?:(?!^#(?:if|else|endif)).)*?)^#else\n'
        r'(?P<off>(?:(?!^#(?:if|else|endif)).)*?)^#endif',
        text, re.M | re.S))
    require(len(blocks) == 1, 'SUSFS no-log macro contract not recognized')
    block = blocks[0]
    require(not re.search(r'^\s*#\s*(?:if|else|endif)', block.group('on') + block.group('off'), re.M),
            'nested SUSFS no-log contract unsupported')
    definitions = re.findall(r'^#define (SUSFS_LOG[A-Z_]+)\(([^)]+)\)[^\n]*$',
                             block.group('on'), re.M)
    enabled = dict(definitions)
    require(enabled and len(enabled) == len(definitions), 'duplicate/empty SUSFS log definitions')
    for signature in enabled.values():
        require(re.fullmatch(r'[A-Za-z_]\w*(?:,\s*(?:[A-Za-z_]\w*|\.\.\.))*', signature),
                'unsupported SUSFS log signature')
    callers = set(re.findall(r'\b(SUSFS_LOG[A-Z_]+)\s*\(', text[block.end():]))
    require(callers <= enabled.keys(), 'undefined enabled SUSFS macro: ' + ','.join(sorted(callers - enabled.keys())))
    return block, enabled


def verify_nolog_compat(text):
    block, enabled = nolog_contract(text)
    disabled = dict(re.findall(r'^#define (SUSFS_LOG[A-Z_]+)\(([^)]+)\)\s*do \{\} while \(0\)$',
                               block.group('off'), re.M))
    require(enabled == disabled, 'SUSFS no-log macro signature/no-op mismatch: '
            + ','.join(sorted(k for k in enabled if disabled.get(k) != enabled[k])))


def repair_nolog_fallbacks(text):
    """AOSP copy only: repair missing no-log definitions, never the enabled hooks."""
    block, enabled = nolog_contract(text)
    # Refuse unknown disabled behavior rather than silently replacing real code.
    for line in block.group('off').splitlines():
        if not line.strip():
            continue
        match = re.fullmatch(r'#define (SUSFS_LOG[A-Z_]+)\(([^)]+)\)\s*(do \{\} while \(0\))?\s*', line)
        require(match is not None and enabled.get(match[1]) == match[2],
                'unknown SUSFS disabled logging behavior')
    fallback = ''.join(f'#define {name}({signature}) do {{}} while (0)\n'
                       for name, signature in enabled.items())
    repaired = text[:block.start('off')] + fallback + text[block.end('off'):]
    verify_nolog_compat(repaired)
    return repaired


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
    # Patch only the copied AOSP file; the pinned upstream cache and Oplus
    # integration remain byte-for-byte unchanged. Logging stays disabled.
    repaired_susfs = repair_nolog_fallbacks((susfs / 'fs/susfs.c').read_text())
    # No fuzz, offset reconciliation, or ignored failure. A moved baseline must
    # be consciously requalified, never silently inherit another branch's hooks.
    run('git', '-C', src, 'apply', '--check', patch)
    run('git', '-C', src, 'apply', patch)
    for folder in ('fs', 'include/linux'):
        for path in (susfs / folder).glob('*'):
            if path.is_file():
                import shutil
                shutil.copy2(path, src / folder / path.name)
    (src / 'fs/susfs.c').write_text(repaired_susfs)
    verify_nolog_compat((src / 'fs/susfs.c').read_text())
    print('AOSP SUSFS: complete signature-matched no-log fallbacks; CONFIG_KSU_SUSFS_ENABLE_LOG unchanged')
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
