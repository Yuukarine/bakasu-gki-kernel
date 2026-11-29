#!/usr/bin/env python3
"""Profile schema and shared fail-closed checks. JSON is a strict YAML subset."""
import hashlib
import json
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
KMIS = ('android12-5.10', 'android13-5.15', 'android14-6.1', 'android15-6.6', 'android16-6.12', 'android17-6.18')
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
    require(not any('samsung' in str(v).casefold() for v in [p.get('id', ''), p.get('devices', []), p.get('source', {}), p.get('route', '')]), 'Samsung profiles are excluded')
    require(p['schema'] == 1 and p['route'] in ('aosp', 'oplus'), 'profile schema/route invalid')
    require(p['kmi'] in KMIS, 'unsupported KMI')
    require('-dirty' not in p['release'] and '+' not in p['release'] and p['kmi'].split('-')[0] in p['release'],
            'invalid release suffix')
    for item in ('source', 'clang', 'build_tools'):
        require(re.fullmatch('[0-9a-f]{40}', p[item]['commit']) is not None, f'unpinned {item}')
        require(p[item]['url'].startswith('https://'), f'invalid {item} URL')
    require(all(isinstance(p['compiler'].get(key), int) and p['compiler'][key] > 0
                for key in ('clang', 'lld', 'pahole')) or p.get('status') == 'blocked',
            'compiler version gate incomplete')
    require(p['packager']['template'] == ('anykernel/oneplus' if p['route'] == 'oplus' else 'anykernel/gki'),
            'route/template mismatch')
    if p['route'] == 'aosp':
        require(p['source']['url'] == 'https://android.googlesource.com/kernel/common', 'AOSP must use Google common')
        require(not p.get('oplus') and not p['patches'].get('oplus'), 'Oplus patch leakage')
        require(p['safety']['required'].get('CONFIG_HZ_250') == 'y', 'AOSP HZ contract missing')
        if p['kmi'] != 'android17-6.18':
            require(p.get('lto_mode') == ('none' if p['kmi'] == 'android16-6.12' else 'thin'),
                    'AOSP profile must match branch-native CRC/LTO recipe')
    else:
        require(p['oplus']['baseline_protected'] is True, 'Oplus requires baseline_protected')
        require(p['oplus']['consumer_sets'] and p['oplus']['protected_remaining'] > 0,
                'Oplus provider/protected baseline missing')
    if p['route'] == 'aosp' and p['kmi'] == 'android16-6.12':
        require(p.get('crc_mode') == 'gendwarfksyms', 'native 6.12 CRC recipe missing')
        for key, value in {'CONFIG_GENDWARFKSYMS': 'y', 'CONFIG_RUST': 'y',
                           'CONFIG_LTO_NONE': 'y', 'CONFIG_ANDROID_BINDER_IPC_RUST': 'm',
                           'CONFIG_ANDROID_WRAPFD': 'y', 'CONFIG_ASHMEM': 'y'}.items():
            require(p['safety']['required'].get(key) == value, 'native CRC/Rust contract missing: ' + key)
            if key != 'CONFIG_LTO_NONE':
                require(key in p['safety']['match_baseline'], 'native CRC/Rust baseline equality missing: ' + key)
        for key, url in [('rust', 'https://android.googlesource.com/platform/prebuilts/rust'),
                         ('clang_tools', 'https://android.googlesource.com/platform/prebuilts/clang-tools')]:
            require(p[key]['url'] == url and re.fullmatch('[0-9a-f]{40}', p[key]['commit']),
                    'native Rust/bindgen source not pinned')
    require('CONFIG_MODULE_FORCE_LOAD' in p['safety']['forbidden'], 'force-load guard absent')
    for field in ('required', 'forbidden', 'match_baseline'):
        require(field in p['safety'], 'incomplete Kconfig safety contract')
    if p['route'] == 'aosp' and p['patches']['qualified']:
        require(re.fullmatch('[0-9a-f]{40}', p['patches']['susfs']['commit'] or '') is not None,
                'branch-specific SUSFS SHA missing')
        require(p['patches']['susfs']['branch'] == 'gki-' + p['kmi'], 'cross-KMI SUSFS branch')
    if p.get('status') == 'blocked':
        require(p.get('blockers') and all(isinstance(x, str) and x.strip() for x in p['blockers']),
                'blocked profile requires concrete blockers')
        require(p.get('provenance'), 'blocked profile requires provenance')
        require(not p['patches']['qualified'], 'blocked profile cannot claim qualified patches')
    return p


def build_ready(p):
    require(p['route'] == 'aosp', 'use preserved Oplus build workflow')
    require(p.get('status') != 'blocked', 'BLOCKED: ' + '; '.join(p.get('blockers', [])))
    require(p['abi']['baseline_sha256'] and p['abi']['baseline_url'], 'Google baseline vmlinux.symvers not yet enrolled')
    require(p['abi']['config_url'] and p['abi']['config_sha256'] and p['abi']['stock_symbols'],
            'baseline config/count not enrolled')
    require(p['patches']['qualified'], 'branch-specific SUSFS stack not yet qualified')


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
    versions = [('CONFIG_CLANG_VERSION', p['compiler']['clang']),
                ('CONFIG_LLD_VERSION', p['compiler']['lld'])]
    if not (p['route'] == 'aosp' and p['kmi'] == 'android12-5.10'):
        versions.append(('CONFIG_PAHOLE_VERSION', p['compiler']['pahole']))
    for key, value in versions:
        require(cfg.get(key) == str(value), f'toolchain mismatch: {key} expected {value}')
    return cfg



def config_baseline_gate(p, path, baseline):
    require(sha(baseline) == p['abi']['config_sha256'], 'baseline config not pinned')
    cfg = config_gate(p, path)
    reference = parse_config(baseline)
    if p['route'] == 'aosp' and p['kmi'] != 'android17-6.18':
        from normalize_aosp_lto import choices
        expected_mode = 'none' if p['kmi'] == 'android16-6.12' else 'thin'
        require(p.get('lto_mode') == expected_mode, 'AOSP LTO mode contract missing')
        for key, value in choices(expected_mode).items():
            require(reference.get(key, 'n') == value, f'baseline LTO mode mismatch: {key}')
            require(cfg.get(key, 'n') == value, f'candidate LTO mode mismatch: {key}')
        lto_keys = {key for key in set(cfg) | set(reference) if key.startswith('CONFIG_LTO')}
        for key in sorted(lto_keys):
            require(cfg.get(key, 'n') == reference.get(key, 'n'), 'struct/KMI baseline change: ' + key)
    for key in p['safety']['match_baseline']:
        require(cfg.get(key, 'n') == reference.get(key, 'n'), 'struct/KMI baseline change: ' + key)
    return cfg


def local_path(base, name):
    path = (pathlib.Path(base) / name).resolve()
    require(path.is_relative_to(pathlib.Path(base).resolve()) and path.is_file(), 'missing/escaped evidence: ' + name)
    return path


def release_gate(p, report, bundle, channel, runtime=None):
    require(channel in ('stable', 'beta', 'ci-verified'), 'invalid release channel')
    require(p.get('status') != 'blocked', 'BLOCKED profile cannot release')
    if channel == 'stable':
        require(p['route'] == 'oplus' and p['id'] == 'oplus/ace3v-6.1.118',
                'Stable is reserved for runtime-accepted Ace3V test-05')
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
        require(report['files'].get('kernel.zip') ==
                '77c823cffaec54f47da3a18240ac2c7a2fc2376660122d204bf53679da62f0ef',
                'Stable is pinned to unchanged Ace3V test-05 ZIP')
    return channel
