#!/usr/bin/env bash
# Experimental-only config, never mutate the golden profile/config or kernel structs.
set -Eeuo pipefail
src=${KERNEL_SOURCE_DIR:?kernel source required}
out=${KERNEL_OUT:-out}
baseline=${NAMESPACE_BASELINE_CONFIG:?pinned test05 config required}
mkdir -p "$out"
python3 - "$baseline" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, 'scripts')
from gki_profiles import profile,sha,require
from verify_ace3v_namespace_config import contract,PROFILE
p=contract(profile(PROFILE))
require(sha(Path(sys.argv[1])) == p['abi']['config_sha256'], 'untrusted baseline config')
PY
cp "$baseline" "$out/.config"
"$src/scripts/config" --file "$out/.config" --enable NAMESPACES --enable PID_NS --enable NET_NS
# USER_NS is deliberately not enabled/changed; compare it after real olddefconfig.
make -C "$src" O="$PWD/$out" ARCH=arm64 LLVM=1 LLVM_IAS=1 CC=clang LD=ld.lld CONFIG_LOCALVERSION_AUTO=n olddefconfig
python3 scripts/verify_ace3v_namespace_config.py --baseline "$baseline" --candidate "$out/.config" --diff artifacts/namespace-kconfig.diff
sh scripts/launch-ace3v-isolated.sh --check-config "$out/.config"
