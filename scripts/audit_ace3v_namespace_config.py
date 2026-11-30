#!/usr/bin/env python3
"""Audit feature availability, not ABI or runtime proof, from a real kernel config."""
import argparse
import json
from gki_profiles import parse_config, sha

FLAGS = ('NAMESPACES PID_NS NET_NS IPC_NS UTS_NS CGROUPS CGROUP_PIDS CGROUP_FREEZER '
         'PERF_EVENTS HAVE_HW_BREAKPOINT UPROBES UPROBE_EVENTS BPF BPF_SYSCALL BPF_JIT '
         'BPF_EVENTS NET_CLS_BPF NET_ACT_BPF CGROUP_BPF').split()


def audit(path):
    cfg = parse_config(path)
    return dict(config_sha256=sha(path), required={k: cfg.get('CONFIG_' + k, 'ABSENT') for k in FLAGS},
                missing=[k for k in FLAGS if cfg.get('CONFIG_' + k, 'n') != 'y'],
                dependency_state={k: cfg.get('CONFIG_' + k, 'ABSENT') for k in
                                  ('SYSVIPC', 'SYSVIPC_SYSCTL', 'SYSVIPC_COMPAT', 'POSIX_MQUEUE')},
                forbidden={k: cfg.get('CONFIG_' + k, 'n') for k in ('USER_NS', 'BPF_STREAM_PARSER')},
                rebuild_required=any(cfg.get('CONFIG_' + k, 'n') != 'y' for k in FLAGS),
                abi='NOT_INFERRED: actual stock+consumer CRC comparison required')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('config')
    args = ap.parse_args()
    print(json.dumps(audit(args.config), indent=2))
