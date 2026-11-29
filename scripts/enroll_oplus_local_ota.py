#!/usr/bin/env python3
"""Offline Oplus consumer enrollment. Never publishes, changes a source tree or claims build ABI PASS."""
import argparse
import bz2
import collections
import hashlib
import json
import lzma
import pathlib
import re
import shutil
import struct
import subprocess
import tempfile
import urllib.request
from gki_profiles import ROOT, require, sha

DEVICES = {'oneplus12': 'sm8650', 'oneplus12r': 'sm8550'}


def fields(data):
    """Bounded protobuf wire reader for AOSP update_metadata.proto (wire0/1/2/5)."""
    i = 0
    def varint():
        nonlocal i
        value = 0
        for shift in range(0, 70, 7):
            require(i < len(data), 'truncated protobuf varint')
            b = data[i]; i += 1; value |= (b & 127) << shift
            if not b & 128:
                return value
        raise ValueError('oversized protobuf varint')
    out = collections.defaultdict(list)
    while i < len(data):
        key = varint(); number, wire = key >> 3, key & 7
        require(number > 0, 'invalid protobuf field')
        if wire == 0:
            value = varint()
        else:
            require(wire in (1, 2, 5), 'unsupported protobuf wire type')
            n = varint() if wire == 2 else 8 if wire == 1 else 4
            require(n <= len(data) - i, 'protobuf field exceeds manifest')
            value = data[i:i+n]; i += n
        out[number].append(value)
    return out


def one(record, key, default=None):
    values = record.get(key, [])
    require(len(values) <= 1, 'duplicate singular protobuf field')
    return values[0] if values else default


def extract_payload(payload, output):
    size = payload.stat().st_size
    with payload.open('rb') as f:
        header = f.read(24)
        require(len(header) == 24, 'truncated payload header')
        magic, version, length, signature_size = struct.unpack('>4sQQI', header)
        require(magic == b'CrAU' and version == 2 and length <= 64*1024**2, 'full payload v2 required')
        raw = f.read(length); require(len(raw) == length, 'truncated payload manifest')
        manifest = fields(raw); require(one(manifest, 12, 0) == 0, 'incremental payload rejected; full OTA required')
        block = one(manifest, 3, 4096); require(block == 4096, 'unexpected payload block size')
        start = 24 + length + signature_size; records = []
        for packed in manifest.get(13, []):
            part = fields(packed); name = one(part, 1, b'').decode()
            if name not in ('vendor_dlkm', 'system_dlkm'):
                continue
            info = fields(one(part, 7, b'')); total = one(info, 1, 0); expected = one(info, 2, b'')
            require(0 < total <= 2*1024**3 and len(expected) == 32, 'invalid partition info')
            target = output / (name + '.img'); intervals = []
            with target.open('wb') as dest:
                dest.truncate(total)
                for packed_op in part.get(8, []):
                    op = fields(packed_op); kind = one(op, 1); offset = one(op, 2, 0); n = one(op, 3, 0)
                    require(kind in (0, 1, 8, 6, 7), 'unsupported full payload operation')
                    extents = [fields(e) for e in op.get(6, [])]
                    spans = [(one(e, 1, 0)*block, one(e, 2, 0)*block) for e in extents]
                    needed = sum(n for _, n in spans)
                    require(0 < needed <= 128*1024**2, 'operation output exceeds bound')
                    if kind in (6, 7):
                        data = b'\0' * needed
                    else:
                        require(0 < n <= 128*1024**2 and start + offset + n <= size, 'operation outside payload')
                        f.seek(start + offset); data = f.read(n)
                        require(hashlib.sha256(data).digest() == one(op, 8), 'payload operation hash mismatch')
                        data = bz2.decompress(data) if kind == 1 else lzma.decompress(data) if kind == 8 else data
                    require(len(data) == needed, 'operation extent/length mismatch')
                    at = 0
                    for offset, n in spans:
                        require(0 <= offset < total and offset + n <= total, 'partition extent outside bound')
                        intervals.append((offset, offset+n));dest.seek(offset);dest.write(data[at:at+n]);at += n
            end = 0
            for a, b in sorted(intervals):
                require(a == end, 'overlapping or missing partition extent');end = b
            require(end == total and sha(target) == expected.hex(), 'partition checksum/coverage mismatch')
            records.append(dict(partition=name, sha256=sha(target), bytes=total))
        require(any(r['partition'] == 'vendor_dlkm' for r in records), 'vendor_dlkm absent from payload')
        return records


