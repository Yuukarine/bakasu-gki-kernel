#!/usr/bin/env bash
# Host-only verification of an already captured self snapshot. No ADB invocation.
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
[[ $# = 1 ]] || { echo 'usage: verify_stack.sh SELF_SNAPSHOT.json' >&2; exit 2; }
exec python3 "$here/bridge.py" verify "$1"
