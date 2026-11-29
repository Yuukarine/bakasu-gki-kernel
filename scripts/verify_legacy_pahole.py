#!/usr/bin/env python3
"""5.10 has no PAHOLE_VERSION Kconfig symbol: verify the actual pinned ELF."""
import argparse
import json
import pathlib
import re
import subprocess
from gki_profiles import profile, require, run, sha


def validate(p, record):
    require(p['route'] == 'aosp' and p['kmi'] == 'android12-5.10', 'legacy pahole gate is 5.10-only')
    require(record['source_commit'] == p['source']['commit'] and
            record['tools_commit'] == p['build_tools']['commit'], 'pahole evidence source/tools mismatch')
    require(record['binary_sha256'] == p['compiler']['pahole_sha256'], 'pahole binary hash mismatch')
    require(record['native_config_symbol'] is False, 'legacy native PAHOLE_VERSION unexpectedly present')
    require(record['native_kconfig_sha256'] == p['compiler']['native_kconfig_sha256'],
            'native Kconfig source hash mismatch')
    command = record['command']
    require(command['argv'][-1:] == ['--version'] and command['exit'] == 0 and
            command['stdout'].strip() == p['compiler']['pahole_text'] and not command['stderr'],
            'actual pinned pahole version not verified')


def capture(p, binary, source):
    binary, source = pathlib.Path(binary).resolve(), pathlib.Path(source).resolve()
    native = (source / 'init/Kconfig').read_text()
    require(not re.search(r'^config PAHOLE_VERSION\b', native, re.M), 'native PAHOLE_VERSION exists')
    commit = run('git', '-C', source, 'rev-parse', 'HEAD').strip()
    r = subprocess.run([str(binary), '--version'], capture_output=True, text=True)
    record = dict(source_commit=commit, tools_commit=p['build_tools']['commit'],
                  native_config_symbol=False, native_kconfig_sha256=sha(source / 'init/Kconfig'),
                  binary_sha256=sha(binary), command=dict(argv=r.args, exit=r.returncode,
                                                       stdout=r.stdout, stderr=r.stderr))
    validate(p, record)
    return record


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--profile', required=True)
    ap.add_argument('--binary', required=True)
    ap.add_argument('--source', required=True)
    ap.add_argument('--output', required=True)
    ns = ap.parse_args()
    record = capture(profile(ns.profile), ns.binary, ns.source)
    out = pathlib.Path(ns.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, indent=2) + '\n')
    print('LEGACY PAHOLE: PASS (actual pinned binary ' + record['command']['stdout'].strip() +
          '; native PAHOLE_VERSION absent; sha256=' + record['binary_sha256'] + ')')
