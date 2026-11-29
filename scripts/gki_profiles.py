#!/usr/bin/env python3
"""Profile schema and shared fail-closed checks. JSON is a strict YAML subset."""
import hashlib
import json
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
KMIS = ('android12-5.10', 'android13-5.15', 'android14-6.1', 'android15-6.6')
GATES = {'toolchain_version', 'abi_kmi', 'kconfig', 'boot_smoke', 'ak3'}


def sha(path):
    h = hashlib.sha256()
    with pathlib.Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def run(*args, **kwargs):
    result = subprocess.run([str(a) for a in args], capture_output=True, text=True, **kwargs)
    require(result.returncode == 0, f"{result.args}: exit={result.returncode}\n{result.stdout}\n{result.stderr}")
    return result.stdout


def profile(path):
    p = json.loads(pathlib.Path(path).read_text())
    require(p['schema'] == 1 and p['route'] in ('aosp', 'oplus'), 'profile schema/route invalid')
    require(p['kmi'] in KMIS, 'unsupported KMI')
    require('-dirty' not in p['release'] and '+' not in p['release'] and p['kmi'].split('-')[0] in p['release'],
            'invalid release suffix')
    for item in ('source', 'clang', 'build_tools'):
        require(re.fullmatch('[0-9a-f]{40}', p[item]['commit']) is not None, f'unpinned {item}')
        require(p[item]['url'].startswith('https://'), f'invalid {item} URL')
    require(p['compiler']['clang'] > 0 and p['compiler']['lld'] > 0 and p['compiler']['pahole'] > 0,
            'compiler version gate incomplete')
    require(p['packager']['template'] == ('anykernel/oneplus' if p['route'] == 'oplus' else 'anykernel/gki'),
            'route/template mismatch')
    if p['route'] == 'aosp':
        require(p['source']['url'] == 'https://android.googlesource.com/kernel/common', 'AOSP must use Google common')
        require(not p.get('oplus') and not p['patches'].get('oplus'), 'Oplus patch leakage')
        require(p['safety']['required'].get('CONFIG_HZ_250') == 'y', 'AOSP HZ contract missing')
    else:
        require(p['oplus']['baseline_protected'] is True, 'Oplus requires baseline_protected')
        require(p['oplus']['consumer_sets'] and p['oplus']['protected_remaining'] > 0,
                'Oplus provider/protected baseline missing')
    require('CONFIG_MODULE_FORCE_LOAD' in p['safety']['forbidden'], 'force-load guard absent')
    for field in ('required', 'forbidden', 'match_baseline'):
        require(field in p['safety'], 'incomplete Kconfig safety contract')
    if p['route'] == 'aosp' and p['patches']['qualified']:
        require(re.fullmatch('[0-9a-f]{40}', p['patches']['susfs']['commit'] or '') is not None,
                'branch-specific SUSFS SHA missing')
        require(p['patches']['susfs']['branch'] == 'gki-' + p['kmi'], 'cross-KMI SUSFS branch')
    return p


def parse_config(path):
    values = {}
    for line in pathlib.Path(path).read_text().splitlines():
        if line.startswith('CONFIG_') and '=' in line:
            key, value = line.split('=', 1)
        elif line.startswith('# CONFIG_') and line.endswith(' is not set'):
            key, value = line[2:-11], 'n'
        else:
            continue
        require(key not in values, 'duplicate config: ' + key)
        values[key] = value
    return values


def config_gate(p, path):
    cfg = parse_config(path)
    for key, value in p['safety']['required'].items():
        require(cfg.get(key) == value, f'{key}: expected={value} actual={cfg.get(key)}')
    for key in p['safety']['forbidden']:
        require(cfg.get(key, 'n') == 'n', f'forbidden KMI flag {key}={cfg.get(key)}')
    for key, value in (('CONFIG_CLANG_VERSION', p['compiler']['clang']),
                       ('CONFIG_LLD_VERSION', p['compiler']['lld']),
                       ('CONFIG_PAHOLE_VERSION', p['compiler']['pahole'])):
        require(cfg.get(key) == str(value), f'toolchain mismatch: {key} expected {value}')
    return cfg


def local_path(base, name):
    path = (pathlib.Path(base) / name).resolve()
    require(path.is_relative_to(pathlib.Path(base).resolve()) and path.is_file(), 'missing/escaped evidence: ' + name)
    return path


def release_gate(p, report, bundle, channel, runtime=None):
    require(channel in ('stable', 'beta', 'ci-verified'), 'invalid release channel')
    if p['route'] == 'aosp':
        require(p['patches']['qualified'] and p['abi']['baseline_url'] and p['abi']['config_url']
                and p['abi']['config_sha256'] and p['abi']['stock_symbols'],
                'unqualified AOSP patch stack or baseline enrollment')
    require(report['profile_sha256'] == sha(p['_path']), 'profile/report hash mismatch')
    require(set(report['gates']) == GATES and all(v == 'PASS' for v in report['gates'].values()),
            'all five observed gates required')
    require(report['profile'] == p['id'] and report['route'] == p['route'], 'cross-profile evidence')
    require(report['source_commit'] == p['source']['commit'], 'source/report mismatch')
    require(report['files'] and report['commands'], 'empty evidence')
    for name, digest in report['files'].items():
        require(sha(local_path(bundle, name)) == digest, 'stale/tampered evidence: ' + name)
    for command in report['commands']:
        require(command['exit'] == 0 and command['argv'], 'failed/missing gate command')
    baseline = p['abi']['baseline_sha256']
    require(baseline and baseline == report['files'].get('stock.symvers'), 'unqualified stock baseline')
    if channel == 'stable':
        require(runtime is not None and p.get('runtime_evidence'), 'Stable requires reviewed runtime evidence')
        require(sha(runtime) == p['runtime_evidence']['sha256'], 'runtime evidence not pinned')
        record = json.loads(pathlib.Path(runtime).read_text())
        require(record['profile'] == p['id'] and record['image_sha256'] == report['files']['Image']
                and record['result'] == 'PASS', 'runtime evidence belongs to another Image')
    return channel
