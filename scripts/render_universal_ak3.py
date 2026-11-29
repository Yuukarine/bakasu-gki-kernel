#!/usr/bin/env python3
"""Generate guarded AOSP installer copies; never alter golden device scripts."""
import argparse
import pathlib
from gki_profiles import ROOT, profile, require

PROPERTIES = ('ro.product.manufacturer', 'ro.product.brand', 'ro.product.vendor.brand',
              'ro.product.system.brand', 'ro.hardware')


def render(template, p, *, legacy=False):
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
    if not legacy:
        prefix += """# Page-size guard v2: packages contain a 4K ARM64 kernel.
page_bytes=''
if command -v getconf >/dev/null 2>&1; then
  page_bytes=$(getconf PAGE_SIZE 2>/dev/null) || page_bytes=''
  case "$page_bytes" in
    4096|16384|65536) :;;
    *) page_bytes=$(getconf PAGESIZE 2>/dev/null) || page_bytes='';;
  esac
fi
case "$page_bytes" in
  4096|16384|65536) :;;
  *)
    if [ -r /proc/config.gz ] && command -v gzip >/dev/null 2>&1; then
      page_config=$(gzip -dc /proc/config.gz 2>/dev/null) || page_config=''
      case "$page_config" in
        *'CONFIG_ARM64_16K_PAGES=y'*) page_bytes=16384;;
        *'CONFIG_ARM64_64K_PAGES=y'*) page_bytes=65536;;
        *'CONFIG_ARM64_4K_PAGES=y'*) page_bytes=4096;;
      esac
    fi;;
esac
case "$page_bytes" in
  4096|16384|65536) :;;
  *)
    if [ -r /proc/self/smaps ] && command -v awk >/dev/null 2>&1; then
      page_bytes=$(awk '$1 == "KernelPageSize:" { print $2 * 1024; exit }' /proc/self/smaps)
    fi;;
esac
case "$page_bytes" in
  4096) :;;
  16384) abort '16K page-size kernel cannot install this 4K package';;
  65536) abort '64K page-size kernel cannot install this 4K package';;
  *) abort 'Cannot verify running page size; this package requires 4K';;
esac
# End page-size guard; still before sourcing AK3 core.
"""
    require(template.startswith('#!/bin/sh\n'), 'unexpected AK3 template')
    require('. tools/ak3-core.sh;' in template, 'native AK3 core required')
    return prefix + template.split('\n', 1)[1]


HISTORICAL_ZIPS = {
    'android12-5.10': 'dafb075d582dadcebbb46c0e2e3f3db6b58d94151494ba1149af1ffa03af6653',
    'android13-5.15': '00b273fa699414093ae430a67c99628b32e10ada95caef2299e7ad0454933375',
    'android14-6.1': '22939401653be42786b49e6d81229854e2354c1ca22ea2aaacb080e40eb43911',
    'android15-6.6': '2efa4cb99e49d3b4838e23ce83acacffcd1c196985bcab43797414ff6f0a7321',
    'android16-6.12': '5e74ecb7123d57f449aef49f1adf515a13c29fc9493a391b0487ed743927f511',
}


def installer_for_artifact(template, p, zip_digest):
    # Old five already-qualified bundles must remain byte-identical. They do NOT
    # gain the new 4K guard retroactively. Every newly packaged ZIP uses render v2.
    legacy = HISTORICAL_ZIPS.get(p['kmi']) == zip_digest
    return render(template, p, legacy=legacy)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--profile', required=True)
    ap.add_argument('--output', required=True)
    ns = ap.parse_args()
    p = profile(ns.profile)
    path = pathlib.Path(ns.output)
    path.write_text(render((ROOT / p['packager']['template'] / 'anykernel.sh').read_text(), p))
    path.chmod(0o755)