def debugfs_modules(image, output):
    """Dump regular .ko files to flat controlled names; no mount/rdump/symlink traversal."""
    queue = ['/']; modules = []; seen = set()
    while queue:
        path = queue.pop()
        require(path not in seen and len(seen) < 20000, 'cyclic/oversized filesystem')
        seen.add(path)
        r = subprocess.run(['debugfs', '-R', 'ls -p ' + path, str(image)], capture_output=True, text=True)
        require(r.returncode == 0 and 'File not found' not in r.stderr, 'debugfs directory failure')
        for line in r.stdout.splitlines():
            if not line.startswith('/'):
                continue
            bits = line.split('/'); require(len(bits) >= 4, 'invalid debugfs directory listing')
            inode, mode, name = bits[1], bits[2], bits[-1]
            if name in ('.', '..') or inode == '0':
                continue
            require(re.fullmatch(r'[A-Za-z0-9_.+@-]+', name) is not None, 'unsafe filesystem name')
            member = path.rstrip('/') + '/' + name; kind = int(mode, 8) & 0o170000
            if kind == 0o040000:
                queue.append(member)
            elif name.endswith('.ko'):
                require(kind == 0o100000, 'module is not a regular file')
                dest = output / (hashlib.sha256(member.encode()).hexdigest() + '.ko')
                x = subprocess.run(['debugfs', '-R', 'dump ' + member + ' ' + str(dest), str(image)], capture_output=True, text=True)
                require(x.returncode == 0 and dest.is_file(), 'module extraction failed')
                modules.append((member, dest))
    require(modules, 'no module files extracted (raw ext4 vendor_dlkm required)')
    return modules


def module_table(option, module):
    x = subprocess.run(['modprobe', option, str(module)], capture_output=True, text=True)
    require(x.returncode == 0 or 'No data available' in x.stderr, 'ELF module metadata extraction failed: ' + x.stderr)
    return {l.split()[1]: f'0x{int(l.split()[0],16):08x}' for l in x.stdout.splitlines() if l.strip()}


def protected_candidate(baseline, exports, imports):
    protected = set(baseline.split()); consumers = collections.defaultdict(set)
    for _, symbol, crc in imports:
        consumers[symbol].add(crc)
    allowed, unproven = [], []
    for provider, symbol, crc in exports:
        if symbol in protected:
            row = (provider, symbol, crc)
            (allowed if consumers[symbol] == {crc} else unproven).append(row)
    names = {r[1] for r in allowed}
    # Candidate is a COPY. Source remains pristine. No unrelated row may differ.
    candidate = ''.join(l for l in baseline.splitlines(keepends=True) if l.strip() not in names)
    require(set(candidate.split()) == protected - names, 'protected baseline integrity failure')
    return candidate, sorted(set(allowed)), sorted(set(unproven))


