#!/usr/bin/env python3
"""Native pristine 6.18 diagnostic build; NEVER a SUSFS qualification/release."""
import json
import os
import pathlib
import subprocess
from gki_profiles import ROOT, profile, run, require, sha
from prepare_profile_sources import fetch


def native_environment(base, p, inherited=None):
    # Never put glibc Rust libc++ ahead of native musl tools' own RUNPATH.
    # Each pinned tool carries its own loader/libs; bindgen uses LIBCLANG_PATH.
    inherited = dict(os.environ if inherited is None else inherited)
    clang = base / 'clang/clang-r596125'
    tools = base / 'tools/linux_musl-x86'
    rust = base / 'rust/1.91.1.p4'
    bindgen = base / 'bindgen/linux-x86/bin'
    env = dict(inherited, PATH=f"{rust / 'bin'}:{bindgen}:{clang / 'bin'}:{tools / 'bin'}:" + inherited['PATH'],
               LD_LIBRARY_PATH='',
               ARCH='arm64', LLVM='1', LLVM_IAS='1', CC='clang', LD='ld.lld', HOSTCC='clang', HOSTCXX='clang++',
               PAHOLE=str(tools / 'bin/pahole'), RUSTC=str(rust / 'bin/rustc'), HOSTRUSTC=str(rust / 'bin/rustc'),
               LIBCLANG_PATH=str(clang / 'lib'), CROSS_COMPILE='aarch64-linux-gnu-',
               CROSS_COMPILE_COMPAT='arm-linux-gnueabi-', KBUILD_GENDWARFKSYMS_STABLE='1',
               KCFLAGS='-D__ANDROID_COMMON_KERNEL__', KBUILD_BUILD_USER='build-user', KBUILD_BUILD_HOST='build-host',
               KBUILD_BUILD_VERSION='1', KBUILD_BUILD_TIMESTAMP=p['source']['timestamp'])
    return env


def main():
    p = profile(ROOT / 'profiles/gki/android17-6.18.yaml')
    base = ROOT / '.tmp/research618-ci'
    specs = dict(common=p['source'], clang=p['clang'], tools=p['build_tools'],
                 rust=dict(url='https://android.googlesource.com/platform/prebuilts/rust-toolchain/linux-x86',
                           commit='844e1621bcf67c25ceae15bdd3ddd698cbe8df7c'),
                 bindgen=dict(url='https://android.googlesource.com/platform/prebuilts/clang-tools',
                              commit='4155cb466dcd9b53c6f873829c53aa6f905449dd'))
    for key, spec in specs.items():
        subtree = dict(clang='clang-r596125', tools='linux_musl-x86', rust='1.91.1.p4', bindgen='linux-x86').get(key)
        fetch(spec, base / key, subtree)
    env = native_environment(base, p)
    clang = base / 'clang/clang-r596125'
    tools = base / 'tools/linux_musl-x86'
    rust = base / 'rust/1.91.1.p4'
    out = ROOT / 'out-research618'
    out.mkdir(exist_ok=True)
    for binary, args, expected in [(clang / 'bin/clang', ['--version'], 'clang version 22.0.2'),
                                    (clang / 'bin/ld.lld', ['--version'], 'LLD 22.0.2'),
                                    (rust / 'bin/rustc', ['--version', '--verbose'], 'release: 1.91.1'),
                                    (tools / 'bin/pahole', ['--version'], 'v1.27')]:
        text = run(binary, *args, env=env)
        print(text, flush=True)
        require(expected in text, 'native host version mismatch')
    command = ['make', '-C', str(base / 'common'), 'O=' + str(out), 'LLVM=1', 'LLVM_IAS=1', 'CC=clang', 'LD=ld.lld']
    subprocess.run(command + ['gki_defconfig'], env=env, check=True)
    subprocess.run([str(base / 'common/scripts/kconfig/merge_config.sh'), '-m', '-O', str(out),
                    str(out / '.config'), 'configs/qemu_arm64.fragment'], env=env, check=True)
    subprocess.run([str(base / 'common/scripts/config'), '--file', str(out / '.config'),
                    '--set-str', 'LOCALVERSION', '', '--disable', 'LOCALVERSION_AUTO'], check=True)
    (base / 'common/.scmversion').write_text('\n')
    command += ['CONFIG_LOCALVERSION_AUTO=n', 'LOCALVERSION=' + p['localversion']]
    subprocess.run(command + ['olddefconfig'], env=env, check=True)
    # gki_defconfig is pristine. No cross-branch SUSFS patch or bypass of production gates.
    require('CONFIG_GENDWARFKSYMS=y' in (out / '.config').read_text(), 'native CRC backend absent')
    subprocess.run(command + ['-j' + os.environ.get('JOBS', '4'), 'Image', 'modules'], env=env, check=True)
    evidence = ROOT / 'artifacts/research618'
    evidence.mkdir(parents=True, exist_ok=True)
    import shutil
    for src, name in [(out / 'arch/arm64/boot/Image','Image'), (out / '.config', 'kernel.config'),
                      (out / 'Module.symvers', 'built.symvers')]:
        shutil.copy2(src, evidence / name)
    result = subprocess.run(['bash', 'scripts/verify_abi_crc.sh', 'configs/abi/gki/android17-6.18/stock.symvers',
                             str(evidence / 'built.symvers')], capture_output=True, text=True)
    (evidence / 'abi.log').write_text(result.stdout + result.stderr)
    summary = dict(state='RESEARCH ONLY; no KSU/SUSFS integration or qualification claimed', source=p['source'],
                   tools=specs, abi_exit=result.returncode, abi_log=result.stdout + result.stderr,
                   files={f.name: sha(f) for f in evidence.iterdir() if f.is_file()})
    (evidence / 'research.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary), flush=True)
    require(result.returncode == 0, 'pristine native CRC comparison failed; diagnostic retained')


if __name__ == '__main__':
    main()
