#!/usr/bin/env python3
"""Offline userspace-isolation contract. Does not apply a kernel config or policy."""
import argparse
import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
FLAGS = ('NAMESPACES', 'PID_NS', 'NET_NS', 'UTS_NS', 'CGROUPS', 'PROC_FS', 'SYSFS', 'AUDIT', 'SECURITY_SELINUX')


def validate(profile_path, config_path):
    p = json.loads(pathlib.Path(profile_path).read_text())
    if (p['schema'] != 1 or p['kind'] != 'userspace-isolation' or p['kernel_changes'] is not False
            or p['namespaces'] != ['pid', 'net', 'mnt', 'uts', 'cgroup']
            or p.get('optional_namespaces') != ['ipc']
            or p['payload_uid'] != 59999 or p['payload_gid'] != 59999
            or p['launcher_context'] != 'u:r:ace3v_diag_launcher:s0'
            or p['payload_context'] != 'u:r:ace3v_diag:s0'):
        raise ValueError('isolation profile contract mismatch')
    base = ROOT / p['kernel_profile']
    if base.resolve() != ROOT / 'profiles/oplus/ace3v-6.1.118.yaml':
        raise ValueError('unexpected base kernel profile')
    digest = hashlib.sha256(base.read_bytes()).hexdigest()
    if digest != p['kernel_profile_sha256']:
        raise ValueError('base kernel profile hash changed')
    golden = json.loads(base.read_text())
    if (p['release'] != golden['release'] or p['kernel_zip_sha256'] != golden['reference']['zip_sha256']
            or p['required_config'] != {'CONFIG_' + flag: 'y' for flag in FLAGS}):
        raise ValueError('kernel/config contract changed')
    # Canonical Kconfig parsing rejects duplicates rather than choosing last row.
    from gki_profiles import parse_config
    cfg = parse_config(config_path)
    missing = [key for key in p['required_config'] if cfg.get(key, 'n') != 'y']
    return dict(profile=p['id'], kernel_profile_sha256=digest,
                config_sha256=hashlib.sha256(pathlib.Path(config_path).read_bytes()).hexdigest(),
                config_gate='BLOCKED' if missing else 'PASS', missing=missing,
                deployment='UNVERIFIED: requires product policy/tool enrollment and Android runtime',
                kernel_modified=False, abi_result='not inferred from userspace tests')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--profile', type=pathlib.Path, default=ROOT / 'profiles/isolation/ace3v-namespace.json')
    ap.add_argument('--config', type=pathlib.Path, required=True)
    args = ap.parse_args()
    result = validate(args.profile, args.config)
    print(json.dumps(result, indent=2))
    return 0 if result['config_gate'] == 'PASS' else 1


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError) as error:
        print(f'ISOLATION_PROFILE_FAIL: {error}', file=sys.stderr)
        sys.exit(1)
