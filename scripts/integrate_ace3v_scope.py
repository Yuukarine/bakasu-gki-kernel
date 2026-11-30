#!/usr/bin/env python3
"""Experimental source-overlay installer; only registry and two lifecycle calls."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from gki_profiles import ROOT, profile, require
from verify_ace3v_namespace_config import SCOPE, SCOPE_ID, contract

INCLUDE = '#include "../security/ace3v_scope/ace3v_scope.h"\n'
EXIT_ANCHOR = 'repeat:\n\t/* don\'t need to get the RCU readlock here'
EXIT_CALL = 'repeat:\n\tace3v_scope_task_cleanup(p);\n\t/* don\'t need to get the RCU readlock here'
EXEC_ANCHOR = '\tbprm->mm = NULL;\n\n#ifdef CONFIG_POSIX_TIMERS'
EXEC_CALL = '\tbprm->mm = NULL;\n\tace3v_scope_task_cleanup(me);\n\n#ifdef CONFIG_POSIX_TIMERS'


def integrate(source, p, check_only=False):
    contract(p)
    require(p['id'] == SCOPE_ID, 'scope overlay restricted to separate scope profile')
    source = Path(source).resolve()
    require(source.is_relative_to(ROOT) and source != ROOT, 'kernel copy must be inside workspace')
    changes = {}
    for name, anchor, replacement in (('kernel/exit.c', EXIT_ANCHOR, EXIT_CALL),
                                       ('fs/exec.c', EXEC_ANCHOR, EXEC_CALL)):
        path = source / name
        text = path.read_text()
        require(text.count('void release_task(struct task_struct *p)' if name.startswith('kernel')
                           else 'int begin_new_exec(struct linux_binprm * bprm)') == 1, 'lifecycle function drift')
        require(text.count(anchor) + text.count(replacement) == 1, 'lifecycle anchor drift: ' + name)
        require(text.count(INCLUDE) in (0, 1), 'duplicate private include')
        if INCLUDE not in text:
            header = '#include <linux/sched/mm.h>\n'
            require(text.count(header) == 1, 'include anchor drift')
            text = text.replace(header, header + INCLUDE)
        text = text.replace(anchor, replacement)
        require(text.count('ace3v_scope_task_cleanup(') == 1, 'unexpected/duplicate lifecycle hook')
        changes[path] = text.encode()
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
    # Validate *all* destinations before writing anything, including symlink escapes.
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
