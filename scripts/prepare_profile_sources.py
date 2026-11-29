#!/usr/bin/env python3
"""Fetch immutable source/toolchain trees; never use an orchestration repo as common."""
import argparse
import os
import pathlib
import sys
from gki_profiles import ROOT, profile, require, run


def fetch(item, dest, subtree=None):
    dest.mkdir(parents=True, exist_ok=True)
    if not (dest / '.git').exists():
        run('git', 'init', '-q', dest)
        run('git', '-C', dest, 'remote', 'add', 'origin', item['url'])
    require(run('git', '-C', dest, 'remote', 'get-url', 'origin').strip() == item['url'], 'wrong cache origin')
    if subtree:
        run('git', '-C', dest, 'config', 'core.sparseCheckout', 'true')
        (dest / '.git/info/sparse-checkout').write_text(subtree + '/\n')
    import subprocess
    current = subprocess.run(['git', '-C', str(dest), 'rev-parse', '--verify', 'HEAD'], capture_output=True, text=True)
    head = current.stdout if current.returncode == 0 else ''
    if head.strip() != item['commit']:
        run('git', '-C', dest, 'fetch', '--depth=1', '--filter=blob:none', 'origin', item['commit'])
        run('git', '-C', dest, 'checkout', '--detach', 'FETCH_HEAD')
    require(run('git', '-C', dest, 'rev-parse', 'HEAD').strip() == item['commit'], 'source pin mismatch')
    run('git', '-C', dest, 'diff', '--exit-code', 'HEAD')


def native_rust_path(rust, bindgen):
    # Kbuild assigns BINDGEN=bindgen, overriding environment-only values.
    return f"{rust / 'bin'}:{bindgen.parent}:"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('profile')
    ap.add_argument('--env-file', required=True)
    ap.add_argument('--enroll-pristine', action='store_true')
    ns = ap.parse_args()
    p = profile(ns.profile)
    require(p['route'] == 'aosp', 'Oplus uses the preserved build-oneplus workflow')
    require(p.get('status') != 'blocked' or ns.enroll_pristine,
            'BLOCKED profile requires explicit pristine-only enrollment')
    require(p.get('lto_mode') in ('thin', 'none') and
            all(isinstance(p['compiler'].get(key), int) for key in ('clang', 'lld', 'pahole')),
            'no qualified AOSP host toolchain/build mode')
    base = ROOT / '.tmp/multi-gki-build'
    fetch(p['source'], base / 'common')
    fetch(p['clang'], base / 'clang', p['clang']['subtree'])
    fetch(p['build_tools'], base / 'build-tools', 'linux-x86')
    os.environ['LD_LIBRARY_PATH'] = str(base / 'build-tools/linux-x86/lib64') + ':' + os.environ.get('LD_LIBRARY_PATH', '')
    clang = base / 'clang' / p['clang']['subtree'] / 'bin'
    tools = base / 'build-tools/linux-x86/bin'
    require('clang version ' + p['compiler']['clang_text'] in run(clang / 'clang', '--version'), 'wrong clang version')
    require('LLD ' + p['compiler']['lld_text'] in run(clang / 'ld.lld', '--version'), 'wrong LLD version')
    require(run(tools / 'pahole', '--version').strip() == p['compiler']['pahole_text'], 'wrong pahole version')
    extra = {}
    rust_path = ''
    if p['kmi'] == 'android16-6.12':
        # Frozen superproject Rust/bindgen, not the runner's unrelated Rust.
        fetch(p['rust'], base / 'rust', p['rust']['subtree'])
        fetch(p['clang_tools'], base / 'clang-tools', 'linux-x86')
        rust = base / 'rust' / p['rust']['subtree']
        bindgen = base / 'clang-tools/linux-x86/bin/bindgen'
        os.environ['LD_LIBRARY_PATH'] += f":{clang.parent / 'lib'}:{rust / 'lib'}:{rust / 'lib64'}"
        version = run(rust / 'bin/rustc', '--version', '--verbose')
        require('release: 1.82.0' in version and 'LLVM version: 19.' in version, 'wrong pinned Rust/LLVM')
        require('bindgen 0.' in run(bindgen, '--version'), 'invalid pinned bindgen')
        extra = dict(KBUILD_GENDWARFKSYMS_STABLE='1', KCFLAGS='-D__ANDROID_COMMON_KERNEL__',
                     RUSTC_FORCE_RUSTC_VERSION='rustc-android',
                     RUSTC=str(rust / 'bin/rustc'), HOSTRUSTC=str(rust / 'bin/rustc'),
                     BINDGEN=str(bindgen), LIBCLANG_PATH=str(clang.parent / 'lib'))
        rust_path = native_rust_path(rust, bindgen)
        print('NATIVE CRC TOOLS: PASS ' + version.replace('\n', '; '))
    values = dict(LD_LIBRARY_PATH=os.environ['LD_LIBRARY_PATH'], PATH=f"{rust_path}{clang}:{tools}:{os.environ['PATH']}", PAHOLE=str(tools / 'pahole'),
                  ARCH='arm64', LLVM='1', LLVM_IAS='1', CC='clang', LD='ld.lld', CROSS_COMPILE='aarch64-linux-gnu-',
                  CROSS_COMPILE_COMPAT='arm-linux-gnueabi-', HOSTCC='clang', HOSTCXX='clang++',
                  KERNEL_SOURCE_DIR=str(base / 'common'), KERNEL_OUT='out')
    values.update(extra)
    pathlib.Path(ns.env_file).open('a').write(''.join(f'{key}={value}\n' for key, value in values.items()))
    print('PROFILE SOURCES: PASS (immutable common, Clang/LLD, pahole)')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError) as error:
        print('PROFILE SOURCES: FAIL: ' + str(error), file=sys.stderr)
        sys.exit(1)
