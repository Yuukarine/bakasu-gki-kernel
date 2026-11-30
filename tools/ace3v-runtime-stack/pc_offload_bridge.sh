#!/usr/bin/env bash
# Foreground self diagnostics only; never starts a target reader or phone service.
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
exec python3 "$here/bridge.py" "$@"
