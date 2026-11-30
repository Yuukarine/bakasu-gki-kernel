#!/usr/bin/env python3
"""Add existing Samsung/KMI/4K guards to a COPY of golden native Oplus installer."""
import argparse
from pathlib import Path
from gki_profiles import ROOT, profile, require
from render_universal_ak3 import render as common_guard
from verify_ace3v_namespace_config import contract, PROFILE


def render(p):
    contract(p)
    template = (ROOT / 'anykernel/oneplus/anykernel.sh').read_text()
    # Generation adapter only: reuse the same guard implementation, NOT an AOSP
    # kernel profile/build route. Native OnePlus body/framework remain unchanged.
    text = common_guard(template, dict(p, route='aosp'))
    marker = '# End page-size guard; still before sourcing AK3 core.\n'
    require(text.count(marker) == 1, 'common guard boundary changed')
    # Installer compatibility only: a different/spoofed commit suffix is valid.
    # The built Image still must satisfy the profile's byte-exact UTS gate.
    ace3v_guard = '''case "$running_release" in
  6.1.118-android14-11-o-*) :;;
  *) abort 'Ace3V KMI mismatch; expected 6.1.118-android14-11-o-*';;
esac
model=$(getprop ro.product.model) || abort 'Cannot read device model'
device=$(getprop ro.product.device) || abort 'Cannot read device codename'
case "$model:$device" in
  PJF110:*|OP5958L1:*|*:OP5958L1) :;;
  *) abort 'This experimental package requires Ace3V PJF110 / OP5958L1';;
esac
'''
    return text.replace(marker, marker + ace3v_guard)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--profile', default=PROFILE)
    ap.add_argument('--output', required=True)
    ns = ap.parse_args()
    path = Path(ns.output); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(profile(ns.profile))); path.chmod(0o755)
