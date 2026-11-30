#!/usr/bin/env python3
"""Exact experiment enrollment: an exact per-experiment config delta may differ from pinned test-05."""
import argparse
import difflib
import json
import sys
from gki_profiles import ROOT, config_baseline_gate, parse_config, profile, require, sha

PROFILE = ROOT / 'profiles/oplus/ace3v-6.1.118-namespace-exp.yaml'
SCOPE = ROOT / 'profiles/oplus/ace3v-6.1.118-scope-exp.yaml'
SCOPE_ID = 'oplus/ace3v-6.1.118-scope-exp'
SCOPE_PARENT_SHA = 'bed49066382e9110f6ffde9635cd812bc0f7dff2138ccf5c7986e9b1079eeabb'
SCOPE_PARENT_CONFIG_SHA = '9f16d0ac2dda4d78ba9537f72cfc058e89dbaae71095445068fa25287ef8fe9e'
EXP02 = ROOT / 'profiles/oplus/ace3v-6.1.118-namespace-exp02.yaml'
EXP02_DELTA = {'CONFIG_' + k: ['n', 'y'] for k in
               ('PID_NS', 'CGROUP_PIDS', 'SYSVIPC', 'SYSVIPC_SYSCTL', 'SYSVIPC_COMPAT', 'IPC_NS')}


def expected_delta(p):
    if p['id'] == SCOPE_ID:
        return {'CONFIG_PID_NS': ['n', 'y'], 'CONFIG_ACE3V_SCOPE': ['n', 'y']}
    return EXP02_DELTA if p['id'] == 'oplus/ace3v-6.1.118-namespace-exp02' else {'CONFIG_PID_NS': ['n', 'y']}


BASE = ROOT / 'profiles/oplus/ace3v-6.1.118.yaml'
BASE_SHA = '495f4c8f56dfd2359bedf6f4c004f5aae9ddf7a60f8affd6d5b0f21d3ec6e7cf'


def contract(p):
    require(p['id'] in ('oplus/ace3v-6.1.118-namespace-exp', 'oplus/ace3v-6.1.118-namespace-exp02', SCOPE_ID) and p.get('status') == 'experimental', 'not the namespace experiment')
    require(sha(BASE) == BASE_SHA, 'golden profile changed')
    base = profile(BASE)
    require(p['experiment']['baseline_profile_sha256'] == BASE_SHA, 'experiment parent hash mismatch')
    require(p['experiment']['baseline_profile'] == str(BASE.relative_to(ROOT)), 'wrong experiment parent')
    require(p['experiment']['allowed_config_delta'] == expected_delta(p), 'unexpected experiment config delta')
    require(p['experiment']['kind'] == 'transparent-namespaces', 'wrong experiment kind')
    for key in ('route', 'kmi', 'release', 'source', 'modules', 'clang', 'build_tools', 'compiler', 'patches', 'abi', 'oplus', 'packager'):
        require(p[key] == base[key], 'experiment changed golden build input: ' + key)
    if p['id'] == SCOPE_ID:
        import copy
        require(sha(PROFILE) == SCOPE_PARENT_SHA, 'cloak-exp01 parent profile changed')
        expected = copy.deepcopy(profile(PROFILE))
        expected['id'] = SCOPE_ID
        expected['safety']['required']['CONFIG_ACE3V_SCOPE'] = 'y'
        expected['safety']['match_baseline'] += ['CONFIG_CGROUP_PIDS', 'CONFIG_IPC_NS', 'CONFIG_UTS_NS', 'CONFIG_BPF_EVENTS']
        expected['experiment']['allowed_config_delta']['CONFIG_ACE3V_SCOPE'] = ['n', 'y']
        expected['experiment']['package_name'] = 'ace3v-ak3-scope-exp01'
        expected['experiment']['scope_parent'] = {
            'profile': str(PROFILE.relative_to(ROOT)), 'profile_sha256': SCOPE_PARENT_SHA,
            'run': 46350342509, 'config_sha256': SCOPE_PARENT_CONFIG_SHA,
            'allowed_delta': {'CONFIG_ACE3V_SCOPE': ['n', 'y']}}
        expected['experiment']['component'] = 'internal-session-registry-only; no filters or UAPI'
        require(p == expected, 'scope must inherit exact cloak-exp01 build contract')
    require('runtime_evidence' not in p, 'candidate must not inherit hardware proof')
    return p


def check(p, baseline, candidate):
    contract(p)
    cfg = config_baseline_gate(p, candidate, baseline)
    before = parse_config(baseline)
    delta = {key: [before.get(key, 'n'), cfg.get(key, 'n')]
             for key in sorted(set(before) | set(cfg)) if before.get(key, 'n') != cfg.get(key, 'n')}
    require(delta == expected_delta(p), 'unexpected config delta: ' + json.dumps(delta))
    if p['id'] == SCOPE_ID:
        import hashlib
        from pathlib import Path
        # olddefconfig emits unset bools as an extra '# ... is not set' line.
        # Remove only the new symbol; every existing byte must match exp01.
        lines = Path(candidate).read_bytes().splitlines(keepends=True)
        inherited = b''.join(line for line in lines if not line.startswith((b'CONFIG_ACE3V_SCOPE=', b'# CONFIG_ACE3V_SCOPE ')))
        require(hashlib.sha256(inherited).hexdigest() == SCOPE_PARENT_CONFIG_SHA,
                'scope config does not byte-inherit cloak-exp01')
    for flag in ('NAMESPACES', 'PID_NS', 'NET_NS', 'KPROBES', 'UPROBES', 'UPROBE_EVENTS', 'AUDIT', 'SECURITY_SELINUX'):
        require(cfg.get('CONFIG_' + flag) == 'y', 'missing prerequisite: ' + flag)
    require(cfg.get('CONFIG_USER_NS', 'n') == before.get('CONFIG_USER_NS', 'n') == 'n', 'USER_NS must remain disabled')
    return dict(config_gate='PASS', changed=delta, baseline_sha256=sha(baseline), candidate_sha256=sha(candidate), abi='NOT_INFERRED; real stock and consumer CRC gates mandatory')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--profile', default=PROFILE)
    ap.add_argument('--baseline', required=True)
    ap.add_argument('--candidate', required=True)
    ap.add_argument('--diff')
    ns = ap.parse_args()
    result = check(profile(ns.profile), ns.baseline, ns.candidate)
    if ns.diff:
        from pathlib import Path
        Path(ns.diff).write_text(''.join(difflib.unified_diff(Path(ns.baseline).read_text().splitlines(True), Path(ns.candidate).read_text().splitlines(True), fromfile='test05.config', tofile='namespace.config')))
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (OSError, KeyError, ValueError) as exc:
        print('NAMESPACE KCONFIG FAIL: ' + str(exc), file=sys.stderr)
        sys.exit(1)
