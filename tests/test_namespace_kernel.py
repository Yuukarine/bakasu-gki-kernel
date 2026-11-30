#!/usr/bin/env python3
"""Namespace experiment isolation, exact Kconfig delta and generated pre-core guards."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
from gki_profiles import profile, require, sha  # noqa: E402
from verify_ace3v_namespace_config import PROFILE, BASE, contract, check  # noqa: E402
from render_ace3v_namespace_ak3 import render  # noqa: E402
from render_universal_ak3 import PROPERTIES  # noqa: E402


class NamespaceKernel(unittest.TestCase):
    def setUp(self):
        self.p = profile(PROFILE)
        (ROOT / 'artifacts').mkdir(exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir=ROOT / 'artifacts', prefix='namespace-kconfig-test-')
        self.addCleanup(self.tmp.cleanup); self.d = Path(self.tmp.name)
        self.before = self.d / 'baseline'; self.after = self.d / 'candidate'
        values = dict(self.p['safety']['required'])
        values.update(CONFIG_UTS_NS='y', CONFIG_CGROUPS='y', CONFIG_CLANG_VERSION='170002', CONFIG_LLD_VERSION='170002', CONFIG_PAHOLE_VERSION='123')
        for key in self.p['safety']['match_baseline']:
            values.setdefault(key, 'n')
        values['CONFIG_PID_NS'] = 'n'
        self.before.write_text(''.join(f'{key}={value}\n' for key,value in values.items()))
        self.after.write_text(self.before.read_text().replace('CONFIG_PID_NS=n', 'CONFIG_PID_NS=y'))
        # Fixture profile pins only the fixture baseline; production contract is
        # separately exercised with the immutable enrolled hash by workflow.
        self.p['abi'] = dict(self.p['abi'], config_sha256=sha(self.before))

    def fixture_check(self):
        from unittest.mock import patch
        with patch('verify_ace3v_namespace_config.contract', return_value=self.p):
            return check(self.p, self.before, self.after)

    def test_profile_only_namespace_delta_and_no_inherited_runtime(self):
        p = contract(profile(PROFILE))
        self.assertNotIn('runtime_evidence', p)
        self.assertEqual(p['safety']['required']['CONFIG_USER_NS'], 'n')
        for path in [BASE, *(ROOT / 'profiles/gki').glob('*.yaml')]:
            s=path.read_text(); self.assertNotIn('transparent-namespaces', s)
        self.assertEqual(self.fixture_check()['changed'], {'CONFIG_PID_NS': ['n','y']})

    def test_candidate_mutations_rejected_without_loosening_kmi(self):
        good=self.after.read_text()
        for key in ['CONFIG_USER_NS','CONFIG_BPF_STREAM_PARSER','CONFIG_KPROBES','CONFIG_UPROBES','CONFIG_UPROBE_EVENTS','CONFIG_MODVERSIONS']:
            s=good
            import re
            s=re.sub('^'+key+'=.*\\n', '', s, flags=re.M)
            value='y' if key in ['CONFIG_USER_NS','CONFIG_BPF_STREAM_PARSER'] else 'n'
            self.after.write_text(s+f'{key}={value}\n')
            with self.assertRaises(ValueError, msg=key): self.fixture_check()
        self.after.write_text(good+'CONFIG_PID_NS=n\n')
        with self.assertRaisesRegex(ValueError,'duplicate'): self.fixture_check()

    def test_no_delta_or_fake_parent_rejected(self):
        self.after.write_text(self.before.read_text())
        with self.assertRaises(ValueError): self.fixture_check()
        p=profile(PROFILE);p['experiment']['baseline_profile_sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'parent hash'): contract(p)
        p=profile(PROFILE);p['source']['commit']='0'*40
        with self.assertRaisesRegex(ValueError,'golden build input'): contract(p)
        with self.assertRaises(ValueError): contract(profile(BASE))

    def test_launcher_and_verifier_positive_and_baseline_negative(self):
        for name in ['launch-ace3v-isolated.sh','verify-ace3v-cloak-runtime.sh']:
            for config,rc in [(self.before,1),(self.after,0)]:
                r=subprocess.run(['sh',str(ROOT/'scripts'/name),'--check-config',str(config)],capture_output=True,text=True)
                self.assertEqual(r.returncode,rc,r.stderr)
                self.assertIn('ISOLATION_CONFIG_PASS' if rc==0 else 'CONFIG_PID_NS=y required',r.stdout+r.stderr)

    def test_launcher_release_preflight_spoof_and_wrong_kmi(self):
        for release in ['6.1.118-android14-11-o-g8c2b4f1a9d3e', '6.1.118-android14-11-o-stock',
                        '6.1.118-android14-11-o-custom', '6.6.1-android15-0', '5.15.1-android13-0',
                        '6.1.118-android14-11-o-']:
            for cfg in (self.before, self.after):
                expected = 0 if cfg == self.after and release.startswith('6.1.118-android14-11-o-') and release[-1] != '-' else 1
                r = subprocess.run(['sh', 'scripts/launch-ace3v-isolated.sh', '--check-config', str(cfg), release],
                                   cwd=ROOT, capture_output=True, text=True)
                self.assertEqual(r.returncode, expected, r.stdout + r.stderr)

    def test_exp02_exact_enrollment_does_not_relax_crc_or_golden(self):
        from verify_ace3v_namespace_config import EXP02, expected_delta
        from unittest.mock import patch
        p = contract(profile(EXP02))
        self.assertEqual(p['experiment']['package_name'], 'ace3v-ak3-cloak-exp02')
        before = self.before.read_text()
        for key in expected_delta(p):
            if key != 'CONFIG_PID_NS': before += key + '=n\n'
        self.before.write_text(before)
        p['abi']['config_sha256'] = sha(self.before)
        after = before
        for key in expected_delta(p): after = after.replace(key + '=n', key + '=y')
        self.after.write_text(after)
        with patch('verify_ace3v_namespace_config.contract', return_value=p):
            self.assertEqual(check(p, self.before, self.after)['changed'], expected_delta(p))
            self.after.write_text(after.replace('CONFIG_BPF_STREAM_PARSER=n', 'CONFIG_BPF_STREAM_PARSER=y'))
            with self.assertRaises(ValueError): check(p, self.before, self.after)

    def replay_guards(self, cases):
        p=profile(PROFILE);text=render(p)
        self.assertNotIn('Exact Ace3V kernel release mismatch', text)
        self.assertIn('6.1.118-android14-11-o-*', text)
        self.assertLess(text.index('PJF110 / OP5958L1'),text.index('. tools/ak3-core.sh;'))
        (self.d/'tools').mkdir();(self.d/'bin').mkdir()
        (self.d/'anykernel.sh').write_text(text)
        (self.d/'tools/ak3-core.sh').write_text('echo CORE_TOUCHED\nsplit_boot() { :; }\nflash_boot() { echo FLASH; }\n')
        bodies={'getprop':'[ "$1" != "$TEST_FAIL_PROP" ] || exit 1; [ "$1" != "$TEST_PROP" ] || { echo SaMsUnG; exit; }; case "$1" in ro.product.model) echo "$TEST_MODEL";; ro.product.device) echo "$TEST_DEVICE";; *) echo OnePlus;; esac', 'uname':'echo "$TEST_RELEASE"','getconf':'echo "$TEST_PAGES"'}
        for name,body in bodies.items():
            f=self.d/'bin'/name;f.write_text('#!/bin/sh\n'+body+'\n');f.chmod(0o755)
        for overrides, expected in cases:
            with self.subTest(overrides=overrides):
                env=dict(os.environ, PATH=str(self.d/'bin')+':'+os.environ['PATH'],TEST_PROP='',TEST_FAIL_PROP='',TEST_RELEASE=p['release'],TEST_MODEL='PJF110',TEST_DEVICE='OP5958L1',TEST_PAGES='4096');env.update(overrides)
                r=subprocess.run(['sh','anykernel.sh'],cwd=self.d,env=env,capture_output=True,text=True)
                self.assertEqual(r.returncode,expected,r.stdout+r.stderr)
                self.assertEqual('CORE_TOUCHED' in r.stdout,expected == 0)
                self.assertEqual('FLASH' in r.stdout,expected == 0)

    def test_guard_accepts_spoofed_stock_custom_suffix_and_device_alias(self):
        cases = [({}, 0)]
        for release in ['6.1.118-android14-11-o-g8c2b4f1a9d3e',
                        '6.1.118-android14-11-o-other',
                        '6.1.118-android14-11-o-stock',
                        '6.1.118-android14-11-o-custom-abc123']:
            cases.append((dict(TEST_RELEASE=release), 0))
        for model,device in [('PJF110',''), ('OP5958L1',''), ('','OP5958L1'), ('Custom ROM','OP5958L1')]:
            cases.append((dict(TEST_MODEL=model,TEST_DEVICE=device), 0))
        self.replay_guards(cases)

    def test_guard_rejects_samsung_wrong_device_kmi_and_pages_before_core(self):
        cases = [(dict(TEST_PROP=prop), 1) for prop in PROPERTIES]
        for release in ['6.6.1-android15-0', '5.15.180-android13-8-o-stock',
                        '6.1.119-android14-11-o-stock', '6.1.118-android15-11-o-stock',
                        '6.1.118-android14-12-o-stock', '6.1.118-android14-11-other',
                        '6.1.118-android14-11-o', '6.1.118-android14-11-oo-stock', '']:
            cases.append((dict(TEST_RELEASE=release), 1))
        for model,device in [('OTHER','OTHER'), ('',''), ('PJF110-fake','OP5958L1-fake')]:
            cases.append((dict(TEST_MODEL=model,TEST_DEVICE=device), 1))
        for prop in ['ro.product.model', 'ro.product.device']:
            cases.append((dict(TEST_FAIL_PROP=prop), 1))
        for pages in ['16384','65536']:
            cases.append((dict(TEST_PAGES=pages), 1))
        self.replay_guards(cases)

    def test_offline_evidence_cannot_claim_boot_or_inherit_runtime(self):
        from verify_build_profile import evidence_gates
        self.assertEqual(evidence_gates(profile(PROFILE))['boot_smoke'], 'UNVERIFIED')
        self.assertEqual(evidence_gates(profile(BASE))['boot_smoke'], 'PASS')
        self.assertTrue(all(value=='PASS' for key,value in evidence_gates(profile(PROFILE)).items() if key!='boot_smoke'))

    def test_workflow_real_olddefconfig_and_abi_before_packaging(self):
        data=yaml.safe_load((ROOT/'.github/workflows/build-ace3v-namespace.yml').read_text())
        steps=data['jobs']['build']['steps'];joined='\n'.join(s.get('run','') for s in steps)
        self.assertIn('scripts/configure_ace3v_namespace.sh',joined)
        self.assertIn('--baseline-protected "$baseline"',joined)
        abi=next(i for i,s in enumerate(steps) if 'scripts/verify_abi_crc.sh' in s.get('run',''))
        consumer=next(i for i,s in enumerate(steps) if 'scripts/verify_radio_abi.sh --kernel Module.symvers' in s.get('run',''))
        package=next(i for i,s in enumerate(steps) if 'scripts/package_anykernel.sh' in s.get('run',''))
        self.assertLess(abi,package);self.assertLess(consumer,package)
        self.assertNotIn('gh release',joined);self.assertNotIn('gh workflow run build-oneplus',joined)
        self.assertIn('olddefconfig',(ROOT/'scripts/configure_ace3v_namespace.sh').read_text())


if __name__=='__main__': unittest.main(verbosity=2)
