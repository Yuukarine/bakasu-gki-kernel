#!/usr/bin/env python3
"""Execute five gates and emit a hash-bound release evidence bundle."""
import argparse
import gzip
import json
import pathlib
import shutil
import sys
import zipfile
from gki_profiles import ROOT, config_baseline_gate, profile, require, sha, run
from verify_qemu_log import check as qemu_check


def evidence_gates(p):
    gates = {x: 'PASS' for x in ('toolchain_version', 'abi_kmi', 'kconfig', 'boot_smoke', 'ak3')}
    if p.get('experiment', {}).get('kind') == 'transparent-namespaces':
        # Offline Oplus qualification cannot certify a new phone/QEMU boot.
        # Keep release_gate fail-closed rather than inheriting golden runtime.
        gates['boot_smoke'] = 'UNVERIFIED'
    return gates


def verify(ns):
    p = profile(ns.profile)
    if p['route'] == 'aosp':
        require(p['patches']['qualified'], 'AOSP patch stack not qualified')
    out = pathlib.Path(ns.output).resolve()
    out.mkdir(parents=True, exist_ok=True)
    records = []

    def command(*args):
        import subprocess
        r = subprocess.run([str(a) for a in args], capture_output=True, text=True)
        records.append(dict(argv=r.args, exit=r.returncode, stdout=r.stdout, stderr=r.stderr))
        print(r.stdout, end='')
        require(r.returncode == 0, f'gate failed: {r.args}\n{r.stderr}')
        return r.stdout

    def copy(source, name):
        source = pathlib.Path(source).resolve()
        require(source.is_file(), 'missing gate input: ' + str(source))
        dest = out / name
        if source != dest:
            shutil.copy2(source, dest)
        return dest

    image = copy(ns.image, 'Image')
    config = copy(ns.config, 'kernel.config')
    stock = copy(ns.stock, 'stock.symvers')
    built = copy(ns.built, 'built.symvers')
    stock_config = copy(ns.stock_config, 'stock.config')
    require(p['abi']['baseline_sha256'] == sha(stock), 'stock baseline is not pinned/enrolled for this profile')
    require(p['abi']['config_sha256'] == sha(stock_config), 'baseline config not pinned')
    # Force the actual embedded config, not a hand-edited config next to Image.
    data = image.read_bytes()
    start = data.find(b'IKCFG_ST')
    require(start >= 0 and data[56:60] == b'ARMd', 'raw ARM64 Image with IKCONFIG required')
    end = data.find(b'IKCFG_ED', start + 8)
    require(end > start, 'IKCONFIG end marker missing')
    require(gzip.decompress(data[start + 8:end]) == config.read_bytes(), 'Image/config mismatch')
    config_baseline_gate(p, config, stock_config)
    if p.get('experiment', {}).get('kind') == 'transparent-namespaces':
        from verify_ace3v_namespace_config import check
        check(p, stock_config, config)
    if p['route'] == 'aosp' and p['kmi'] == 'android12-5.10':
        from verify_legacy_pahole import validate
        require(ns.toolchain_evidence, 'legacy actual pahole evidence required')
        evidence = copy(ns.toolchain_evidence, 'pahole.json')
        validate(p, json.loads(evidence.read_text()))
    ktool = pathlib.Path(ns.ktool).resolve()
    banner = command(ktool, 'inspect-image', image, '--expected-uts', p['release'],
                     '--expected-timestamp', p['source']['timestamp'])
    require('clang version ' + p['compiler']['clang_text'] in banner and 'LLD ' + p['compiler']['lld_text'] in banner,
            'Image/compiler banner mismatch')
    require('(build-user@build-host)' in banner, 'non-deterministic build identity')
    command(ktool, 'verify-kconfig', '--config', config, '--branch',
            'oneplus-ogki' if p['route'] == 'oplus' else
            'aosp-gki-gendwarf' if p['kmi'] == 'android16-6.12' else 'aosp-gki', '--fragments', ROOT / 'configs')
    result = command(ktool, 'verify-abi', stock, built)
    require(f"{p['abi']['stock_symbols']} reference symbols" in result, 'stock symbol count mismatch')
    if p['route'] == 'oplus':
        op = p['oplus']
        for dataset in op['consumer_sets']:
            text = command(ktool, 'verify-module-abi', '--imports', ROOT / dataset['imports'],
                           '--exports', ROOT / op['exports'], '--modules', ROOT / op['modules'], '--kernel', built)
            require(f"imports={dataset['count']} modules={dataset['modules']} missing_provider=0 missing_symbol=0 changed_crc=0" in text,
                    'consumer coverage mismatch')
        require(ns.protected and ns.baseline_protected and ns.integration_log, 'Oplus protected/SELinux evidence required')
        current = copy(ns.protected, 'protected.txt')
        baseline = copy(ns.baseline_protected, 'baseline-protected.txt')
        require(sha(baseline) == op['baseline_protected_sha256'], 'unverified pristine protected baseline')
        require(sha(current) == op['protected_sha256'], 'protected exports differ from byte-exact test05 contract')
        require(len(current.read_text().splitlines()) == op['protected_remaining'], 'wrong remaining protected count')
        log = copy(ns.integration_log, 'integration.log').read_text()
        require('SELINUX HOOK CHECK: PASS (mode=susfs-manual selinuxfs_hunks=5/5 surfaces=attr/current,context,access,status)' in log,
                'missing actual SELinux verification log')
        require(not any('selinuxfs.c' in line and any(x in line.lower() for x in ('dropped', 'failed', 'reject'))
                        for line in log.splitlines()), 'dropped SELinux hunk')
        smoke = ('UNVERIFIED: no device/QEMU boot executed for this namespace candidate'
                 if p.get('experiment', {}).get('kind') == 'transparent-namespaces' else
                 'Oplus: existing device runtime qualification is separately required for stable; QEMU not applicable')
    else:
        require(ns.qemu_log is not None, 'real QEMU boot log required')
        log = copy(ns.qemu_log, 'qemu.log').read_text()
        print(qemu_check(log))
        smoke = 'QEMU ARM64: init + KSU/SUSFS initialization + clean poweroff'
    package = copy(ns.zip, 'kernel.zip')
    with zipfile.ZipFile(package) as z:
        require(z.testzip() is None, 'ZIP CRC error')
        names = z.namelist()
        for name in ('Image', 'anykernel.sh', 'tools/ak3-core.sh', 'tools/magiskboot', 'tools/busybox',
                     'META-INF/com/google/android/update-binary', 'META-INF/com/google/android/updater-script'):
            require(names.count(name) == 1, 'AK3 missing/duplicate entry: ' + name)
        require(not any(pathlib.PurePosixPath(n).is_absolute() or '..' in pathlib.PurePosixPath(n).parts
                        or '.git' in pathlib.PurePosixPath(n).parts for n in names), 'unsafe AK3 ZIP path')
        require(z.read('Image') == image.read_bytes(), 'package/Image mismatch')
        expected_installer = (ROOT / p['packager']['template'] / 'anykernel.sh').read_text()
        if p.get('experiment', {}).get('kind') == 'transparent-namespaces':
            from render_ace3v_namespace_ak3 import render
            expected_installer = render(p)
        if p['route'] == 'aosp':
            from render_universal_ak3 import installer_for_artifact
            expected_installer = installer_for_artifact(expected_installer, p, sha(package))
        require(z.read('anykernel.sh') == expected_installer.encode(), 'wrong AK3 route/guard/KMI')
        require(__import__('hashlib').sha256(z.read('tools/ak3-core.sh')).hexdigest() == p['packager']['core_sha256'], 'unpinned AK3 core')
        for name, expected in p['packager']['framework_sha256'].items():
            require(__import__('hashlib').sha256(z.read(name)).hexdigest() == expected,
                    'unpinned AK3 framework member: ' + name)
        for name in ('tools/busybox', 'tools/magiskboot', 'META-INF/com/google/android/update-binary', 'anykernel.sh'):
            require(bool((z.getinfo(name).external_attr >> 16) & 0o111), 'AK3 non-executable entry: ' + name)
    report = dict(schema=1, profile=p['id'], route=p['route'], profile_sha256=sha(ns.profile),
                  source_commit=p['source']['commit'], repository_commit=run('git', '-C', ROOT, 'rev-parse', 'HEAD').strip(),
                  gates=evidence_gates(p),
                  boot_smoke_method=smoke, commands=records,
                  files={f.name: sha(f) for f in out.iterdir() if f.is_file() and f.name != 'report.json'})
    (out / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    if p.get('experiment', {}).get('kind') == 'transparent-namespaces':
        print('BUILD PROFILE CHECK: PASS (required offline gates; boot/runtime UNVERIFIED, no release promotion)')
    else:
        print('BUILD PROFILE CHECK: PASS (all five gates; release channel requires separate policy evaluation)')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    for name in ('profile', 'image', 'config', 'stock', 'stock-config', 'built', 'zip', 'output'):
        ap.add_argument('--' + name, required=True)
    ap.add_argument('--ktool', default=str(ROOT / 'tools/ktool/target/release/ktool'))
    for name in ('qemu-log', 'protected', 'baseline-protected', 'integration-log', 'toolchain-evidence'):
        ap.add_argument('--' + name)
    try:
        verify(ap.parse_args())
    except (ValueError, OSError, KeyError, TypeError, gzip.BadGzipFile, zipfile.BadZipFile) as error:
        print('BUILD PROFILE CHECK: FAIL: ' + str(error), file=sys.stderr)
        sys.exit(1)
