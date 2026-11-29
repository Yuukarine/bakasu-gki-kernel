#!/usr/bin/env python3
"""Recompute exact-firmware 4K consumer CRC closure against a qualified Image bundle."""
import argparse
import collections
import json
import pathlib
import zipfile
from gki_profiles import ROOT, require, sha, profile
from verify_qemu_log import check
from verify_staging_guard import verify as guard_verify
from render_universal_ak3 import installer_for_artifact


def rows(path, width):
    result = []
    for line in path.read_text().splitlines():
        if not line or line.startswith('#'):
            continue
        parts = line.split('\t')
        require(len(parts) == width, 'malformed inventory row')
        result.append(parts)
    return result


def crc_closure(modules, imports, exports, kernel):
    """No summary-result trust; all active imports must have unambiguous CRC providers."""
    meta = {m['path']: m for m in modules}
    require(len(meta) == len(modules), 'duplicate module identity')
    require(all(len(m['sha256']) == 64 and m['vermagic'] for m in modules), 'missing module provenance')
    providers = collections.defaultdict(set)
    for name, symbol, crc in exports:
        require(name in meta, 'unknown export provider')
        if meta[name]['active_4k_variant']:
            providers[symbol].add(int(crc, 16))
    seen, counts = set(), collections.Counter()
    missing, changed = [], []
    for name, symbol, expected, _origin in imports:
        require(name in meta and meta[name]['active_4k_variant'], 'alternate/unknown consumer in 4K qualification')
        require((name, symbol) not in seen, 'duplicate consumer import')
        seen.add((name, symbol))
        counts[name] += 1
        actual = set(providers[symbol])
        if symbol in kernel:
            actual.add(int(kernel[symbol], 16))
        if not actual:
            missing.append([name, symbol, expected])
        elif actual != {int(expected, 16)}:
            changed.append([name, symbol, expected, sorted(actual)])
    for name, m in meta.items():
        if m['active_4k_variant']:
            require(counts[name] == m['imports'], 'incomplete module imports: ' + name)
    require(not missing and not changed, 'consumer ABI FAIL: ' + json.dumps(dict(missing=missing, changed_crc=changed)))
    return dict(modules=sum(m['active_4k_variant'] for m in modules), imports=len(imports),
                missing=0, changed_crc=0, alternate_modules_excluded=sum(not m['active_4k_variant'] for m in modules))


def descriptor_policy(d):
    require(d['schema'] == 'pixel-consumer-qualification-1' and d['page_size'] == 4096, 'unsupported Pixel qualification')
    require(d['device'] in ('panther', 'shiba') and d['id'] == 'pixel/' + d['device'] + '-cp1a-4k',
            'unqualified device or Samsung target rejected')
    require(d['kmi'] == 'android14-6.1' and d['parent_profile'] == 'profiles/gki/android14-6.1.yaml'
            and d['parent_build_run_id'] == '46263541526', 'unqualified parent KMI/build')
    require(d['runtime_verified'] is False and 'Samsung' in d['exclusions'], 'invalid hardware/exclusion claim')


def qualify(descriptor, bundle, qemu_log):
    d = json.loads(pathlib.Path(descriptor).read_text())
    descriptor_policy(d)
    inventory = ROOT / d['inventory']
    for name, digest in d['inventory_hashes'].items():
        require(pathlib.Path(name).name == name and sha(inventory / name) == digest, 'inventory hash mismatch: ' + name)
    fw = json.loads((inventory / 'firmware-provenance.json').read_text())
    require(fw['archive_full_sha256_verified'] and fw['archive_full_sha256'] == fw['official_inventory']['published_sha256']
            and fw['archive_full_stream_bytes'] == fw['archive_size'], 'full official archive checksum not verified')
    require(fw['boot']['header_version'] == 4 and fw['boot']['ramdisk_size'] == 0
            and fw['boot']['compression'] == 'lz4-legacy', 'unexpected Pixel boot geometry')
    require(fw['official_inventory']['url'].startswith('https://dl.google.com/dl/android/aosp/'), 'not official Google firmware')
    require({p['name'] for p in fw['partitions']} == {'boot', 'system_dlkm', 'vendor_dlkm', 'vendor_boot', 'vendor_kernel_boot'},
            'incomplete firmware partitions')
    for part in fw['partitions']:
        require(part['operation_hashes_verified'] and part['sha256'] == part['payload_expected_sha256'], 'partition integrity failure')
    b = pathlib.Path(bundle)
    require(sha(b / 'Image') == d['parent_image_sha256'] and sha(b / 'kernel.zip') == d['parent_zip_sha256'], 'parent payload changed')
    require(sha(b / 'built.symvers') == d['candidate_symvers_sha256'], 'different candidate symvers')
    config = (b / 'kernel.config').read_text()
    require('CONFIG_ARM64_4K_PAGES=y' in config, 'candidate is not 4K')
    check(pathlib.Path(qemu_log).read_text())
    check((b / 'qemu.log').read_text())
    kernel = {x.split()[1]: x.split()[0] for x in (b / 'built.symvers').read_text().splitlines() if x.strip()}
    result = crc_closure(json.loads((inventory / 'modules-provenance.json').read_text()),
                         rows(inventory / 'imports.tsv', 4), rows(inventory / 'exports.tsv', 3), kernel)
    require(result['modules'] == d['expected_modules'] and result['imports'] == d['expected_imports'], 'inventory count mismatch')
    p = profile(ROOT / d['parent_profile'])
    require(d['linux_release'] == p['release'], 'candidate release/profile mismatch')
    expected = installer_for_artifact((ROOT / p['packager']['template'] / 'anykernel.sh').read_text(), p, sha(b / 'kernel.zip'))
    with zipfile.ZipFile(b / 'kernel.zip') as z:
        require(z.testzip() is None and z.read('anykernel.sh').decode() == expected, 'AK3 installer mismatch')
    guard = guard_verify(expected, p)
    return dict(target=d['id'], state='ci-verified', hardware_verified=False, compatibility=d['compatibility'],
                parent_build_run_id=d['parent_build_run_id'], linux_release=d['linux_release'],
                consumer_abi=result, qemu='fresh init + Active SUSFS UAPI + clean poweroff PASS (virt, not Tensor)',
                samsung_kmi_guard=guard, zip_sha256=d['parent_zip_sha256'], image_sha256=d['parent_image_sha256'],
                descriptor_sha256=sha(descriptor), firmware=fw['official_inventory'], publication='STAGING ONLY')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--descriptor', required=True)
    ap.add_argument('--bundle', required=True)
    ap.add_argument('--qemu-log', required=True)
    ap.add_argument('--output', required=True)
    ns = ap.parse_args()
    result = qualify(ns.descriptor, ns.bundle, ns.qemu_log)
    pathlib.Path(ns.output).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, sort_keys=True))
