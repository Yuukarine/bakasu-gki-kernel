#!/usr/bin/env python3
"""Experimental source-overlay installer for CONFIG_ACE3V_SCOPE."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from gki_profiles import ROOT, profile, require
from verify_ace3v_namespace_config import SCOPE, SCOPE_ID, contract

INC_KERNEL = '#include "../security/ace3v_scope/ace3v_scope.h"\n'
INC_SUB = '#include "../../security/ace3v_scope/ace3v_scope.h"\n'
EXIT_ANCHOR = 'repeat:\n\t/* don\'t need to get the RCU readlock here'
EXIT_CALL = 'repeat:\n\tace3v_scope_task_cleanup(p);\n\t/* don\'t need to get the RCU readlock here'
EXEC_ANCHOR = '\tbprm->mm = NULL;\n\n#ifdef CONFIG_POSIX_TIMERS'
EXEC_CALL = '\tbprm->mm = NULL;\n\tace3v_scope_task_cleanup(me);\n\n#ifdef CONFIG_POSIX_TIMERS'

FILE_PATCHES = [
    ('kernel/exit.c', '#include <linux/sched/mm.h>\n', INC_KERNEL, [
        (EXIT_ANCHOR, EXIT_CALL),
    ]),
    ('fs/exec.c', '#include <linux/sched/mm.h>\n', INC_KERNEL, [
        (EXEC_ANCHOR, EXEC_CALL),
    ]),
    ('kernel/sys.c', '#include <linux/export.h>\n', INC_KERNEL, [
        ('\terror = security_task_prctl(option, arg2, arg3, arg4, arg5);',
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\tif (option == ACE3V_SCOPE_PRCTL_OPTION)\n'
         '\t\treturn ace3v_scope_prctl(arg2, arg3, arg4, arg5);\n'
         '#endif\n'
         '\terror = security_task_prctl(option, arg2, arg3, arg4, arg5);'),
        ('\t\tif (p) {\n\t\t\tniceval = nice_to_rlimit(task_nice(p));',
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\t\tif (p && ace3v_scope_task_hidden(p))\n'
         '\t\t\tp = NULL;\n'
         '#endif\n'
         '\t\tif (p) {\n\t\t\tniceval = nice_to_rlimit(task_nice(p));'),
        ('\t\tdo_each_pid_thread(pgrp, PIDTYPE_PGID, p) {\n\t\t\tniceval = nice_to_rlimit(task_nice(p));',
         '\t\tdo_each_pid_thread(pgrp, PIDTYPE_PGID, p) {\n'
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\t\t\tif (ace3v_scope_task_hidden(p))\n'
         '\t\t\t\tcontinue;\n'
         '#endif\n'
         '\t\t\tniceval = nice_to_rlimit(task_nice(p));'),
        ('\t\tfor_each_process_thread(g, p) {\n\t\t\tif (uid_eq(task_uid(p), uid) && task_pid_vnr(p)) {',
         '\t\tfor_each_process_thread(g, p) {\n'
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\t\t\tif (ace3v_scope_task_hidden(p))\n'
         '\t\t\t\tcontinue;\n'
         '#endif\n'
         '\t\t\tif (uid_eq(task_uid(p), uid) && task_pid_vnr(p)) {'),
        ('\t\tp = find_task_by_vpid(pid);\n\t\tif (!p)\n\t\t\tgoto out;\n\t\tgrp = task_pgrp(p);',
         '\t\tp = find_task_by_vpid(pid);\n'
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\t\tif (p && ace3v_scope_task_hidden(p))\n'
         '\t\t\tp = NULL;\n'
         '#endif\n'
         '\t\tif (!p)\n\t\t\tgoto out;\n\t\tgrp = task_pgrp(p);'),
        ('\t\tp = find_task_by_vpid(pid);\n\t\tif (!p)\n\t\t\tgoto out;\n\t\tsid = task_session(p);',
         '\t\tp = find_task_by_vpid(pid);\n'
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\t\tif (p && ace3v_scope_task_hidden(p))\n'
         '\t\t\tp = NULL;\n'
         '#endif\n'
         '\t\tif (!p)\n\t\t\tgoto out;\n\t\tsid = task_session(p);'),
    ]),
    ('fs/proc/base.c', '#include <linux/uaccess.h>\n', INC_SUB, [
        ('\t/* Limit procfs to only ptraceable tasks */',
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\tif (ace3v_scope_task_hidden(task))\n'
         '\t\tgoto out_put_task;\n'
         '#endif\n'
         '\t/* Limit procfs to only ptraceable tasks */'),
        ('\t\tif (!has_pid_permissions(fs_info, iter.task, HIDEPID_INVISIBLE))\n\t\t\tcontinue;',
         '\t\tif (!has_pid_permissions(fs_info, iter.task, HIDEPID_INVISIBLE))\n'
         '\t\t\tcontinue;\n'
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\t\tif (ace3v_scope_task_hidden(iter.task))\n'
         '\t\t\tcontinue;\n'
         '#endif'),
    ]),
    ('kernel/signal.c', '#include <linux/slab.h>\n', INC_KERNEL, [
        ('\terror = kill_pid_info(sig, info, find_vpid(pid));',
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\t{\n'
         '\t\tstruct task_struct *p = find_task_by_vpid(pid);\n'
         '\t\tif (p && ace3v_scope_task_hidden(p)) {\n'
         '\t\t\trcu_read_unlock();\n'
         '\t\t\treturn -ESRCH;\n'
         '\t\t}\n'
         '\t}\n'
         '#endif\n'
         '\terror = kill_pid_info(sig, info, find_vpid(pid));'),
        ('\t\tfor_each_process(p) {\n\t\t\tif (task_pid_vnr(p) > 1 &&',
         '\t\tfor_each_process(p) {\n'
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\t\t\tif (ace3v_scope_task_hidden(p))\n'
         '\t\t\t\tcontinue;\n'
         '#endif\n'
         '\t\t\tif (task_pid_vnr(p) > 1 &&'),
        ('\tp = find_task_by_vpid(pid);\n\tif (p && (tgid <= 0 || task_tgid_vnr(p) == tgid)) {',
         '\tp = find_task_by_vpid(pid);\n'
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\tif (p && ace3v_scope_task_hidden(p))\n'
         '\t\tp = NULL;\n'
         '#endif\n'
         '\tif (p && (tgid <= 0 || task_tgid_vnr(p) == tgid)) {'),
    ]),
    ('kernel/sched/core.c', '#include <linux/highmem.h>\n', INC_SUB, [
        ('\tp = find_process_by_pid(pid);\n\tif (p) {\n\t\tretval = security_task_getscheduler(p);',
         '\tp = find_process_by_pid(pid);\n'
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\tif (p && ace3v_scope_task_hidden(p))\n'
         '\t\tp = NULL;\n'
         '#endif\n'
         '\tif (p) {\n\t\tretval = security_task_getscheduler(p);'),
        ('\tp = find_process_by_pid(pid);\n\tif (!p)\n\t\tgoto out_unlock;\n\n\tretval = security_task_getscheduler(p);\n\tif (retval)\n\t\tgoto out_unlock;\n\n\traw_spin_lock_irqsave(&p->pi_lock, flags);',
         '\tp = find_process_by_pid(pid);\n'
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\tif (p && ace3v_scope_task_hidden(p))\n'
         '\t\tp = NULL;\n'
         '#endif\n'
         '\tif (!p)\n\t\tgoto out_unlock;\n\n'
         '\tretval = security_task_getscheduler(p);\n'
         '\tif (retval)\n\t\tgoto out_unlock;\n\n'
         '\traw_spin_lock_irqsave(&p->pi_lock, flags);'),
    ]),
    ('kernel/pid.c', '#include <linux/mm.h>\n', INC_KERNEL, [
        ('\tp = find_get_pid(pid);\n\tif (!p)\n\t\treturn -ESRCH;\n\n\tfd = pidfd_create(p, flags);',
         '\tp = find_get_pid(pid);\n\tif (!p)\n\t\treturn -ESRCH;\n'
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\t{\n'
         '\t\tstruct task_struct *t;\n'
         '\t\trcu_read_lock();\n'
         '\t\tt = pid_task(p, PIDTYPE_TGID);\n'
         '\t\tif (!t)\n'
         '\t\t\tt = pid_task(p, PIDTYPE_PID);\n'
         '\t\tif (t && ace3v_scope_task_hidden(t)) {\n'
         '\t\t\trcu_read_unlock();\n'
         '\t\t\tput_pid(p);\n'
         '\t\t\treturn -ESRCH;\n'
         '\t\t}\n'
         '\t\trcu_read_unlock();\n'
         '\t}\n'
         '#endif\n'
         '\n\tfd = pidfd_create(p, flags);'),
    ]),
    ('net/packet/af_packet.c', '#include <linux/ethtool.h>\n', INC_SUB, [
        ('\t\tstruct sock *s = sk_entry(v);\n\t\tconst struct packet_sock *po = pkt_sk(s);',
         '\t\tstruct sock *s = sk_entry(v);\n\t\tconst struct packet_sock *po = pkt_sk(s);\n'
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\t\tif (ace3v_scope_sock_hidden(s, false))\n'
         '\t\t\treturn 0;\n'
         '#endif'),
    ]),
    ('net/packet/diag.c', '#include <linux/module.h>\n', INC_SUB, [
        ('\t\tif (num < s_num)\n\t\t\tgoto next;\n\n\t\tif (sk_diag_fill(',
         '\t\tif (num < s_num)\n\t\t\tgoto next;\n'
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\t\tif (ace3v_scope_sock_hidden(sk, false))\n'
         '\t\t\tgoto next;\n'
         '#endif\n'
         '\n\t\tif (sk_diag_fill('),
    ]),
    ('net/ipv4/tcp_ipv4.c', '#include <linux/bottom_half.h>\n', INC_SUB, [
        ('\tst = seq->private;\n\n\tif (sk->sk_state == TCP_TIME_WAIT)\n\t\tget_timewait4_sock(',
         '\tst = seq->private;\n'
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\tif (ace3v_scope_sock_hidden(sk, true))\n'
         '\t\treturn 0;\n'
         '#endif\n\n'
         '\tif (sk->sk_state == TCP_TIME_WAIT)\n\t\tget_timewait4_sock('),
    ]),
    ('net/ipv6/tcp_ipv6.c', '#include <linux/bottom_half.h>\n', INC_SUB, [
        ('\tst = seq->private;\n\n\tif (sk->sk_state == TCP_TIME_WAIT)\n\t\tget_timewait6_sock(',
         '\tst = seq->private;\n'
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\tif (ace3v_scope_sock_hidden(sk, true))\n'
         '\t\treturn 0;\n'
         '#endif\n\n'
         '\tif (sk->sk_state == TCP_TIME_WAIT)\n\t\tget_timewait6_sock('),
    ]),
    ('net/ipv4/udp.c', '#include <linux/bpf-cgroup.h>\n', INC_SUB, [
        ('\t\tstruct udp_iter_state *state = seq->private;\n\n\t\tudp4_format_sock(v, seq, state->bucket);',
         '\t\tstruct udp_iter_state *state = seq->private;\n'
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\t\tif (ace3v_scope_sock_hidden(v, true))\n'
         '\t\t\treturn 0;\n'
         '#endif\n\n'
         '\t\tudp4_format_sock(v, seq, state->bucket);'),
    ]),
    ('net/ipv6/udp.c', '#include <linux/bpf-cgroup.h>\n', INC_SUB, [
        ('\t\tint bucket = ((struct udp_iter_state *)seq->private)->bucket;\n\t\tstruct inet_sock *inet = inet_sk(v);',
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\t\tif (ace3v_scope_sock_hidden(v, true))\n'
         '\t\t\treturn 0;\n'
         '#endif\n'
         '\t\tint bucket = ((struct udp_iter_state *)seq->private)->bucket;\n\t\tstruct inet_sock *inet = inet_sk(v);'),
    ]),
    ('net/ipv4/inet_diag.c', '#include <linux/kernel.h>\n', INC_SUB, [
        ('\tstruct inet_sock *inet = inet_sk(sk);\n\tstruct inet_diag_entry entry;\n\n\tif (!bc)\n\t\treturn 1;',
         '\tstruct inet_sock *inet = inet_sk(sk);\n\tstruct inet_diag_entry entry;\n\n'
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\tif (ace3v_scope_sock_hidden(sk, true))\n'
         '\t\treturn 0;\n'
         '#endif\n'
         '\tif (!bc)\n\t\treturn 1;'),
        ('\tsk = inet_diag_find_one_icsk(net, hashinfo, req);\n\tif (IS_ERR(sk))\n\t\treturn PTR_ERR(sk);',
         '\tsk = inet_diag_find_one_icsk(net, hashinfo, req);\n\tif (IS_ERR(sk))\n\t\treturn PTR_ERR(sk);\n'
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\tif (ace3v_scope_sock_hidden(sk, true)) {\n'
         '\t\terr = -ENOENT;\n'
         '\t\tgoto out;\n'
         '\t}\n'
         '#endif'),
    ]),
    ('net/unix/af_unix.c', '#include <net/af_unix.h>\n', INC_SUB, [
        ('\telse {\n\t\tstruct sock *s = v;\n\t\tstruct unix_sock *u = unix_sk(s);\n\t\tunix_state_lock(s);',
         '\telse {\n\t\tstruct sock *s = v;\n\t\tstruct unix_sock *u = unix_sk(s);\n'
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\t\tif (ace3v_scope_sock_hidden(s, false))\n'
         '\t\t\treturn 0;\n'
         '#endif\n'
         '\t\tunix_state_lock(s);'),
    ]),
    ('net/unix/diag.c', '#include <net/af_unix.h>\n', INC_SUB, [
        ('\t\tsk_for_each(sk, &net->unx.table.buckets[slot]) {\n\t\t\tif (num < s_num)\n\t\t\t\tgoto next;',
         '\t\tsk_for_each(sk, &net->unx.table.buckets[slot]) {\n\t\t\tif (num < s_num)\n\t\t\t\tgoto next;\n'
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\t\t\tif (ace3v_scope_sock_hidden(sk, false))\n'
         '\t\t\t\tgoto next;\n'
         '#endif'),
        ('\tsk = unix_lookup_by_ino(net, req->udiag_ino);\n\terr = -ENOENT;\n\tif (sk == NULL)\n\t\tgoto out_nosk;',
         '\tsk = unix_lookup_by_ino(net, req->udiag_ino);\n\terr = -ENOENT;\n\tif (sk == NULL)\n\t\tgoto out_nosk;\n'
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\tif (ace3v_scope_sock_hidden(sk, false))\n'
         '\t\tgoto out;\n'
         '#endif'),
    ]),
    ('fs/proc/task_mmu.c', '#include <linux/pagewalk.h>\n', INC_SUB, [
        ('static void\nshow_map_vma(struct seq_file *m, struct vm_area_struct *vma)\n{',
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         'static inline bool ace3v_scope_hide_uprobes_vma(struct vm_area_struct *vma)\n'
         '{\n'
         '\tconst char *name;\n\n'
         '\tif (!vma || !vma->vm_mm || vma->vm_file)\n'
         '\t\treturn false;\n'
         '\tif (!ace3v_scope_mm_scoped(vma->vm_mm))\n'
         '\t\treturn false;\n'
         '\tif (vma->vm_ops && vma->vm_ops->name) {\n'
         '\t\tname = vma->vm_ops->name(vma);\n'
         '\t\tif (name && !strcmp(name, "[uprobes]"))\n'
         '\t\t\treturn true;\n'
         '\t}\n'
         '\treturn false;\n'
         '}\n'
         '#endif\n\n'
         'static void\nshow_map_vma(struct seq_file *m, struct vm_area_struct *vma)\n{'),
        ('\tdev_t dev = 0;\n\tconst char *name = NULL;\n\n\tif (file) {',
         '\tdev_t dev = 0;\n\tconst char *name = NULL;\n\n'
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\tif (ace3v_scope_hide_uprobes_vma(vma))\n'
         '\t\treturn;\n'
         '#endif\n'
         '\tif (file) {'),
        ('\tmemset(&mss, 0, sizeof(mss));\n\n\tif (!vma_pages(vma))\n\t\tgoto show_pad;\n\n\tsmap_gather_stats(vma, &mss, 0);',
         '\tmemset(&mss, 0, sizeof(mss));\n\n\tif (!vma_pages(vma))\n\t\tgoto show_pad;\n'
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\tif (ace3v_scope_hide_uprobes_vma(vma))\n'
         '\t\tgoto show_pad;\n'
         '#endif\n\n\tsmap_gather_stats(vma, &mss, 0);'),
        ('\tvma_start = vma->vm_start;\n\tdo {\n\t\tsmap_gather_stats(vma, &mss, 0);',
         '\tvma_start = vma->vm_start;\n\tdo {\n'
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\t\tif (ace3v_scope_hide_uprobes_vma(vma))\n'
         '\t\t\tgoto rollup_next;\n'
         '#endif\n'
         '\t\tsmap_gather_stats(vma, &mss, 0);'),
        ('\t\t\t/* Case 4 above */\n'
         '\t\t\tif (vma->vm_end > last_vma_end)\n'
         '\t\t\t\tsmap_gather_stats(vma, &mss, last_vma_end);\n'
         '\t\t}\n'
         '\t\t/* Case 2 above */\n'
         '\t} while ((vma = mas_find(&mas, ULONG_MAX)) != NULL);',
         '\t\t\t/* Case 4 above */\n'
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\t\t\tif (vma->vm_end > last_vma_end && !ace3v_scope_hide_uprobes_vma(vma))\n'
         '#else\n'
         '\t\t\tif (vma->vm_end > last_vma_end)\n'
         '#endif\n'
         '\t\t\t\tsmap_gather_stats(vma, &mss, last_vma_end);\n'
         '\t\t}\n'
         '\t\t/* Case 2 above */\n'
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         'rollup_next:\n'
         '\t\t;\n'
         '#endif\n'
         '\t} while ((vma = mas_find(&mas, ULONG_MAX)) != NULL);'),
        ('\tif (!start)\n\t\twalk_page_vma(vma, ops, mss);\n\telse\n\t\twalk_page_range(vma->vm_mm, start, vma->vm_end, ops, mss);\n}',
         '\tif (!start)\n\t\twalk_page_vma(vma, ops, mss);\n\telse\n\t\twalk_page_range(vma->vm_mm, start, vma->vm_end, ops, mss);\n'
         '#ifdef CONFIG_ACE3V_SCOPE\n'
         '\tif (vma->vm_mm && ace3v_scope_mm_scoped(vma->vm_mm) &&\n'
         '\t    vma->vm_file && (vma->vm_flags & VM_EXEC) &&\n'
         '\t    !(vma->vm_flags & VM_WRITE)) {\n'
         '\t\tif (mss->private_dirty) {\n'
         '\t\t\tmss->private_clean += mss->private_dirty;\n'
         '\t\t\tmss->private_dirty = 0;\n'
         '\t\t}\n'
         '\t\tif (mss->anonymous) {\n'
         '\t\t\tmss->shared_clean += mss->anonymous;\n'
         '\t\t\tmss->anonymous = 0;\n'
         '\t\t}\n'
         '\t}\n'
         '#endif\n}'),
    ]),
]


def _apply_hunks(path: Path, header: str, include: str, hunks: list) -> bytes:
    text = path.read_text()
    require(text.count(include) in (0, 1), f'duplicate private include in {path.name}')
    if include not in text:
        require(text.count(header) == 1, f'include anchor drift in {path.name}')
        text = text.replace(header, header + include)
    for anchor, replacement in hunks:
        if replacement in text:
            require(text.count(replacement) == 1,
                    f'duplicate replacement in {path.name}: {anchor[:48]!r}')
        else:
            require(text.count(anchor) == 1,
                    f'anchor drift in {path.name}: {anchor[:48]!r}')
            text = text.replace(anchor, replacement)
    return text.encode()


def integrate(source, p, check_only=False):
    contract(p)
    require(p['id'] == SCOPE_ID, 'scope overlay restricted to separate scope profile')
    source = Path(source).resolve()
    require(source.is_relative_to(ROOT) and source != ROOT, 'kernel copy must be inside workspace')
    changes = {}
    for rel, header, include, hunks in FILE_PATCHES:
        path = source / rel
        changes[path] = _apply_hunks(path, header, include, hunks)
    for name, line in [('security/Kconfig', 'source "security/ace3v_scope/Kconfig"'),
                       ('security/Makefile', 'obj-$(CONFIG_ACE3V_SCOPE) += ace3v_scope/')]:
        path = source / name
        text = path.read_text()
        require(text.count(line) in (0, 1), 'duplicate build integration')
        if line not in text:
            text = text.rstrip('\n') + '\n\n' + line + '\n'
        changes[path] = text.encode()
    for name in ('Kconfig', 'Makefile', 'ace3v_scope.h', 'ace3v_scope.c'):
        origin = ROOT / 'security/ace3v_scope' / name
        dest = source / 'security/ace3v_scope' / name
        if dest.exists():
            require(dest.read_bytes() == origin.read_bytes(), 'conflicting existing scope overlay')
        changes[dest] = origin.read_bytes()
    for path, data in changes.items():
        require(path.resolve().is_relative_to(source), 'escaped source destination')
        if check_only:
            require(path.is_file() and path.read_bytes() == data, 'scope overlay missing or modified: ' + str(path))
    if not check_only:
        for path, data in changes.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    return {str(path.relative_to(source)): hashlib.sha256(data).hexdigest() for path, data in changes.items()}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source', required=True)
    ap.add_argument('--profile', default=SCOPE)
    ap.add_argument('--check-only', action='store_true')
    ns = ap.parse_args()
    print(json.dumps({'scope_overlay': 'PASS', 'files': integrate(ns.source, profile(ns.profile), ns.check_only)}, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError) as exc:
        print('SCOPE INTEGRATION FAIL: ' + str(exc), file=sys.stderr)
        sys.exit(1)
