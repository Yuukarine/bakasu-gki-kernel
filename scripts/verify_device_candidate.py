#!/usr/bin/env python3
"""Discovery descriptors are deliberately not buildable profiles or evidence."""
import argparse
import json
import pathlib
import re
import sys
from gki_profiles import require


def candidate(path):
    p = json.loads(pathlib.Path(path).read_text())
    require(p['schema'] == 'device-discovery-1', 'invalid discovery schema')
    require(p['route'] in ('pixel', 'oplus'), 'invalid discovery route')
    require(p['state'] == 'BLOCKED' and p['blockers'], 'discovery cannot claim qualification')
    require(not any('samsung' in str(p.get(key, '')).casefold() for key in
                    ('id', 'devices', 'manufacturer', 'brand', 'hardware', 'source')), 'Samsung excluded')
    if p['source'] is not None:
        require(p['source']['url'].startswith('https://'), 'official source URL required')
        require(re.fullmatch('[0-9a-f]{40}', p['source']['commit']), 'exact source/manifest SHA required')
    require(p['baseline_protected_required'] and p['consumer_baseline_required'], 'device ABI requirements missing')
    return p


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('descriptor')
    ap.add_argument('--build-ready', action='store_true')
    ns = ap.parse_args()
    try:
        p = candidate(ns.descriptor)
        require(not ns.build_ready, 'BLOCKED: ' + '; '.join(p['blockers']))
        print('DISCOVERY VALID: ' + p['id'] + '; NOT BUILD/RELEASE EVIDENCE')
    except (ValueError, KeyError, OSError) as e:
        print(str(e), file=sys.stderr)
        sys.exit(1)
