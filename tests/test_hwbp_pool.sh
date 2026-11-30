#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd "$root"
make -C tools/ace3v-hwbp-pool test
# The CLI deliberately offers no target PID, address or foreign-memory option.
status=0
artifacts/hwbp-pool/host/ace3v-hwbp-pool --pid 1 >/dev/null 2>&1 || status=$?
test "$status" = 2
