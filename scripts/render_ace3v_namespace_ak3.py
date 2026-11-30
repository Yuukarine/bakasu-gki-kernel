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
    exact = ('[ "$running_release" = "' + p['release'] + '" ] || abort \'Exact Ace3V kernel release mismatch\'\n'
             'model=$(getprop ro.product.model) || abort \'Cannot read device model\'\n'
             '[ "$model" = PJF110 ] || abort \'This experimental package is PJF110-only\'\n')
    return text.replace(marker, marker + exact)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--profile', default=PROFILE)
    ap.add_argument('--output', required=True)
    ns = ap.parse_args()
    path = Path(ns.output); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(profile(ns.profile))); path.chmod(0o755)
