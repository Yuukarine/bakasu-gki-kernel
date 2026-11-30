#!/usr/bin/env bash
# Experimental-only config, never mutate the golden profile/config or kernel structs.
set -Eeuo pipefail
src=${KERNEL_SOURCE_DIR:?kernel source required}
out=${KERNEL_OUT:-out}
baseline=${NAMESPACE_BASELINE_CONFIG:?pinned test05 config required}
profile=${NAMESPACE_EXPERIMENT_PROFILE:-profiles/oplus/ace3v-6.1.118-namespace-exp.yaml}
mkdir -p "$out"
python3 - "$baseline" "$profile" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, 'scripts')
from gki_profiles import profile,sha,require
from verify_ace3v_namespace_config import contract,PROFILE
p=contract(profile(sys.argv[2]))
require(sha(Path(sys.argv[1])) == p['abi']['config_sha256'], 'untrusted baseline config')
PY
cp "$baseline" "$out/.config"
"$src/scripts/config" --file "$out/.config" --enable NAMESPACES --enable PID_NS --enable NET_NS
if [[ $profile == profiles/oplus/ace3v-6.1.118-namespace-exp02.yaml ]]; then
  "$src/scripts/config" --file "$out/.config" --enable CGROUP_PIDS --enable SYSVIPC --enable IPC_NS
fi
if [[ $profile == profiles/oplus/ace3v-6.1.118-scope-exp.yaml ]]; then
  python3 scripts/integrate_ace3v_scope.py --profile "$profile" --source "$src"
  "$src/scripts/config" --file "$out/.config" --enable ACE3V_SCOPE
fi
# USER_NS is deliberately not enabled/changed; compare it after real olddefconfig.
make -C "$src" O="$PWD/$out" ARCH=arm64 LLVM=1 LLVM_IAS=1 CC=clang LD=ld.lld CONFIG_LOCALVERSION_AUTO=n olddefconfig
python3 scripts/verify_ace3v_namespace_config.py --profile "$profile" --baseline "$baseline" --candidate "$out/.config" --diff artifacts/namespace-kconfig.diff
sh scripts/launch-ace3v-isolated.sh --check-config "$out/.config"
