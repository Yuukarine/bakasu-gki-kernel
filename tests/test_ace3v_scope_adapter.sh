#!/usr/bin/env bash
set -Eeuo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd "$root"
make -C tools/ace3v-scope-adapter host
./artifacts/scope-exp01/host/ace3v-scope-adapter-smoke
./artifacts/scope-exp01/host/ace3v-scope-adapter-smoke --self-check
python3 tests/test_ace3v_scope_adapter.py
