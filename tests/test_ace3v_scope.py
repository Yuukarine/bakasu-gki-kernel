#!/usr/bin/env python3
"""Scope source-overlay/config contracts. Kernel compilation is a separate real CI gate."""
import copy
import hashlib
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from gki_profiles import profile, sha
from verify_ace3v_namespace_config import SCOPE, PROFILE, BASE, contract, check
from integrate_ace3v_scope import FILE_PATCHES, integrate


class Scope(unittest.TestCase):
    def setUp(self):
        (ROOT / 'artifacts').mkdir(exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir=ROOT / 'artifacts', prefix='scope-test-')
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)
        self.p = profile(SCOPE)

    def source_fixture(self):
        values = {
            'security/Kconfig': 'menu "Security"\nendmenu\n',
            'security/Makefile': '# Security\n',
        }
        for rel, header, _, hunks in FILE_PATCHES:
            extra = ''
            if rel == 'kernel/exit.c':
                extra = 'void release_task(struct task_struct *p)\n{\n'
            elif rel == 'fs/exec.c':
                extra = 'int begin_new_exec(struct linux_binprm * bprm)\n{\n'
            body = header + extra + '\n'.join(anchor for anchor, _ in hunks) + '\n}\n'
            values[rel] = body
        for name, value in values.items():
            f = self.d / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(value)

    def test_profile_inherits_parent_and_only_new_bool(self):
        p = contract(self.p)
        parent = profile(PROFILE)
        for key in ('source', 'compiler', 'patches', 'abi', 'oplus', 'packager'):
            self.assertEqual(p[key], parent[key])
        self.assertEqual(p['experiment']['scope_parent']['allowed_delta'], {'CONFIG_ACE3V_SCOPE': ['n', 'y']})
        for path in (BASE, PROFILE, *list((ROOT / 'profiles/gki').glob('*.yaml'))):
            self.assertNotIn('CONFIG_ACE3V_SCOPE', path.read_text())
        text = (ROOT / 'security/ace3v_scope/Kconfig').read_text()
        self.assertIn('default n', text)
        self.assertIsNone(re.search(r'^\s*(select|imply)\s+', text, re.M))
        p['safety']['required']['CONFIG_IPC_NS'] = 'y'
        with self.assertRaises(ValueError):
            contract(p)

    def test_overlay_idempotent_exact_files_and_subsystem_hooks(self):
        self.source_fixture()
        first = integrate(self.d, self.p)
        self.assertEqual(first, integrate(self.d, self.p, True))
        self.assertEqual(first, integrate(self.d, self.p))
        expected_files = {
            *(rel for rel, _, _, _ in FILE_PATCHES),
            'security/Kconfig',
            'security/Makefile',
            *('security/ace3v_scope/' + f for f in ('Kconfig', 'Makefile', 'ace3v_scope.h', 'ace3v_scope.c')),
        }
        self.assertEqual(set(first), expected_files)
        ex = (self.d / 'fs/exec.c').read_text()
        self.assertLess(ex.index('bprm->mm = NULL'), ex.index('ace3v_scope_task_cleanup(me)'))
        self.assertIn('repeat:\n\tace3v_scope_task_cleanup(p);', (self.d / 'kernel/exit.c').read_text())
        self.assertIn('ACE3V_SCOPE_PRCTL_OPTION', (self.d / 'kernel/sys.c').read_text())
        self.assertIn('ace3v_scope_task_hidden', (self.d / 'fs/proc/base.c').read_text())
        self.assertIn('ace3v_scope_sock_hidden', (self.d / 'net/ipv4/inet_diag.c').read_text())
        self.assertIn('ace3v_scope_hide_uprobes_vma', (self.d / 'fs/proc/task_mmu.c').read_text())
        c = (ROOT / 'security/ace3v_scope/ace3v_scope.c').read_text()
        for table in ('pid_ht', 'uid_ht', 'port_ht', 'mm_ht'):
            self.assertIn('DEFINE_HASHTABLE(' + table, c)
        for token in (
            'rcu_read_lock()', 'spin_lock_irqsave(', 'call_rcu(', 'queue_work(',
            'mmgrab(', 'mmdrop(', 'get_task_struct(', 'put_task_struct(',
            'uid_eq(current_uid(), GLOBAL_ROOT_UID)', 'capable(CAP_SYS_ADMIN)',
        ):
            self.assertIn(token, c)
        for token in ('EXPORT_SYMBOL', 'SYSCALL_DEFINE', 'proc_create', 'misc_register', 'printk(', 'pr_info('):
            self.assertNotIn(token, c)
        self.assertEqual(
            re.findall(r'^struct (\w+) \{', c, re.M),
            ['scope_pid_entry', 'scope_uid_entry', 'scope_port_entry', 'scope_mm_entry'],
        )
        self.assertIn('-Werror=unused-function', (ROOT / 'security/ace3v_scope/Makefile').read_text())

    def test_overlay_negative_no_partial_writes_or_golden_application(self):
        self.source_fixture()
        path = self.d / 'fs/exec.c'
        path.write_text(path.read_text().replace('bprm->mm = NULL', 'bprm->mm = changed'))
        before = {str(p): p.read_bytes() for p in self.d.rglob('*') if p.is_file()}
        with self.assertRaisesRegex(ValueError, 'anchor drift'):
            integrate(self.d, self.p)
        self.assertEqual(before, {str(p): p.read_bytes() for p in self.d.rglob('*') if p.is_file()})
        with self.assertRaises(ValueError):
            integrate(self.d, profile(PROFILE))
        with self.assertRaises(ValueError):
            integrate(ROOT, self.p)

    def test_config_exact_cloak_delta_and_negative_core_flags(self):
        values = {
            **self.p['safety']['required'],
            'CONFIG_PID_NS': 'n',
            'CONFIG_ACE3V_SCOPE': 'n',
            'CONFIG_CLANG_VERSION': '170002',
            'CONFIG_LLD_VERSION': '170002',
            'CONFIG_PAHOLE_VERSION': '123',
        }
        for flag in self.p['safety']['match_baseline']:
            values.setdefault(flag, 'n')
        values.update(CONFIG_UTS_NS='y', CONFIG_BPF_EVENTS='y')
        baseline = self.d / 'baseline'
        candidate = self.d / 'candidate'
        baseline.write_text(''.join(k + '=' + v + '\n' for k, v in values.items() if k != 'CONFIG_ACE3V_SCOPE'))
        text = baseline.read_text().replace('CONFIG_PID_NS=n', 'CONFIG_PID_NS=y')
        parent_hash = hashlib.sha256(text.encode()).hexdigest()
        good = text + 'CONFIG_ACE3V_SCOPE=y\n'
        candidate.write_text(good)
        p = copy.deepcopy(self.p)
        p['abi']['config_sha256'] = sha(baseline)
        with patch('verify_ace3v_namespace_config.contract', return_value=p), \
                patch('verify_ace3v_namespace_config.SCOPE_PARENT_CONFIG_SHA', parent_hash):
            self.assertEqual(set(check(p, baseline, candidate)['changed']), {'CONFIG_PID_NS', 'CONFIG_ACE3V_SCOPE'})
            for flag in ('CGROUP_PIDS', 'IPC_NS', 'BPF_STREAM_PARSER', 'USER_NS'):
                candidate.write_text(good.replace('CONFIG_' + flag + '=n\n', '') + 'CONFIG_' + flag + '=y\n')
                with self.assertRaises(ValueError, msg=flag):
                    check(p, baseline, candidate)
            for flag in ('UTS_NS', 'BPF_EVENTS', 'KPROBES', 'UPROBES', 'UPROBE_EVENTS'):
                candidate.write_text(good.replace('CONFIG_' + flag + '=y', 'CONFIG_' + flag + '=n'))
                with self.assertRaises(ValueError, msg=flag):
                    check(p, baseline, candidate)
            candidate.write_text(good + 'CONFIG_UNREQUESTED=y\n')
            with self.assertRaises(ValueError):
                check(p, baseline, candidate)

    def test_dedicated_workflow_reuses_real_abi_and_cannot_release(self):
        w = yaml.safe_load((ROOT / '.github/workflows/build-oneplus.yml').read_text())
        self.assertEqual(w['jobs']['namespace-experiment']['with']['scope_registry'], '${{ inputs.scope_registry }}')
        self.assertIn('!inputs.scope_registry', w['jobs']['build']['if'])
        self.assertIn('inputs.scope_registry', w['jobs']['namespace-experiment']['if'])
        s = (ROOT / '.github/workflows/build-ace3v-namespace.yml').read_text()
        for token in (
            '--baseline-protected', 'scripts/build_oneplus.sh', 'scripts/verify_abi_crc.sh',
            'scripts/verify_wifi_abi.sh --kernel Module.symvers',
            'scripts/verify_radio_abi.sh --kernel Module.symvers',
            'scope-compile-command.txt', 'scripts/verify_build_profile.py',
        ):
            self.assertIn(token, s)
        from verify_build_profile import evidence_gates
        self.assertEqual(evidence_gates(self.p)['boot_smoke'], 'UNVERIFIED')
        self.assertNotIn('gh release create', s)


if __name__ == '__main__':
    unittest.main(verbosity=2)
