#!/usr/bin/env python3
"""Re-execute binary/config/ABI/package gates from a same-run release bundle."""
import argparse
import json
import pathlib
import shutil
import sys
from gki_profiles import ROOT, local_path, profile, release_gate, require, run


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--profile', required=True)
    ap.add_argument('--bundle', required=True)
    ap.add_argument('--channel', required=True, choices=('stable', 'beta', 'ci-verified'))
    ns = ap.parse_args()
    p = profile(ns.profile)
    p['_path'] = ns.profile
    bundle = pathlib.Path(ns.bundle).resolve()
    report = json.loads((bundle / 'report.json').read_text())
    require(report['repository_commit'] == run('git', '-C', ROOT, 'rev-parse', 'HEAD').strip(), 'wrong build repository revision')
    runtime = ROOT / p['runtime_evidence']['path'] if p.get('runtime_evidence') else None
    release_gate(p, report, bundle, ns.channel, runtime)
    target = bundle.parent / 'rechecked-release-evidence'
    require(not target.exists(), 'recheck output already exists')
    args = ['python3', ROOT / 'scripts/verify_build_profile.py', '--profile', ns.profile,
            '--output', target]
    for option, name in (('image', 'Image'), ('config', 'kernel.config'), ('stock', 'stock.symvers'),
                         ('stock-config', 'stock.config'), ('built', 'built.symvers'), ('zip', 'kernel.zip')):
        args.extend(['--' + option, local_path(bundle, name)])
    if p['route'] == 'aosp':
        args.extend(['--qemu-log', local_path(bundle, 'qemu.log')])
    else:
        for option, name in (('protected', 'protected.txt'), ('baseline-protected', 'baseline-protected.txt'),
                             ('integration-log', 'integration.log')):
            args.extend(['--' + option, local_path(bundle, name)])
    print(run(*args))
    fresh = json.loads((target / 'report.json').read_text())
    release_gate(p, fresh, target, ns.channel, runtime)
    shutil.copy2(target / 'report.json', bundle / 'report.json')
    print('RELEASE POLICY: PASS (' + ns.channel + '; five gates re-executed)')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as error:
        print('RELEASE POLICY: FAIL: ' + str(error), file=sys.stderr)
        sys.exit(1)
