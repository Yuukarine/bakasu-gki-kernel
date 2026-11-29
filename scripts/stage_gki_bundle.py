#!/usr/bin/env python3
"""Build a local staging bundle from hash-bound qualification; no publishing API."""
import argparse
import gzip
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
from gki_profiles import profile, release_gate, require, sha
from render_universal_ak3 import installer_for_artifact
from verify_qemu_log import check


def image_variants(image, output):
    data = pathlib.Path(image).read_bytes()
    require(data[56:60] == b'ARMd', 'raw ARM64 Image required')
    out = pathlib.Path(output)
    (out / 'Image').write_bytes(data)
    compressed = gzip.compress(data, compresslevel=9, mtime=0)
    require(gzip.decompress(compressed) == data, 'gzip roundtrip failed')
    (out / 'Image.gz').write_bytes(compressed)
    result = subprocess.run(['lz4', '-z', '-9', '-c'], input=data, capture_output=True, check=True)
    require(subprocess.run(['lz4', '-d', '-c'], input=result.stdout, capture_output=True, check=True).stdout == data,
            'lz4 roundtrip failed')
    (out / 'Image.lz4').write_bytes(result.stdout)


def stage(profile_path, bundle, output, run_id):
    p = profile(profile_path)
    p['_path'] = str(profile_path)
    require(p['route'] == 'aosp', 'golden Oplus artifacts must not be regenerated')
    source = pathlib.Path(bundle).resolve()
    report = json.loads((source / 'report.json').read_text())
    release_gate(p, report, source, 'ci-verified')
    # Re-execute full gates, do not trust report text alone.
    command = ['python3', 'scripts/verify_build_profile.py', '--profile', str(profile_path),
               '--image', str(source / 'Image'), '--config', str(source / 'kernel.config'),
               '--stock', str(source / 'stock.symvers'), '--stock-config', str(source / 'stock.config'),
               '--built', str(source / 'built.symvers'), '--qemu-log', str(source / 'qemu.log'),
               '--zip', str(source / 'kernel.zip'), '--output', str(source)]
    if (source / 'pahole.json').exists():
        command += ['--toolchain-evidence', str(source / 'pahole.json')]
    subprocess.run(command, check=True)
    out = pathlib.Path(output).resolve()
    require(not out.exists(), 'staging directory already exists; use a new output')
    out.mkdir(parents=True)
    image_variants(source / 'Image', out)
    name = p['kmi'] + '-AnyKernel3.zip'
    shutil.copy2(source / 'kernel.zip', out / name)
    subprocess.run(['unzip', '-tq', str(out / name)], check=True)
    # Exercise the generated installer guard in a host harness, never on a device.
    from verify_staging_guard import verify
    guard = verify(installer_for_artifact(pathlib.Path(p['packager']['template'], 'anykernel.sh').read_text(), p, sha(source / 'kernel.zip')), p)
    check((source / 'qemu.log').read_text())
    files = {f.name: sha(f) for f in out.iterdir() if f.is_file()}
    (out / 'SHA256SUMS.txt').write_text(''.join(f'{v}  {k}\n' for k, v in sorted(files.items())))
    manifest = dict(schema=1, target=p['id'], state='release-ready (ci-verified)',
                    supported_families=p['devices'], excluded_manufacturers=['Samsung'],
                    compatibility='matching KMI only; no physical device runtime claimed',
                    linux_release=p['release'], source_commit=p['source']['commit'],
                    profile_sha256=sha(profile_path), toolchain=p['compiler'],
                    ci_run_id=str(run_id), ci_url='https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/' + str(run_id),
                    abi=dict(symbols=p['abi']['stock_symbols'], missing=0, changed_crc=0,
                             baseline_sha256=p['abi']['baseline_sha256']),
                    qemu='init + active SUSFS UAPI + clean poweroff PASS',
                    samsung_guard=guard, evidence_report_sha256=sha(source / 'report.json'),
                    files={n:dict(path=n, sha256=h) for n,h in files.items()},
                    publication='STAGING ONLY; no release/tag created')
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps(manifest, sort_keys=True))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    for key in ('profile', 'bundle', 'output', 'run-id'):
        ap.add_argument('--' + key, required=True)
    ns = ap.parse_args()
    stage(ns.profile, ns.bundle, ns.output, ns.run_id)