def enroll(device, drop, output, baseline_file=None):
    require(device in DEVICES, 'unsupported Oplus target')
    drop = drop.resolve(); output = output.resolve()
    require(drop.is_relative_to(ROOT / '.tmp/oplus-fw') and drop.is_dir(), 'drop-in must be inside .tmp/oplus-fw')
    require(output.is_relative_to(ROOT) and not output.exists(), 'new project-local output required')
    spec = json.loads((ROOT / 'profiles/oplus/discovery' / (DEVICES[device]+'.json')).read_text())['source']
    inputs = [p for p in (drop/'payload.bin', drop/'vendor_dlkm.img') if p.is_file() and not p.is_symlink()]
    require(len(inputs) == 1, 'place exactly one payload.bin OR vendor_dlkm.img in device drop directory')
    for tool in ('debugfs', 'modprobe', 'modinfo'):
        require(shutil.which(tool), 'missing host dependency: ' + tool)
    output.mkdir(parents=True)
    # Full local SHA is provenance, not a fabricated official checksum/signature assertion.
    source_input = dict(name=inputs[0].name, sha256=sha(inputs[0]), official_authenticity_verified=False)
    try:
        with tempfile.TemporaryDirectory(dir=drop, prefix='enroll-work-') as work:
            work = pathlib.Path(work); partitions = []
            if inputs[0].name == 'payload.bin':
                partitions = extract_payload(inputs[0], work); images = sorted(work.glob('*_dlkm.img'))
            else:
                images = inputs
            imports, exports, modules = [], [], []
            for i, image in enumerate(images):
                extracted = work / str(i);extracted.mkdir()
                for member, path in debugfs_modules(image, extracted):
                    name = image.stem + ':' + member
                    imp = module_table('--dump-modversions', path); exp = module_table('--show-exports', path)
                    imports += [(name, s, c) for s, c in sorted(imp.items())]
                    exports += [(name, s, c) for s, c in sorted(exp.items())]
                    vermagic = subprocess.check_output(['modinfo', '-F', 'vermagic', str(path)], text=True).strip()
                    require(vermagic, 'module vermagic absent')
                    modules.append(dict(path=name,sha256=sha(path),vermagic=vermagic,imports=len(imp),exports=len(exp)))
            url = spec['url'].replace('https://github.com/', 'https://raw.githubusercontent.com/') + '/' + spec['commit'] + '/android/abi_gki_protected_exports_aarch64'
            if baseline_file:
                # Testable/offline stock list, independently verified against pinned-source SHA by caller.
                baseline = baseline_file.read_text(); provenance = dict(path=str(baseline_file),trust='LOCAL PROVIDED; source binding still requires review')
            else:
                baseline = urllib.request.urlopen(url, timeout=60).read().decode();provenance = dict(url=url,commit=spec['commit'],trust='pinned OnePlusOSS source over HTTPS')
            require(baseline.strip() and all(re.fullmatch(r'\w+', x) for x in baseline.split()), 'invalid pristine protected export list')
            candidate, allowed, unproven = protected_candidate(baseline, exports, imports)
            for name, header, rows in [('imports.tsv','consumer\tsymbol\tcrc',imports),('exports.tsv','provider\tsymbol\tcrc',exports),('allowlist-candidate.tsv','provider\tsymbol\tcrc',allowed),('unproven-protected.tsv','provider\tsymbol\tcrc',unproven)]:
                (output/name).write_text('# '+header+'\n'+''.join('\t'.join(row)+'\n' for row in rows))
            (output/'protected_exports.pristine').write_text(baseline);(output/'protected_exports.candidate').write_text(candidate)
            (output/'modules.json').write_text(json.dumps(modules,indent=2)+'\n')
            result = dict(device=device,state='ENROLLED_UNQUALIFIED: stock/first-stage consumer closure and real build still required',source=spec,input=source_input,partitions=partitions,modules=len(modules),consumer_imports=len(imports),protected_baseline_sha256=hashlib.sha256(baseline.encode()).hexdigest(),protected_provenance=provenance,proven_allowlist=len(allowed),unproven_protected=len(unproven),kernel_crc_result=None,source_tree_modified=False,publication='STAGING ONLY')
            (output/'enrollment.json').write_text(json.dumps(result,indent=2)+'\n');return result
    except Exception:
        shutil.rmtree(output)
        raise


if __name__ == '__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('device', choices=sorted(DEVICES))
    ap.add_argument('--baseline-protected',type=pathlib.Path)
    ns=ap.parse_args()
    print(json.dumps(enroll(ns.device,ROOT/'.tmp/oplus-fw'/ns.device,ROOT/'configs/abi/oplus-local'/ns.device,ns.baseline_protected),indent=2))
