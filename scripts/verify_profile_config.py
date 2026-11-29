#!/usr/bin/env python3
"""Run the same immutable Kconfig/KMI checks before compilation and at release."""
import argparse
import sys
from gki_profiles import ROOT, config_baseline_gate, profile, run


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('profile')
    ap.add_argument('--config', required=True)
    ap.add_argument('--stock', required=True)
    ns = ap.parse_args()
    p = profile(ns.profile)
    config_baseline_gate(p, ns.config, ns.stock)
    run(ROOT / 'tools/ktool/target/release/ktool', 'verify-kconfig', '--config', ns.config,
        '--branch', 'aosp-gki-gendwarf' if p['kmi'] == 'android16-6.12' else 'aosp-gki', '--fragments', ROOT / 'configs')
    print('PRECOMPILE KCONFIG/KMI: PASS')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as error:
        print('PRECOMPILE KCONFIG/KMI: FAIL: ' + str(error), file=sys.stderr)
        sys.exit(1)
