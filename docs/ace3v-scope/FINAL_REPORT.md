# `CONFIG_ACE3V_SCOPE` Subsystem Consistency & `ace3v-scopectl` — Final Report

## 1. Loaded Skills & Governance
- **Loaded & Enforced:** `gemini-md-enforcer`, `bakasu-gki-kernel`, `bash-defensive-patterns`, `writing-plans`, `executing-plans`, `test-driven-development`, `systematic-debugging`, `verification-before-completion`, `ponytail`.
- **Absent on Disk (Logged):** `graphify` and external `agent-skills` directories were not installed on disk; replaced with direct call-graph and lock-context inspection against pinned `OnePlusOSS/android_kernel_common_oneplus_sm7675` (`65c3035422d899d95bfde4e30dc426712ffe52f2`) and `susfs4ksu` (`f76b81f2a6bf98e4029cc0c823c054edbec29803`).

## 2. Commits & Passing CI Runs
- **Branch:** `exp/ace3v-tool-cloak-v1`
- **Implementation Commit:** `54d3ad6` (`feat(ace3v): complete CONFIG_ACE3V_SCOPE subsystem consistency and ace3v-scopectl`)
- **CI Lint Fix Commit:** `71c6ffa` (`fix(ci): resolve SC2251 shellcheck warning in ci-validate`)
- **Passing `ci-validate` Run:** [`46406191014`](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46406191014) (1m20s, `71c6ffa`) — Rust `ktool` fmt/clippy/13 tests/release, ShellCheck, `actionlint`, YAML, all fixture suites (`test_ace3v_scope.sh`, `test_ace3v_scopectl.sh`, `secilc` CIL, `sudo` namespace smoke), static ARM64 NDK r27d `ace3v-scopectl` build + ELF check.
- **Passing `build-oneplus` (`scope_registry=true`) Run:** [`46405940111`](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46405940111) (20m19s, `54d3ad6`) — OnePlus OGKI `ace3v-6.1.118-scope-exp` kernel build, `-Werror=unused-function` object provenance, UTS check, stock/WLAN/cellular ABI CRC gates, protected exports/SELinux checks, AnyKernel3 packaging.

## 3. ABI & Kernel Verification Table (Independently Verified on Downloaded Artifacts)

| Gate | Measured Result | Status |
|---|---|---|
| UTS Release (`Image`) | `6.1.118-android14-11-o-gac2e718ebee6` (ARM64, 4K, no `-dirty`, Clang 17.0.2 `r487747c` + LLD 17.0.2) | PASS |
| Stock Kernel ABI (`stock.symvers` vs `built.symvers`) | `15615` reference symbols, `missing_stock=0`, `changed_crc=0`, `added=30` non-reference exports, `bore=0` | PASS |
| WLAN Module ABI (`16` modules) | `3081` imports, `missing_provider=0`, `missing_symbol=0`, `changed_crc=0` | PASS |
| Cellular Module ABI (`46` modules) | `2642` imports, `missing_provider=0`, `missing_symbol=0`, `changed_crc=0` | PASS |
| Protected Exports / Allowlist | `330` remaining protected exports, `rfkill` `15`, `TIPC` `4` | PASS |
| SELinux Hooks | `susfs-manual` `5/5` (`attr/current,context,access,status`) | PASS |
| AnyKernel3 Archive Integrity | `unzip -tq ace3v-ak3-scope-exp01.zip` (`No errors detected`) | PASS |
| Phone Hardware Boot/Runtime | Not executed (`adb`/`fastboot` not invoked) | UNVERIFIED |

## 4. Artifact SHA256 Hashes
- **`ace3v-ak3-scope-exp01.zip`** (`artifacts/scope-exp01/ci-46405940111/package/ace3v-ak3-scope-exp01.zip`):
  `9ebe91ff0ef47893e49a0d50b06c6b8997d2babe95e09af88538ba445a6129d9`
- **`ace3v-scopectl`** (`artifacts/scope-exp01/android-arm64/ace3v-scopectl`, static ARM64 Bionic API 30, NDK `27.3.13750724`):
  `20472094dcb128e19f972e3beaa14f672de516eab367faa8739a9b847a2db63d`

## 5. Implemented Files
- `security/ace3v_scope/ace3v_scope.h`, `security/ace3v_scope/ace3v_scope.c`: RCU hash tables (`pid_ht`, `uid_ht`, `port_ht`, `mm_ht`), `ace3v_scope_is_restricted_caller()`, `ace3v_scope_task_hidden()`, `ace3v_scope_sock_hidden()`, `ace3v_scope_mm_scoped()`, root-only `ace3v_scope_prctl()` (`0x41434533`), `mmgrab()`+`mmput()` target MM registration with `release_task`/`begin_new_exec` cleanup.
- `scripts/integrate_ace3v_scope.py`: idempotent overlay across 21 files (`kernel/exit.c`, `fs/exec.c`, `kernel/sys.c`, `fs/proc/base.c`, `kernel/signal.c`, `kernel/sched/core.c`, `kernel/pid.c`, `net/packet/af_packet.c`, `net/packet/diag.c`, `net/ipv4/tcp_ipv4.c`, `net/ipv6/tcp_ipv6.c`, `net/ipv4/udp.c`, `net/ipv6/udp.c`, `net/ipv4/inet_diag.c`, `fs/proc/task_mmu.c`, `security/Kconfig`, `security/Makefile`, `security/ace3v_scope/*`).
- `tools/ace3v-scopectl/ace3v-scopectl.c`, `tools/ace3v-scopectl/Makefile`: static ARM64 Android CLI (`add-pid`, `del-pid`, `add-uid`, `del-uid`, `add-port`, `del-port`, `add-target`, `del-target`, `status`, `reset`).
- `tests/test_ace3v_scope.py`, `tests/test_ace3v_scopectl.py`, `tests/test_ace3v_scopectl.sh`, `.github/workflows/ci-validate.yml`.
