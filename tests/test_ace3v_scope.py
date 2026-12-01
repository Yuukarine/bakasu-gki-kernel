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
            elif rel == 'net/unix/af_unix.c':
                extra = 'static int unix_seq_show(struct seq_file *seq, void *v)\n{\n\tif (0) {}\n'
            elif rel == 'net/unix/diag.c':
                extra = 'static int unix_diag_funcs(struct net *net)\n{\n'
            elif rel == 'fs/proc/task_mmu.c':
                extra = 'static int show_smap(struct seq_file *m, void *v)\n{\n'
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
        af_unix = (self.d / 'net/unix/af_unix.c').read_text()
        self.assertIn('ace3v_scope_sock_hidden(s, false)', af_unix)
        unix_diag = (self.d / 'net/unix/diag.c').read_text()
        self.assertIn('ace3v_scope_sock_hidden(sk, false)', unix_diag)
        self.assertIn('goto next;', unix_diag)
        self.assertIn('goto out;', unix_diag)
        task_mmu = (self.d / 'fs/proc/task_mmu.c').read_text()
        self.assertIn('ace3v_scope_hide_uprobes_vma', task_mmu)
        smap_guard = 'if (ace3v_scope_hide_uprobes_vma(vma))\n\t\tgoto show_pad;'
        self.assertIn(smap_guard, task_mmu)
        self.assertLess(task_mmu.index(smap_guard), task_mmu.index('smap_gather_stats(vma, &mss, 0);'))
        rollup_guard = 'if (ace3v_scope_hide_uprobes_vma(vma))\n\t\t\tgoto rollup_next;'
        self.assertIn(rollup_guard, task_mmu)
        self.assertIn('rollup_next:', task_mmu)
        self.assertIn('!ace3v_scope_hide_uprobes_vma(vma)', task_mmu)

        # Also verify task_mmu.c integration succeeds idempotently when SUSFS v2.4.0 hunks are present.
        susfs_dir = Path(tempfile.mkdtemp(dir=ROOT / 'artifacts', prefix='scope-susfs-'))
        self.addCleanup(lambda: __import__('shutil').rmtree(susfs_dir, ignore_errors=True))
        saved_d = self.d
        self.d = susfs_dir
        try:
            self.source_fixture()
        finally:
            self.d = saved_d
        tm = susfs_dir / 'fs/proc/task_mmu.c'
        tm.write_text(
            tm.read_text()
            .replace(
                '\tvma_start = vma->vm_start;\n\tdo {\n',
                '\tvma_start = vma->vm_start;\n\tdo {\n'
                '#ifdef CONFIG_KSU_SUSFS_SUS_MAP\n'
                '\t\tif (vma->vm_file && SUSFS_IS_INODE_SUS_MAP(file_inode(vma->vm_file)))\n'
                '\t\t\tgoto bypass_orig_flow;\n'
                '#endif\n'
                '\t\tsmap_gather_stats(vma, &mss, 0);\n'
                '#ifdef CONFIG_KSU_SUSFS_SUS_MAP\n'
                'bypass_orig_flow:\n'
                '#endif\n',
            )
            .replace(
                '\t\t\t/* Case 4 above */\n\t\t\tif (vma->vm_end > last_vma_end)\n',
                '\t\t\t/* Case 4 above */\n'
                '\t\t\tif (vma->vm_end > last_vma_end)\n'
                '#ifdef CONFIG_KSU_SUSFS_SUS_MAP\n'
                '\t\t\t{\n'
                '\t\t\t\tsmap_gather_stats(vma, &mss, last_vma_end);\n'
                '\t\t\t}\n'
                '#endif\n',
            )
        )
        first_susfs = integrate(susfs_dir, self.p)
        self.assertEqual(first_susfs, integrate(susfs_dir, self.p, True))
        self.assertIn(rollup_guard, tm.read_text())
        self.assertIn('!ace3v_scope_hide_uprobes_vma(vma)', tm.read_text())

        h = (ROOT / 'security/ace3v_scope/ace3v_scope.h').read_text()
        for tok in (
            'ACE3V_SCOPE_CMD_READ_MEM = 11',
            'ACE3V_SCOPE_CMD_FIND_MODULE = 12',
            'struct ace3v_scope_read_op',
            'struct ace3v_scope_read_batch',
            'struct ace3v_scope_mod_query',
        ):
            self.assertIn(tok, h)

        c = (ROOT / 'security/ace3v_scope/ace3v_scope.c').read_text()
        for table in ('pid_ht', 'uid_ht', 'port_ht', 'mm_ht'):
            self.assertIn('DEFINE_HASHTABLE(' + table, c)
        for token in (
            'rcu_read_lock()', 'spin_lock_irqsave(', 'call_rcu(', 'queue_work(',
            'mmgrab(', 'mmdrop(', 'get_task_struct(', 'put_task_struct(',
            'uid_eq(current_uid(), GLOBAL_ROOT_UID)', 'capable(CAP_SYS_ADMIN)',
            'if (!uid_eq(current_uid(), GLOBAL_ROOT_UID))\n\t\treturn -EINVAL;',
            'ACE3V_SCOPE_CMD_READ_MEM', 'ACE3V_SCOPE_CMD_FIND_MODULE',
            'scope_mm_matched(', 'ace3v_scope_registered_current()',
            'mmap_read_lock_killable(', 'vma_lookup(', 'pgd_offset(', 'p4d_offset(',
            'pud_offset(', 'pud_leaf(', 'pud_lock(', 'pmd_offset(', 'pmd_leaf(', 'pmd_lock(',
            'READ_ONCE(*pgd)', 'READ_ONCE(*p4d)', 'READ_ONCE(*pud)', 'READ_ONCE(*pmd)',
            'pte_offset_map_lock(mm, &pmdval, addr, &ptl)', 'ptep_get(ptep)',
            'kmap_local_page(', 'kunmap_local(', 'pte_unmap_unlock(', 'pfn_valid(',
            'MA_STATE(mas, &mm->mm_mt, 0, 0);', 'mas_find(', 'vma->vm_pgoff == 0',
        ):
            self.assertIn(token, c)
        for token in (
            'EXPORT_SYMBOL', 'SYSCALL_DEFINE', 'proc_create', 'misc_register', 'printk(', 'pr_info(',
            'get_user_pages_remote', 'access_process_vm', 'ptrace_may_access', 'expand_stack',
            'if (!ptep)',
        ):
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
