#!/usr/bin/env python3
"""One-command local staging from successful CI runs; never tags or publishes."""
import argparse
import json
import pathlib
import subprocess
from gki_profiles import require, sha, local_path


def staging_index(out):
    index = {}
    for path in sorted(pathlib.Path(out).glob('*/manifest.json')):
        record = json.loads(path.read_text())
        for name, entry in record['files'].items():
            require(sha(local_path(path.parent, name)) == entry['sha256'], 'existing staging artifact changed: ' + name)
        index[path.parent.name] = record
    return index


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--runs', required=True, help='JSON list of {kmi, run_id}')
    ap.add_argument('--output', default='staging-release')
    ns = ap.parse_args()
    out = pathlib.Path(ns.output).resolve()
    out.mkdir(parents=True, exist_ok=True)
    records = json.loads(pathlib.Path(ns.runs).read_text())
    for record in records:
        kmi, run_id = record['kmi'], str(record['run_id'])
        require(kmi in ('android12-5.10', 'android13-5.15', 'android14-6.1', 'android15-6.6', 'android16-6.12'),
                'only production-qualified AOSP branches can stage')
        details = json.loads(subprocess.check_output(['gh', 'run', 'view', run_id, '--json',
                              'status,conclusion,workflowName,headSha,headBranch,url'], text=True))
        require(details['status'] == 'completed' and details['conclusion'] == 'success'
                and details['workflowName'] == 'build-gki', 'successful build-gki CI required')
        target = out / kmi
        inputs = out / 'evidence' / kmi
        require(not target.exists() and not inputs.exists(), 'staging target/input already exists')
        subprocess.run(['gh', 'run', 'download', run_id, '--name', 'release-evidence', '--dir', str(inputs)], check=True)
        original_report = inputs / 'report.json'
        provenance = dict(ci=details, original_report_sha256=sha(original_report))
        (inputs / 'ci-provenance.json').write_text(json.dumps(provenance, indent=2) + '\n')
        subprocess.run(['python3', 'scripts/stage_gki_bundle.py', '--profile', 'profiles/gki/' + kmi + '.yaml',
                        '--bundle', str(inputs), '--output', str(target), '--run-id', run_id], check=True)
    index = staging_index(out)
    (out / 'index.json').write_text(json.dumps(index, indent=2) + '\n')
    print('STAGING COMPLETE; no tag/release/main operation performed: ' + str(out))


if __name__ == '__main__':
    main()
