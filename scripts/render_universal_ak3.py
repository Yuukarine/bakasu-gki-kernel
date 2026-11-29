#!/usr/bin/env python3
"""Generate guarded AOSP installer copies; never alter golden device scripts."""
import argparse
import pathlib
from gki_profiles import ROOT, profile, require

PROPERTIES = ('ro.product.manufacturer', 'ro.product.brand', 'ro.product.vendor.brand',
              'ro.product.system.brand', 'ro.hardware')


def render(template, p):
    require(p['route'] == 'aosp', 'universal installer is AOSP-only')
    android, version = p['kmi'].split('-')
    # Before sourcing core: setup_ak executes while sourcing, including partition lookup.
    prefix = '''#!/bin/sh
# Generated staging guard: before core setup, split_boot or any partition access.
abort() {
  printf 'ABORT: %s\\n' "$*" >&2
  if [ -n "${OUTFD:-}" ]; then
    printf 'ui_print %s\\nui_print\\n' "$*" > "/proc/self/fd/$OUTFD"
  fi
  exit 1
}
command -v getprop >/dev/null 2>&1 || abort 'Cannot read device identity'
identity_seen=0
for property in ''' + ' '.join(PROPERTIES) + '''; do
  identity=$(getprop "$property") || abort 'Device property query failed'
  [ -z "$identity" ] || identity_seen=1
  case "$identity" in
    *[sS][aA][mM][sS][uU][nN][gG]*) abort 'Samsung devices are not supported';;
  esac
done
[ "$identity_seen" = 1 ] || abort 'Missing device identity'
running_release=$(uname -r) || abort 'Cannot read running KMI'
case "$running_release" in
  ''' + version + '''.*-''' + android + '''-*) :;;
  *) abort 'Wrong running KMI; expected ''' + p['kmi'] + '''';;
esac
# End generated guard. Native AK3 owns boot v3/v4 and compression preservation.
'''
    require(template.startswith('#!/bin/sh\n'), 'unexpected AK3 template')
    require('. tools/ak3-core.sh;' in template, 'native AK3 core required')
    return prefix + template.split('\n', 1)[1]


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--profile', required=True)
    ap.add_argument('--output', required=True)
    ns = ap.parse_args()
    p = profile(ns.profile)
    path = pathlib.Path(ns.output)
    path.write_text(render((ROOT / p['packager']['template'] / 'anykernel.sh').read_text(), p))
    path.chmod(0o755)
