#!/usr/bin/env bash
# PC-side Arch Linux offload runner (loopback HTTP/WS + AF_UNIX frame receiver).
set -Eeuo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
exec python3 "$here/pc_offload_runner.py" "$@"
