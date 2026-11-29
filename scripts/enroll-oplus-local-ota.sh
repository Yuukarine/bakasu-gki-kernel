#!/usr/bin/env bash
# Host-only enrollment; never touches a device or modifies a kernel source tree.
set -Eeuo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd "$root"
export PYTHONDONTWRITEBYTECODE=1
exec python3 scripts/enroll_oplus_local_ota.py "$@"
