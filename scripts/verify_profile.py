#!/usr/bin/env python3
"""Validate a profile or classify a hash-bound five-gate evidence bundle."""
import argparse
import json
import sys
from gki_profiles import profile, release_gate


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('profile')
    parser.add_argument('--report')
    parser.add_argument('--build-ready', action='store_true')
    parser.add_argument('--bundle')
    parser.add_argument('--channel', choices=('stable', 'beta', 'ci-verified'))
    parser.add_argument('--runtime-evidence')
    parser.add_argument('--oplus-env', action='store_true')
    args = parser.parse_args()
    p = profile(args.profile)
    p['_path'] = args.profile
    if args.oplus_env:
        import os
        from gki_profiles import require
        require(p['route'] == 'oplus', 'wrong route')
        for key, value in {'STOCK_UNAME': p['release'], 'SOURCE_REPO': p['source']['url'],
                           'SOURCE_REF': p['source']['commit'], 'MODULES_REF': p['modules']['commit']}.items():
            require(os.environ.get(key) == value, 'Oplus workflow/profile mismatch: ' + key)
    if args.build_ready:
        from gki_profiles import require
        require(p['route'] == 'aosp', 'use preserved Oplus build workflow')
        require(p['abi']['baseline_sha256'] and p['abi']['baseline_url'], 'Google baseline vmlinux.symvers not yet enrolled')
        require(p['abi']['config_url'] and p['abi']['config_sha256'] and p['abi']['stock_symbols'], 'baseline config/count not enrolled')
        require(p['patches']['qualified'], 'branch-specific SUSFS stack not yet qualified')
    if args.channel:
        if not args.report or not args.bundle:
            raise ValueError('Release requires a complete evidence bundle, not caller-supplied PASS flags')
        report = json.loads(open(args.report, encoding='utf-8').read())
        release_gate(p, report, args.bundle, args.channel, args.runtime_evidence)
    print(f"PROFILE CHECK: PASS ({p['id']} route={p['route']} channel={args.channel or 'schema-only'})")


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as error:
        print('PROFILE CHECK: FAIL: ' + str(error), file=sys.stderr)
        sys.exit(1)
