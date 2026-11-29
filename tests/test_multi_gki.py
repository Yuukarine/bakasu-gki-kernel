#!/usr/bin/env python3
"""Offline policy/header/orchestration fixtures; NOT a real QEMU qualification."""
import copy
import gzip
import hashlib
import itertools
import json
import os
import pathlib
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
from gki_profiles import KMIS, GATES, config_gate, profile, release_gate, sha
from inspect_boot_payload import inspect
from verify_qemu_log import check


class MultiGki(unittest.TestCase):
    def setUp(self):
        (ROOT / '.tmp').mkdir(exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir=ROOT / '.tmp', prefix='multi-gki-fixture-')
        self.addCleanup(self.tmp.cleanup)
        self.d = pathlib.Path(self.tmp.name)
        self.op = ROOT / 'profiles/oplus/ace3v-6.1.118.yaml'
        self.aosp = ROOT / 'profiles/gki/android14-6.1.yaml'

    def write(self, name, value):
        path = self.d / name
        path.write_text(json.dumps(value) if isinstance(value, dict) else value)
        return path

    def policy(self):
        p = profile(self.aosp)
        p.pop('status', None)
        stock = self.write('stock.symvers', '0x1 symbol vmlinux\n')
        p['abi'].update(baseline_sha256=sha(stock), baseline_url='https://fixture.invalid/stock',
                        config_url='https://fixture.invalid/config', config_sha256='fixture-config', stock_symbols=1)
        p['patches']['qualified'] = True
        path = self.write('profile.yaml', p)
        p['_path'] = str(path)
        r = dict(profile=p['id'], route=p['route'], profile_sha256=sha(path),
                 source_commit=p['source']['commit'], gates={key: 'PASS' for key in GATES},
                 files={'stock.symvers': sha(stock)}, commands=[dict(argv=['observed-fixture'], exit=0)])
        return p, r

    def test_official_stg_crc_extraction_is_not_symbol_names(self):
        from enroll_google_abi import extract
        good = b'elf_symbol {\n  name: "symbol"\n  is_defined: true\n  crc: 0x123\n}\n'
        self.assertEqual(extract(good), '0x00000123\tsymbol\tgoogle-kmi\tEXPORT_SYMBOL\n')
        xml = b'<abi-corpus><elf-symbol name="symbol" is-defined="yes" crc="0x123"/></abi-corpus>'
        self.assertEqual(extract(xml), extract(good))
        with self.assertRaises(ValueError):
            extract(xml.replace(b' crc="0x123"', b''))
        for bad in (b'symbol\n', good.replace(b'  crc: 0x123\n', b''), good + good):
            with self.assertRaises(ValueError):
                extract(bad)

    def test_incremental_staging_index_retains_targets_and_rejects_changed_files(self):
        from stage_qualified_runs import staging_index
        for name in ('first', 'second'):
            d = self.d / name
            d.mkdir()
            payload = d / 'payload'
            payload.write_text(name)
            (d / 'manifest.json').write_text(json.dumps(dict(target=name, files={'payload': {'sha256': sha(payload)}})))
        self.assertEqual(set(staging_index(self.d)), {'first', 'second'})
        (self.d / 'first/payload').write_text('tampered')
        with self.assertRaisesRegex(ValueError, 'changed'):
            staging_index(self.d)

    def test_native618_musl_environment_does_not_mix_glibc_libraries(self):
        from research_gki_618 import native_environment
        p = profile(ROOT / 'profiles/gki/android17-6.18.yaml')
        env = native_environment(self.d, p, dict(PATH='/usr/bin', LD_LIBRARY_PATH='/unrelated/glibc'))
        self.assertEqual(env['LD_LIBRARY_PATH'], '')
        self.assertIn('/tools/linux_musl-x86/bin/pahole', env['PAHOLE'])
        self.assertIn('/rust/1.91.1.p4/bin', env['PATH'])
        self.assertTrue(env['LIBCLANG_PATH'].endswith('/clang/clang-r596125/lib'))
        self.assertEqual(env['KBUILD_GENDWARFKSYMS_STABLE'], '1')

    def test_device_discovery_cannot_be_promoted_or_build(self):
        from verify_device_candidate import candidate
        descriptors = list((ROOT / 'profiles/pixel').glob('*.json')) + list((ROOT / 'profiles/oplus/discovery').glob('*.json'))
        self.assertGreaterEqual(len(descriptors), 9)
        for path in descriptors:
            self.assertEqual(candidate(path)['state'], 'BLOCKED')
            r = subprocess.run([sys.executable, 'scripts/verify_device_candidate.py', str(path), '--build-ready'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn('BLOCKED', r.stderr)
        p = candidate(descriptors[0])
        p['devices'] = ['SAMSUNG']
        with self.assertRaisesRegex(ValueError, 'Samsung'):
            candidate(self.write('bad-device.json', p))

    def test_generated_guard_before_core_on_all_profiles(self):
        from render_universal_ak3 import render
        from verify_staging_guard import verify
        template = (ROOT / 'anykernel/gki/anykernel.sh').read_text()
        for path in (ROOT / 'profiles/gki').glob('*.yaml'):
            p = profile(path)
            installer = render(template, p)
            self.assertIn('5 Samsung property negatives', verify(installer, p))
            self.assertLess(installer.index('Samsung devices'), installer.index('. tools/ak3-core.sh;'))
            f = self.write('guarded.sh', installer)
            self.assertEqual(subprocess.run(['sh', '-n', str(f)]).returncode, 0)
        self.assertEqual(template, (ROOT / 'anykernel/gki/anykernel.sh').read_text())

    def test_samsung_profile_rejected_case_insensitive(self):
        for value in ('Samsung', 'sAmSuNg Galaxy', 'Vendor SAMSUNG'):
            p = profile(self.aosp)
            p['devices'].append(value)
            with self.assertRaisesRegex(ValueError, 'Samsung'):
                profile(self.write('bad-profile.yaml', p))

    def test_variant_roundtrips_and_deterministic_gzip(self):
        from stage_gki_bundle import image_variants
        raw = bytearray(4096)
        raw[56:60] = b'ARMd'
        image = self.d / 'raw'
        image.write_bytes(raw)
        image_variants(image, self.d)
        first = (self.d / 'Image.gz').read_bytes()
        image_variants(image, self.d)
        self.assertEqual(first, (self.d / 'Image.gz').read_bytes())
        self.assertEqual(gzip.decompress(first), raw)
        self.assertEqual(subprocess.run(['lz4', '-d', '-c', str(self.d / 'Image.lz4')],
                                        capture_output=True, check=True).stdout, raw)
        image.write_bytes(b'not ARM64')
        with self.assertRaisesRegex(ValueError, 'ARM64'):
            image_variants(image, self.d)

    def test_profiles_route_isolation_and_pins(self):
        for path in (ROOT / 'profiles').rglob('*.yaml'):
            p = profile(path)
            if p['route'] == 'aosp':
                self.assertFalse(p['patches']['oplus'])
                self.assertEqual(p['source']['url'], 'https://android.googlesource.com/kernel/common')
                self.assertEqual(p['packager']['template'], 'anykernel/gki')
            else:
                self.assertEqual(p['oplus']['protected_remaining'], 330)
                self.assertEqual(p['oplus']['allowlist'], {'rfkill': 15, 'tipc': 4})
                self.assertEqual(p['compiler']['clang'], 170002)
                self.assertEqual(p['compiler']['pahole'], 123)
        self.assertEqual(len(list((ROOT / 'profiles/gki').glob('*.yaml'))), 6)

    def test_all_six_official_reference_counts_hashes_and_source_commits(self):
        for path in (ROOT / 'profiles/gki').glob('*.yaml'):
            p = profile(path)
            directory = ROOT / 'configs/abi/gki' / p['kmi']
            provenance = json.loads((directory / 'provenance.json').read_text())
            table = directory / 'stock.symvers'
            self.assertEqual(p['abi']['baseline_sha256'], sha(table))
            self.assertEqual(provenance['source_commit'], p['source']['commit'])
            self.assertEqual(provenance['derived_symvers_sha256'], sha(table))
            self.assertEqual(p['abi']['stock_symbols'], len(table.read_text().splitlines()))
            self.assertIn(p['source']['commit'], provenance['url'])
            if p['abi']['config_sha256']:
                self.assertEqual(p['abi']['config_sha256'], sha(directory / 'stock.config'))

    def test_missing_oplus_baseline_blocks_profile(self):
        p = profile(self.op)
        del p['oplus']['consumer_sets']
        with self.assertRaises((ValueError, KeyError)):
            profile(self.write('bad.yaml', p))

    def test_oplus_patch_leak_blocks_aosp(self):
        p = profile(self.aosp)
        p['patches']['oplus'] = True
        with self.assertRaisesRegex(ValueError, 'leakage'):
            profile(self.write('bad.yaml', p))

    def test_cross_kmi_susfs_rejected(self):
        p = profile(self.aosp)
        p['patches']['qualified'] = True
        p['patches']['susfs']['branch'] = 'gki-android13-5.15'
        with self.assertRaisesRegex(ValueError, 'cross-KMI'):
            profile(self.write('bad.yaml', p))

    def test_template_cannot_build_or_release(self):
        for path in (ROOT / 'profiles/gki').glob('*.yaml'):
            r = subprocess.run([sys.executable, 'scripts/verify_profile.py', str(path), '--build-ready'],
                               cwd=ROOT, capture_output=True, text=True)
            p = profile(path)
            ready = (p.get('status') != 'blocked' and p['abi']['config_sha256']
                     and p['abi']['config_url'] and p['patches']['qualified'])
            self.assertEqual(r.returncode, 0 if ready else 1, r.stderr)
            if not ready:
                self.assertTrue('not yet enrolled' in r.stderr or 'not enrolled' in r.stderr or 'BLOCKED:' in r.stderr, r.stderr)
        r = subprocess.run([sys.executable, 'scripts/verify_profile.py', str(self.op), '--channel', 'stable'],
                           cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn('complete evidence bundle', r.stderr)

    def test_ci_verified_requires_all_five_observed_gates(self):
        p, r = self.policy()
        self.assertEqual(release_gate(p, r, self.d, 'ci-verified'), 'ci-verified')
        for key in GATES:
            broken = copy.deepcopy(r)
            del broken['gates'][key]
            with self.assertRaises(ValueError):
                release_gate(p, broken, self.d, 'beta')

    def test_stable_without_runtime_blocks(self):
        p, r = self.policy()
        with self.assertRaisesRegex(ValueError, 'reserved'):
            release_gate(p, r, self.d, 'stable')

    def test_runtime_must_match_exact_image(self):
        p, r = self.policy()
        p['route'] = r['route'] = 'oplus'
        p['id'] = r['profile'] = 'oplus/ace3v-6.1.118'
        runtime = self.write('runtime.json', dict(profile=p['id'], image_sha256='other-image', result='PASS'))
        p['runtime_evidence'] = dict(sha256=sha(runtime))
        r['files']['Image'] = sha(self.write('Image', 'test-image'))
        with self.assertRaisesRegex(ValueError, 'another Image'):
            release_gate(p, r, self.d, 'stable', runtime)

    def test_aosp_stable_rejected_even_with_runtime(self):
        p, r = self.policy()
        runtime = self.write('runtime.json', dict(profile=p['id'], image_sha256='fixture', result='PASS'))
        p['runtime_evidence'] = dict(sha256=sha(runtime))
        with self.assertRaisesRegex(ValueError, 'reserved'):
            release_gate(p, r, self.d, 'stable', runtime)

    def test_blocked_profile_requires_evidence_and_cannot_build(self):
        from gki_profiles import build_ready
        p = profile(self.aosp)
        p.pop('blockers', None)
        p.pop('provenance', None)
        p['status'] = 'blocked'
        p['patches']['qualified'] = False
        with self.assertRaisesRegex(ValueError, 'concrete blockers'):
            profile(self.write('blocked.yaml', p))
        p['blockers'] = ['Observed upstream patch does not apply']
        with self.assertRaisesRegex(ValueError, 'provenance'):
            profile(self.write('blocked.yaml', p))
        p['provenance'] = {'url': 'https://fixture.invalid/patch-check'}
        p = profile(self.write('blocked.yaml', p))
        with self.assertRaisesRegex(ValueError, 'BLOCKED'):
            build_ready(p)
        p['patches']['qualified'] = True
        with self.assertRaisesRegex(ValueError, 'cannot claim'):
            profile(self.write('blocked.yaml', p))

    def test_stale_evidence_and_hash_mismatch_block(self):
        p, r = self.policy()
        self.write('stock.symvers', 'tampered\n')
        with self.assertRaisesRegex(ValueError, 'tampered'):
            release_gate(p, r, self.d, 'beta')
        r['profile_sha256'] = 'fake'
        with self.assertRaisesRegex(ValueError, 'profile/report'):
            release_gate(p, r, self.d, 'beta')

    def test_empty_baseline_failed_command_and_path_escape_block(self):
        p, r = self.policy()
        p['abi']['baseline_sha256'] = None
        with self.assertRaisesRegex(ValueError, 'baseline'):
            release_gate(p, r, self.d, 'beta')
        p, r = self.policy()
        r['commands'][0]['exit'] = 1
        with self.assertRaisesRegex(ValueError, 'failed'):
            release_gate(p, r, self.d, 'beta')
        p, r = self.policy()
        r['files']['../escape'] = 'fake'
        with self.assertRaisesRegex(ValueError, 'escaped'):
            release_gate(p, r, self.d, 'beta')

    def log_fixture(self):
        names = ('SUSFS_LOGI', 'SUSFS_LOGE', 'SUSFS_LOGI_RL', 'SUSFS_LOGE_RL')
        return ('#ifdef CONFIG_KSU_SUSFS_ENABLE_LOG\n'
                + ''.join(f'#define {name}(fmt, ...) probe(fmt, ##__VA_ARGS__)\n' for name in names)
                + '#else\n#define SUSFS_LOGI(fmt, ...) \n#define SUSFS_LOGE(fmt, ...) \n#endif\n')

    def test_upstream_missing_nolog_macro_rejected_then_repaired(self):
        from integrate_gki_stack import verify_nolog_compat, repair_nolog_fallbacks
        bad = self.log_fixture() + 'void f(void) { SUSFS_LOGI_RL("x"); }\n'
        before = bad
        with self.assertRaisesRegex(ValueError, 'SUSFS_LOGI_RL'):
            verify_nolog_compat(bad)
        fixed = repair_nolog_fallbacks(bad)
        self.assertEqual(before, bad)
        verify_nolog_compat(fixed)
        self.assertEqual(fixed, repair_nolog_fallbacks(fixed))
        self.assertEqual(before.split('#else')[0], fixed.split('#else')[0])
        self.assertEqual(before.split('#endif')[1], fixed.split('#endif')[1])

    def test_nolog_every_enabled_macro_compiles_and_does_not_evaluate_arguments(self):
        from integrate_gki_stack import repair_nolog_fallbacks
        names = ('SUSFS_LOGI', 'SUSFS_LOGE', 'SUSFS_LOGI_RL', 'SUSFS_LOGE_RL')
        calls = ''.join(f'if (1) {name}("%d", undefined_argument); else return 2;\n'
                        f'{name}("no arguments");\n' for name in names)
        source = self.write('nolog.c', repair_nolog_fallbacks(self.log_fixture())
                            + 'int main(void) {\n' + calls + 'return 0; }\n')
        binary = self.d / 'nolog'
        result = subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Wunused', '-Werror',
                                 str(source), '-o', str(binary)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(subprocess.run([str(binary)]).returncode, 0)

    def test_nolog_enabled_branch_and_unknown_contract_fail_closed(self):
        from integrate_gki_stack import repair_nolog_fallbacks, verify_nolog_compat
        fixed = repair_nolog_fallbacks(self.log_fixture())
        for mutation in [fixed.replace('SUSFS_LOGE_RL(fmt, ...) do {}', 'SUSFS_LOGE_RL(x) do {}'),
                         fixed.replace('#define SUSFS_LOGE_RL(fmt, ...) do {} while (0)\n', '')]:
            with self.assertRaises(ValueError):
                verify_nolog_compat(mutation)
        for mutation in [self.log_fixture().replace('#else\n', '#else\nunknown_code();\n'),
                         self.log_fixture() + 'void f(void) { SUSFS_LOG_UNKNOWN("x"); }\n',
                         self.log_fixture().replace('#else', '#if OTHER\n#else'),
                         self.log_fixture() * 2,
                         self.log_fixture().replace('#define SUSFS_LOGI(fmt, ...) \n',
                                                     '#define SUSFS_LOGI(fmt, ...) side_effect()\n')]:
            with self.assertRaises(ValueError):
                repair_nolog_fallbacks(mutation)
        source = self.write('log-on.c', '#define CONFIG_KSU_SUSFS_ENABLE_LOG\n'
                            'static int count;\n#define probe(...) (++count)\n' + fixed
                            + 'int main(void) { SUSFS_LOGI("x"); SUSFS_LOGE("x"); '
                            'SUSFS_LOGI_RL("x"); SUSFS_LOGE_RL("x"); return count != 4; }\n')
        binary = self.d / 'log-on'
        result = subprocess.run(['cc', '-Wall', '-Wextra', '-Werror', str(source), '-o', str(binary)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(subprocess.run([str(binary)]).returncode, 0)

    def test_precompile_config_gate_preserves_exact_baseline(self):
        from gki_profiles import config_baseline_gate
        p = profile(self.aosp)
        rows = dict(p['safety']['required'])
        rows.update(CONFIG_CLANG_VERSION='170002', CONFIG_LLD_VERSION='170002', CONFIG_PAHOLE_VERSION='123')
        cfg = self.write('candidate.config', ''.join(k + '=' + v + '\n' for k, v in rows.items()))
        baseline = self.write('stock.config', cfg.read_text())
        p['abi']['config_sha256'] = sha(baseline)
        config_baseline_gate(p, cfg, baseline)
        baseline.write_text(baseline.read_text().replace('CONFIG_LTO_CLANG_THIN=y', '# CONFIG_LTO_CLANG_THIN is not set'))
        p['abi']['config_sha256'] = sha(baseline)
        with self.assertRaisesRegex(ValueError, 'baseline LTO mode mismatch'):
            config_baseline_gate(p, cfg, baseline)

    def test_aosp_lto_mode_normalization_and_negative_replay(self):
        from normalize_aosp_lto import set_choice, verify
        config = self.write('lto.config', '# CONFIG_LTO_NONE is not set\nCONFIG_LTO_CLANG_THIN=y\n')
        set_choice(config)
        self.assertEqual(verify(config)['CONFIG_LTO_CLANG_THIN'], 'y')
        before = config.read_text()
        set_choice(config)
        self.assertEqual(config.read_text(), before)
        config.write_text('CONFIG_LTO_NONE=y\n# CONFIG_LTO_CLANG_THIN is not set\n')
        with self.assertRaisesRegex(ValueError, 'CONFIG_LTO_NONE'):
            verify(config)

    def test_lto_and_struct_mutations_remain_hard_fail(self):
        from gki_profiles import config_baseline_gate
        p = profile(self.aosp)
        rows = dict(p['safety']['required'])
        rows.update(CONFIG_CLANG_VERSION='170002', CONFIG_LLD_VERSION='170002', CONFIG_PAHOLE_VERSION='123',
                    CONFIG_LTO_NONE='n', CONFIG_LTO_CLANG_FULL='n')
        candidate = self.write('candidate-lto.config', ''.join(k + '=' + v + '\n' for k, v in rows.items()))
        baseline = self.write('baseline-lto.config', candidate.read_text())
        p['abi']['config_sha256'] = sha(baseline)
        config_baseline_gate(p, candidate, baseline)
        candidate.write_text(candidate.read_text().replace('CONFIG_LTO_CLANG_THIN=y', '# CONFIG_LTO_CLANG_THIN is not set'))
        with self.assertRaisesRegex(ValueError, 'CONFIG_LTO_CLANG_THIN'):
            config_baseline_gate(p, candidate, baseline)
        for flag in ('CONFIG_LTO_NONE', 'CONFIG_LTO_CLANG_FULL', 'CONFIG_LTO_UNEXPECTED',
                     'CONFIG_BPF_STREAM_PARSER'):
            changed = dict(rows, **{flag: 'y'})
            candidate.write_text(''.join(k + '=' + v + '\n' for k, v in changed.items()))
            with self.assertRaisesRegex(ValueError, 'LTO mode|struct/KMI baseline change'):
                config_baseline_gate(p, candidate, baseline)
        baseline.write_text('tampered')
        with self.assertRaisesRegex(ValueError, 'not pinned'):
            config_baseline_gate(p, candidate, baseline)

    def test_lto_replay_baseline_candidate_and_wrong_route(self):
        from gki_profiles import config_baseline_gate
        from normalize_aosp_lto import set_choice, verify
        p = profile(self.aosp)
        rows = dict(p['safety']['required'])
        rows.update(CONFIG_CLANG_VERSION='170002', CONFIG_LLD_VERSION='170002', CONFIG_PAHOLE_VERSION='123',
                    CONFIG_LTO_NONE='y', CONFIG_LTO_CLANG_FULL='n', CONFIG_LTO_CLANG_THIN='n')
        original = ''.join(k + '=' + v + '\n' for k, v in rows.items())
        baseline = self.write('replay-stock.config', original)
        candidate = self.write('replay-candidate.config', original)
        for path in (baseline, candidate):
            set_choice(path, p['lto_mode'])
            verify(path, p['lto_mode'])
        self.assertEqual(baseline.read_bytes(), candidate.read_bytes())
        p['abi']['config_sha256'] = sha(baseline)
        config_baseline_gate(p, candidate, baseline)
        for wrong in (self.op, ROOT / 'profiles/gki/android17-6.18.yaml'):
            before = candidate.read_bytes()
            result = subprocess.run([sys.executable, 'scripts/normalize_aosp_lto.py',
                                     '--profile', str(wrong), '--config', str(candidate)],
                                    cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(before, candidate.read_bytes())
        duplicate = self.write('duplicate.config', 'CONFIG_LTO_CLANG_THIN=y\nCONFIG_LTO_CLANG_THIN=y\n')
        with self.assertRaisesRegex(ValueError, 'duplicate config'):
            verify(duplicate)

    def test_legacy_olddefconfig_toolchain_contract(self):
        builder = (ROOT / 'scripts/build_gki.sh').read_text()
        workflow = (ROOT / '.github/workflows/build-gki.yml').read_text()
        for text in (builder, workflow):
            for command in text.splitlines():
                if 'make -C ' in command and any(x in command for x in ('olddefconfig', 'gki_defconfig')):
                    for arg in ('LLVM=1', 'LLVM_IAS=1', 'CC=clang', 'LD=ld.lld',
                                'CROSS_COMPILE=aarch64-linux-gnu-', 'CROSS_COMPILE_COMPAT=arm-linux-gnueabi-'):
                        self.assertIn(arg, command)
        for symbol in ('CONFIG_LTO_CLANG_THIN', 'CONFIG_LTO_CLANG_FULL', 'CONFIG_BPF_STREAM_PARSER'):
            self.assertIn(symbol, profile(self.aosp)['safety']['match_baseline'])

    def test_branch_kconfig_safety(self):
        p = profile(self.op)
        rows = dict(p['safety']['required'])
        rows.update(CONFIG_CLANG_VERSION='170002', CONFIG_LLD_VERSION='170002', CONFIG_PAHOLE_VERSION='123')
        path = self.write('kernel.config', ''.join(k + '=' + v + '\n' for k, v in rows.items()))
        config_gate(p, path)
        for flag in ('CONFIG_BPF_STREAM_PARSER', 'CONFIG_MODULE_FORCE_LOAD', 'CONFIG_NOMOUNT'):
            path.write_text(''.join(k + '=' + v + '\n' for k, v in dict(rows, **{flag: 'y'}).items()))
            with self.assertRaisesRegex(ValueError, 'forbidden'):
                config_gate(p, path)
        rows['CONFIG_PAHOLE_VERSION'] = '124'
        path.write_text(''.join(k + '=' + v + '\n' for k, v in rows.items()))
        with self.assertRaisesRegex(ValueError, 'toolchain mismatch'):
            config_gate(p, path)

    @staticmethod
    def boot(version, payload, ramdisk=b''):
        header = bytearray(4096)
        header[:8] = b'ANDROID!'
        struct.pack_into('<4I', header, 8, len(payload), len(ramdisk), 0, 1580 if version == 3 else 1584)
        struct.pack_into('<I', header, 40, version)
        pad = lambda x: x + bytes((-len(x)) % 4096)
        return bytes(header) + pad(payload) + pad(ramdisk)

    def test_all_oems_boot3_boot4_compression_and_no_ramdisk(self):
        raw = bytearray(1024)
        raw[56:60] = b'ARMd'
        payloads = {'raw': bytes(raw), 'gzip': gzip.compress(raw)}
        for flag in ('-z', '-l'):
            r = subprocess.run(['lz4', flag, '-c'], input=raw, capture_output=True, check=True)
            payloads['lz4' if flag == '-z' else 'lz4-legacy'] = r.stdout
        for vendor, kmi in itertools.product(('Xiaomi', 'RedMagic', 'Lenovo', 'Nothing', 'Motorola', 'Sony', 'ASUS', 'Vivo', 'iQOO', 'Pixel', 'OnePlus', 'Realme', 'OPPO'), KMIS):
            for version in (3, 4):
                for name, payload in payloads.items():
                    for ramdisk in (b'', b'ramdisk'):
                        with self.subTest(vendor=vendor, kmi=kmi, header=version, compression=name, ramdisk=bool(ramdisk)):
                            image = self.boot(version, payload, ramdisk)
                            before = hashlib.sha256(image).hexdigest()
                            report = inspect(image)
                            self.assertEqual(report['header_version'], version)
                            self.assertEqual(report['compression'], name)
                            self.assertEqual(before, hashlib.sha256(image).hexdigest())

    def test_universal_packager_preserves_fixture_input_and_routes(self):
        import zipfile
        framework = self.d / 'framework'
        for name in ('META-INF/com/google/android/update-binary', 'META-INF/com/google/android/updater-script',
                     'tools/ak3-core.sh', 'tools/magiskboot', 'tools/busybox'):
            path = framework / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('#!/bin/sh\nexit 0\n')
            path.chmod(0o755)
        raw = bytearray(1024)
        raw[56:60] = b'ARMd'
        payloads = [bytes(raw), gzip.compress(raw),
                    subprocess.run(['lz4', '-z', '-c'], input=raw, capture_output=True, check=True).stdout]
        image = self.d / 'Image'
        image.write_bytes(raw)
        for version in (3, 4):
            for compression, payload in zip(('raw', 'gzip', 'lz4'), payloads):
                boot = self.d / 'boot.img'
                boot.write_bytes(self.boot(version, payload))
                original = sha(boot)
                result = subprocess.run(['bash', 'scripts/package_anykernel.sh', '--profile', str(self.aosp), '--template', 'anykernel/../anykernel/gki/',
                                         '--ak3-template-dir', str(framework), '--image', str(image),
                                         '--stock-boot', str(boot), '--name', 'fixture', '--output-dir', str(self.d / 'package')],
                                        cwd=ROOT, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn('"compression": "' + compression + '"', result.stdout)
                self.assertEqual(original, sha(boot))
                with zipfile.ZipFile(self.d / 'package/fixture.zip') as z:
                    self.assertEqual(z.read('Image'), raw)
                    from render_universal_ak3 import render
                    self.assertEqual(z.read('anykernel.sh'), render((ROOT / 'anykernel/gki/anykernel.sh').read_text(), profile(self.aosp)).encode())
                package = self.d / 'package/fixture.zip'
                self.assertEqual(sha(package), package.with_suffix('.zip.sha256').read_text().split()[0])

    def test_real_ktool_end_to_end_aosp_fixture_and_tampered_image(self):
        import zipfile
        from gki_profiles import parse_config
        p = profile(self.aosp)
        p.pop('status', None)
        p['patches']['qualified'] = True
        cfg = parse_config(ROOT / 'configs/bakasu_stealth.fragment')
        cfg.update(parse_config(ROOT / 'configs/gki_extras.fragment'))
        cfg.update(p['safety']['required'])
        cfg.update(CONFIG_DEBUG_FS='y', CONFIG_FTRACE='y', CONFIG_AUDIT='y', CONFIG_PRINTK='y',
                   CONFIG_CLANG_VERSION='170002', CONFIG_LLD_VERSION='170002', CONFIG_PAHOLE_VERSION='123')
        config = self.write('config', ''.join(k + '=' + v + '\n' for k, v in cfg.items()))
        stock = self.write('stock', '0x1 fixture_symbol vmlinux EXPORT_SYMBOL\n')
        p['abi'].update(baseline_sha256=sha(stock), config_sha256=sha(config), stock_symbols=1,
                        baseline_url='https://fixture.invalid/stock', config_url='https://fixture.invalid/config')
        core = b'#!/bin/sh\n# offline fixture, not upstream/boot evidence\n'
        p['packager']['core_sha256'] = hashlib.sha256(core).hexdigest()
        p['packager']['framework_sha256'] = {'tools/ak3-core.sh': hashlib.sha256(core).hexdigest()}
        locked = self.write('fixture-profile.yaml', p)
        raw = bytearray(64)
        raw[56:60] = b'ARMd'
        banner = ('Linux version ' + p['release'] + ' (build-user@build-host) '
                  '(clang version 17.0.2, LLD 17.0.2) #1 SMP PREEMPT ' + p['source']['timestamp'])
        raw += banner.encode() + b'\x00IKCFG_ST' + gzip.compress(config.read_bytes()) + b'IKCFG_ED'
        image = self.d / 'fixture-Image'
        image.write_bytes(raw)
        package = self.d / 'fixture.zip'
        with zipfile.ZipFile(package, 'w') as z:
            for name, data in {'Image': raw, 'anykernel.sh': __import__('render_universal_ak3').render((ROOT / 'anykernel/gki/anykernel.sh').read_text(), profile(self.aosp)).encode(),
                               'tools/ak3-core.sh': core, 'tools/magiskboot': b'fixture', 'tools/busybox': b'fixture',
                               'META-INF/com/google/android/update-binary': b'fixture',
                               'META-INF/com/google/android/updater-script': b'fixture'}.items():
                info = zipfile.ZipInfo(name)
                info.external_attr = 0o100755 << 16
                z.writestr(info, data)
        log = self.write('qemu-fixture.log', self.active_log())
        out = self.d / 'bundle'
        args = [sys.executable, 'scripts/verify_build_profile.py', '--profile', str(locked),
                '--image', str(image), '--config', str(config), '--stock-config', str(config),
                '--stock', str(stock), '--built', str(stock), '--zip', str(package),
                '--qemu-log', str(log), '--output', str(out)]
        result = subprocess.run(args, cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        report = json.loads((out / 'report.json').read_text())
        p['_path'] = str(locked)
        self.assertEqual(release_gate(p, report, out, 'ci-verified'), 'ci-verified')
        image.write_bytes(raw.replace(b'build-user@build-host', b'runner@runnervm00000'))
        bad = subprocess.run(args, cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)
        self.assertIn('runner metadata', bad.stderr)

    def test_corrupt_boot_rejected(self):
        raw = bytearray(1024)
        raw[56:60] = b'ARMd'
        good = self.boot(4, raw)
        for bad in (b'', good[:-1], good.replace(b'ARMd', b'NOPE'), self.boot(4, b'\x1f\x8bcorrupt')):
            with self.assertRaises((ValueError, OSError, EOFError)):
                inspect(bad)

    def active_log(self):
        features = ('SUS_PATH', 'SUS_MOUNT', 'SUS_KSTAT', 'SPOOF_UNAME',
                    'SPOOF_CMDLINE_OR_BOOTCONFIG', 'OPEN_REDIRECT', 'SUS_MAP')
        return ('Linux version fixture\nKernelSU version initialized\nKTOOL_INIT_OK\n'
                'SUSFS_QUERY version_rc=0 errno=0 status=0 features_rc=0 errno=0 status=0 variant_rc=0 errno=0 status=0\n'
                'SUSFS_RUNTIME_VERSION=v2.4.0\nSUSFS_RUNTIME_VARIANT=GKI\n'
                'SUSFS_RUNTIME_FEATURES_BEGIN\n'
                + ''.join('CONFIG_KSU_SUSFS_' + x + '\n' for x in features)
                + 'SUSFS_RUNTIME_FEATURES_END\nSUSFS_RUNTIME_PASS status=0 queries=3\nKTOOL_POWEROFF\n')

    def test_qemu_no_banner_only_or_panic_timeout_success(self):
        good = self.active_log()
        self.assertIn('PASS', check(good))
        for bad in ('Linux version fixture', good + 'Kernel panic', good + 'WARNING: fault',
                    good.replace('status=0', 'status=126'), good.replace('KTOOL_POWEROFF', ''),
                    good.replace('v2.4.0', 'absent'), good.replace('CONFIG_KSU_SUSFS_SUS_MAP\n', ''),
                    good.replace('SUSFS_RUNTIME_PASS', 'susfs initialized'),
                    good + 'SUSFS_RUNTIME_FAIL',
                    good.replace('SUSFS_RUNTIME_FEATURES_END', 'CONFIG_KSU_SUSFS_ENABLE_LOG\nSUSFS_RUNTIME_FEATURES_END'),
                    good.replace('KTOOL_INIT_OK', 'KTOOL_POWEROFF').replace('queries=3', 'queries=0')):
            with self.assertRaises(ValueError):
                check(bad)

    def test_same_native_probe_fails_without_susfs(self):
        # Actual query with invalid reboot magics on the host: no KSU fd,
        # no state-changing ioctl, no valid Linux reboot magic/command.
        source = self.write('absent.c', '#include "susfs_runtime_probe.h"\nint main(void) { return susfs_runtime_probe(); }\n')
        binary = self.d / 'absent'
        subprocess.run(['cc', '-Wall', '-Wextra', '-Werror', '-Itests/fixtures', str(source), '-o', str(binary)], check=True)
        r = subprocess.run([str(binary)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('status=126', r.stdout)
        self.assertIn('SUSFS_RUNTIME_FAIL', r.stdout)
        self.assertNotIn('SUSFS_RUNTIME_PASS', r.stdout)

    def test_probe_rejects_successful_syscall_without_reply(self):
        source = self.write('empty.c', '#define KTOOL_SUSFS_QUERY(cmd, ptr) ((void)(cmd), (void)(ptr), 0L)\n'
                            '#include "susfs_runtime_probe.h"\nint main(void) { return susfs_runtime_probe(); }\n')
        binary = self.d / 'empty'
        subprocess.run(['cc', '-Wall', '-Wextra', '-Werror', '-Itests/fixtures', str(source), '-o', str(binary)], check=True)
        r = subprocess.run([str(binary)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn('SUSFS_RUNTIME_FAIL', r.stdout)
        self.assertNotIn('SUSFS_RUNTIME_PASS', r.stdout)

    def test_legacy_pahole_capability_and_modern_config_remain_strict(self):
        from verify_legacy_pahole import validate
        legacy = profile(ROOT / 'profiles/gki/android12-5.10.yaml')
        for path in (ROOT / 'profiles/gki').glob('*.yaml'):
            p = profile(path)
            if p['kmi'] == 'android17-6.18':
                continue
            values = dict(p['safety']['required'])
            values.update(CONFIG_CLANG_VERSION=str(p['compiler']['clang']),
                          CONFIG_LLD_VERSION=str(p['compiler']['lld']))
            cfg = self.write('legacy-config', ''.join(k + '=' + v + '\n' for k, v in values.items()))
            if p['kmi'] == 'android12-5.10':
                config_gate(p, cfg)
            else:
                with self.assertRaisesRegex(ValueError, 'CONFIG_PAHOLE_VERSION'):
                    config_gate(p, cfg)
                cfg.write_text(cfg.read_text() + 'CONFIG_PAHOLE_VERSION=' + str(p['compiler']['pahole']) + '\n')
                config_gate(p, cfg)
        evidence = dict(source_commit=legacy['source']['commit'], tools_commit=legacy['build_tools']['commit'],
                        native_config_symbol=False, binary_sha256=legacy['compiler']['pahole_sha256'],
                        native_kconfig_sha256=legacy['compiler']['native_kconfig_sha256'],
                        command=dict(argv=['pahole', '--version'], exit=0, stdout='v1.19\n', stderr=''))
        validate(legacy, evidence)
        for key, value in [('binary_sha256', 'bad'), ('source_commit', 'bad'),
                           ('native_config_symbol', True), ('native_kconfig_sha256', 'bad')]:
            bad = copy.deepcopy(evidence)
            bad[key] = value
            with self.assertRaises(ValueError):
                validate(legacy, bad)
        for key, value in [('stdout', 'v1.23\n'), ('exit', 1), ('argv', ['echo', 'v1.19'])]:
            bad = copy.deepcopy(evidence)
            bad['command'][key] = value
            with self.assertRaises(ValueError):
                validate(legacy, bad)
        with self.assertRaisesRegex(ValueError, '5.10-only'):
            validate(profile(self.aosp), evidence)
        script = (ROOT / 'scripts/build_gki.sh').read_text()
        self.assertLess(script.index('scripts/verify_legacy_pahole.py'), script.index(' gki_defconfig'))
        self.assertIn('validate(p, json.loads(evidence.read_text()))', (ROOT / 'scripts/verify_build_profile.py').read_text())

    def test_native_612_recipe_cannot_silently_use_genksyms_or_drop_rust(self):
        from gki_profiles import config_baseline_gate
        from normalize_aosp_lto import set_choice, verify
        p = profile(ROOT / 'profiles/gki/android16-6.12.yaml')
        self.assertEqual(p['lto_mode'], 'none')
        self.assertEqual(p['crc_mode'], 'gendwarfksyms')
        rows = dict(p['safety']['required'])
        rows.update(CONFIG_CLANG_VERSION=str(p['compiler']['clang']),
                    CONFIG_LLD_VERSION=str(p['compiler']['lld']),
                    CONFIG_PAHOLE_VERSION=str(p['compiler']['pahole']))
        candidate = self.write('native612.config', ''.join(k + '=' + v + '\n' for k, v in rows.items()))
        set_choice(candidate, 'none')
        verify(candidate, 'none')
        baseline = self.write('native612-stock.config', candidate.read_text())
        p['abi']['config_sha256'] = sha(baseline)
        config_baseline_gate(p, candidate, baseline)
        for name in ('CONFIG_LTO_CLANG_THIN', 'CONFIG_GENKSYMS', 'CONFIG_BPF_STREAM_PARSER'):
            candidate.write_text(baseline.read_text().replace('# ' + name + ' is not set\n', '')
                                 + name + '=y\n')
            with self.assertRaises(ValueError):
                config_baseline_gate(p, candidate, baseline)
        for name in ('CONFIG_GENDWARFKSYMS', 'CONFIG_RUST', 'CONFIG_ANDROID_WRAPFD', 'CONFIG_ASHMEM'):
            candidate.write_text(baseline.read_text().replace(name + '=y', '# ' + name + ' is not set'))
            with self.assertRaises(ValueError):
                config_baseline_gate(p, candidate, baseline)
        from gki_profiles import parse_config
        values = parse_config(ROOT / 'configs/bakasu_stealth.fragment')
        values.update(parse_config(ROOT / 'configs/gki_extras.fragment'))
        values.update(rows)
        values.update({key: 'y' for key in ('CONFIG_DEBUG_FS', 'CONFIG_KPROBES', 'CONFIG_FTRACE',
                                           'CONFIG_AUDIT', 'CONFIG_PRINTK')})
        candidate.write_text(''.join(k + '=' + v + '\n' for k, v in values.items()))
        set_choice(candidate, 'none')
        binary = ROOT / 'tools/ktool/target/release/ktool'
        args = [str(binary), 'verify-kconfig', '--config', str(candidate), '--branch',
                'aosp-gki-gendwarf', '--fragments', str(ROOT / 'configs')]
        result = subprocess.run(args, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        candidate.write_text(candidate.read_text() + 'CONFIG_GENKSYMS=y\n')
        self.assertNotEqual(subprocess.run(args, capture_output=True).returncode, 0)
        bad = profile(self.aosp)
        bad['lto_mode'] = 'none'
        with self.assertRaises(ValueError):
            profile(self.write('bad-mode.yaml', bad))

    def test_native_bindgen_survives_kbuild_environment_override(self):
        import os
        from prepare_profile_sources import native_rust_path
        rust = self.d / 'pinned-rust'
        bindgen = self.d / 'pinned-clang-tools/bin/bindgen'
        bindgen.parent.mkdir(parents=True)
        bindgen.write_text('#!/bin/sh\necho pinned-native-bindgen\n')
        bindgen.chmod(0o755)
        makefile = self.write('native-tool.mk', 'BINDGEN = bindgen\nall:\n\t@$(BINDGEN) --version\n')
        env = dict(os.environ, BINDGEN='/wrong/environment-only-bindgen',
                   PATH=native_rust_path(rust, bindgen) + os.environ['PATH'])
        result = subprocess.run(['make', '-f', str(makefile)], env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, 'pinned-native-bindgen\n')

    def test_workflow_gate_order_and_no_oplus_leak(self):
        import yaml
        gki = yaml.safe_load((ROOT / '.github/workflows/build-gki.yml').read_text())
        self.assertEqual(gki['jobs']['package']['needs'], ['build', 'qemu-arm64'])
        self.assertEqual(gki['jobs']['qemu-arm64']['needs'], 'build')
        qemu_deps = next(step['run'] for step in gki['jobs']['qemu-arm64']['steps']
                         if step.get('name') == 'QEMU host dependencies')
        self.assertIn('libc6-dev-arm64-cross', qemu_deps)
        self.assertIn('ipxe-qemu', qemu_deps)
        text = (ROOT / '.github/workflows/build-gki.yml').read_text()
        self.assertNotIn('faster-sdp', text)
        self.assertNotIn('prepare_rom_module_exports', text)
        op = yaml.safe_load((ROOT / '.github/workflows/build-oneplus.yml').read_text())
        steps = op['jobs']['build']['steps']
        self.assertTrue(any('baseline-protected' in s.get('run', '') for s in steps))
        self.assertTrue(any('verify_build_profile.py' in s.get('run', '') for s in steps))


if __name__ == '__main__':
    unittest.main(verbosity=2)
