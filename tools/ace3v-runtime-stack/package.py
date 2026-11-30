#!/usr/bin/env python3
"""Deterministic diagnostic bundle, deliberately NOT a KernelSU module/kernel ZIP."""
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'artifacts/ace3v-transparent-runtime-diagnostics.zip'


def main():
    files = {
        'phone/bin/ace3v-framed-stream': ROOT / 'artifacts/runtime-stack/android-arm64/ace3v-framed-stream',
        'phone/bin/ace3v-diagnostic-snapshot': ROOT / 'artifacts/runtime-stack/android-arm64/ace3v-diagnostic-snapshot',
        'phone/bin/ace3v-env-probe': ROOT / 'artifacts/namespace-tools/android-arm64/ace3v-env-probe',
        'host/bridge.py': ROOT / 'tools/ace3v-runtime-stack/bridge.py',
        'host/pc_offload_bridge.sh': ROOT / 'tools/ace3v-runtime-stack/pc_offload_bridge.sh',
        'host/verify_stack.sh': ROOT / 'tools/ace3v-runtime-stack/verify_stack.sh',
        'RUNTIME_STACK_GUIDE.md': ROOT / 'docs/cloak-exp01/RUNTIME_STACK_GUIDE.md',
        'BUILD_PROVENANCE.txt': ROOT / 'artifacts/runtime-stack/android-arm64/BUILD_PROVENANCE.txt',
    }
    payload = {name: path.read_bytes() for name, path in files.items()}
    expected = '2183cb60ee2dcf7fc7d1475ba09fe272e7ed4fb8b6d082340655085686ae728b'
    if hashlib.sha256(payload['phone/bin/ace3v-env-probe']).hexdigest() != expected:
        raise SystemExit('pinned self-probe hash mismatch')
    metadata = {
        'schema': 1, 'kind': 'manual-self-diagnostics', 'kernel_modified': False,
        'phone_execution_this_revision': 'UNVERIFIED', 'release': False,
        'autostart': False, 'audit_delivery': 'UNVERIFIED',
        'excluded': ['foreign-process instrumentation', 'concealment hooks', 'secret UAPI',
                     'smaps rewriting', 'audit suppression', 'payload execution', 'policy loading'],
        'files': {n: {'sha256': hashlib.sha256(b).hexdigest(), 'bytes': len(b)} for n, b in sorted(payload.items())},
    }
    payload['manifest.json'] = (json.dumps(metadata, indent=2) + '\n').encode()
    payload['SHA256SUMS.txt'] = ''.join(hashlib.sha256(b).hexdigest() + '  ' + n + '\n'
                                      for n, b in sorted(payload.items())).encode()
    OUT.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(OUT, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in sorted(payload.items()):
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            executable = name.startswith('phone/bin/') or name.endswith(('.py', '.sh'))
            info.external_attr = (0o100755 if executable else 0o100644) << 16
            archive.writestr(info, data, compresslevel=9)
    with zipfile.ZipFile(OUT) as archive:
        if archive.testzip() is not None:
            raise SystemExit('archive corruption')
    digest = hashlib.sha256(OUT.read_bytes()).hexdigest()
    OUT.with_suffix('.zip.sha256').write_text(digest + '  ' + OUT.name + '\n')
    print(str(OUT) + '\nSHA256=' + digest)


if __name__ == '__main__':
    main()
