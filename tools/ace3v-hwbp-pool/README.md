# Ace 3V self-thread hardware breakpoint pool

Userspace C11 library + small **self-test-only CLI**. No kernel changes, root
hooks, secret UAPI, foreign PID/address CLI, ptrace, software breakpoints,
uprobes, audit suppression or smaps modification. Does not run ADB/fastboot.

Limits are a **software ceiling**, BRP6 + WRP4, derived from the documented
Ace3V admission measurement in
`/home/yuukari_ne/My-Project/custom-phone/kernel-build/docs/cloak-exp01/DEVICE_RUNTIME_MEASUREMENTS.md`.
That measurement did not prove physical slot counts or delivery. Concurrent
debuggers, CPU model, kernel and SELinux policy can reduce actual availability.
An earlier kernel ENOSPC is returned unchanged, not multiplexed or bypassed.
`perf_event_paranoid=-1` does not override SELinux/other permission checks.

## Build and run

From `/home/yuukari_ne/My-Project/custom-phone/kernel-build`:

```sh
make -C tools/ace3v-hwbp-pool test
NDK_ROOT=/path/to/android-ndk-r27d bash tools/ace3v-hwbp-pool/build.sh
```

Pinned NDK27.3.13750724 / Clang18.0.4, API30, `-Wall -Wextra -Werror`, static
Bionic AArch64. Outputs (ignored by Git):

```text
artifacts/hwbp-pool/android-arm64/ace3v-hwbp-pool
artifacts/hwbp-pool/android-arm64/libhwbp_pool.a
artifacts/hwbp-pool/android-arm64/SHA256SUMS.txt
artifacts/hwbp-pool/android-arm64/BUILD_PROVENANCE.txt
```

The host executable command is:

```sh
artifacts/hwbp-pool/host/ace3v-hwbp-pool --self-test
```

The Android executable takes the same `--self-test` option when run locally on
Android by the owner; **this task does not deploy or execute it on the phone**.
Exit0 = event-delivery/lifecycle assertions actually passed; exit1 = failure;
exit2 = bad CLI; exit77 = permission/support unavailable, **not hardware PASS**.
CI prints any skip explicitly and uploads the static binary as a workflow
artifact, not as a GitHub Release or kernel package.

## API / ownership

Include `hwbp_pool.h` with POSIX signal types exposed (`_GNU_SOURCE` or
`_POSIX_C_SOURCE=200809L` before system headers), link `libhwbp_pool.a`.
`main.c` is a complete allocation/hit/release example using its own static
volatile word and own function, not another process.

- `hwbp_pool_init`: one process-wide pool/SIGTRAP owner. Refuses an existing
  handler/debugger or blocked SIGTRAP (`-EBUSY`). Original disposition restored.
- `hwbp_pool_add`: HWBP_EXEC, HWBP_WRITE or HWBP_READ_WRITE; address must remain
  live in the calling thread's own address space. AArch64 execution length4,
  4-byte alignment; x86_64 host execution length `sizeof(long)` per Linux x86
  perf UAPI. Data lengths1/2/4/8, naturally aligned. Addresses are not logged.
- `hwbp_pool_hits` / `hwbp_pool_stats`: per-generation and pool-lifetime counters
  saturate at UINT_MAX; used slots and close errors reported independently.
- `hwbp_pool_release`: closes a live FD, idempotent for the current closed
  generation. Stale generations fail `-ESTALE`. Never closes a replacement.
- `hwbp_pool_destroy`: closes all FDs and restores SIGTRAP; required before the
  pool storage goes out of scope. FD close errors are surfaced, never retried.

All API calls belong to the initializing thread; another thread returns
`-EPERM`. This minimal implementation is **not a concurrent pool manager**:
initialize/destroy in a single-threaded phase, do not fork/copy an active pool,
change the SIGTRAP mask/disposition, externally close its FDs or watch the
library/handler/pool memory. Use only stable self-owned code/data addresses.
No other thread/process is registered: perf uses pid0/cpu-1/group-1,
inherit0, CLOEXEC, exclude_kernel/hv1, pinned1, remove_on_exec1.

Linux perf synchronous `sigtrap` (>=5.13) delivers a generation-tagged event.
The handler validates event type/token/owner, counts the hit, and for one-shot
**closes its FD before returning to user code**. It only uses lock-free atomics
and signal-safe operations: no allocation, printf, callbacks, locks or runtime
logging. Unowned SIGTRAP retains default termination instead of being swallowed.
An unsupported kernel is an error, not emulated using probes or polling.

## Tests and interpretation

- `test_pool.c`: explicitly labeled deterministic backend; real eventfd FDs,
  synthetic Linux perf SIGTRAP metadata. Covers6/4 ceilings, ENOSPC before open,
  kernel open/enable errors, immediate one-shot close, reuse, stale handles,
  hit saturation, wrong thread, SIGTRAP preservation, 100 reuse cycles, cleanup.
- `main.c --self-test`: **real perf_event_open** on the executing host thread,
  real WRP one-shot1 + continuous2 + BRP one-shot1, no extra hit after automatic
  closure, all slots/FDs released. Does not equate host delivery with ARM64 phone
  delivery. CI also attempts it with sudo, reporting permission skips honestly.
- Both read `/proc/self/maps` before/after; `[uprobes]` must be absent. This is
  observation, never filtering of maps. The syscall has no uprobe dependency.

The initial local x86 real test failed EINVAL at the BRP allocation: Linux x86
requires execution `bp_len=sizeof(long)`, not1. Fixed only the host-architecture
encoding, retained the initial failure log. AArch64 remains length4.
No fresh kernel ABI/KMI claim is made: protected source/config/ZIP bytes are
verified unchanged instead of rebuilding or modifying them.
