# Four-Tool Deep Source Dissection, ARM64 Stealth Architecture & Optimization Report

- **Target Workspace:** `/home/yuukari_ne/My-Project/custom-phone/kernel-build` (`exp/ace3v-tool-cloak-v1`)
- **Target Device / Kernel Baseline:** OnePlus Ace 3V (`PJF110`, Android 16 / ColorOS 16), GKI `6.1.118-android14-11-o-gac2e718ebee6` (`ace3v-ak3-scope-exp01.zip`, SHA256 `9ebe91ff0ef47893e49a0d50b06c6b8997d2babe95e09af88538ba445a6129d9`)
- **Environment Constraint:** Offline / no physical device (`adb` / `fastboot` unavailable). Kernel C sources (`security/ace3v_scope/*`), `profiles/oplus/ace3v-6.1.118-scope-exp.yaml`, and all frozen archives remain untouched.

---

## 1. Exact Kernel UAPI & Existing Tool Contract

Verified directly against [`security/ace3v_scope/ace3v_scope.h`](file:///home/yuukari_ne/My-Project/custom-phone/kernel-build/security/ace3v_scope/ace3v_scope.h), [`security/ace3v_scope/ace3v_scope.c`](file:///home/yuukari_ne/My-Project/custom-phone/kernel-build/security/ace3v_scope/ace3v_scope.c), and [`tools/ace3v-scopectl/ace3v-scopectl.c`](file:///home/yuukari_ne/My-Project/custom-phone/kernel-build/tools/ace3v-scopectl/ace3v-scopectl.c):

- **Control syscall:** `prctl(0x41434533, cmd, arg3, 0, 0)` (`ACE3V_SCOPE_PRCTL_OPTION`). Non-zero `arg4` or `arg5` returns `-EINVAL`; non-root callers (`!uid_eq(current_uid(), GLOBAL_ROOT_UID)`) receive `-EPERM`.
- **Command opcodes (`enum ace3v_scope_cmd`):**
  - `1`: `ACE3V_SCOPE_CMD_ADD_PID` (`arg3 = pid`)
  - `2`: `ACE3V_SCOPE_CMD_DEL_PID`
  - `3`: `ACE3V_SCOPE_CMD_ADD_UID` (`arg3 = uid > 0`)
  - `4`: `ACE3V_SCOPE_CMD_DEL_UID`
  - `5`: `ACE3V_SCOPE_CMD_ADD_PORT` (`arg3 = port 1..65535`)
  - `6`: `ACE3V_SCOPE_CMD_DEL_PORT`
  - `7`: `ACE3V_SCOPE_CMD_ADD_TARGET_MM` (`arg3 = pid` of target `mm_struct`)
  - `8`: `ACE3V_SCOPE_CMD_DEL_TARGET_MM`
  - `9`: `ACE3V_SCOPE_CMD_GET_STATUS` (`arg3 = struct ace3v_scope_status *`)
  - `10`: `ACE3V_SCOPE_CMD_RESET_ALL` (`arg3 = 0`)
- **`struct ace3v_scope_status` (24 bytes, 6 × `uint32_t`):**
  `version` (`1U`, `ACE3V_SCOPE_STATUS_VERSION`), `pid_count`, `uid_count`, `port_count`, `mm_count`, `session_count`.
- **Restricted observer predicate (`ace3v_scope_is_restricted_caller()`):**
  Restricted callers have `from_kuid_munged(current_user_ns(), current_uid()) >= 10000` and `!capable(CAP_SYS_ADMIN)`.
- **Reusable host/ARM64 building blocks:**
  - `tools/ace3v-hwbp-pool/`: ARM64 hardware breakpoint pool (`HWBP_MAX_BRP = 6`, `HWBP_MAX_WRP = 4`), `PERF_TYPE_BREAKPOINT`, `sigtrap = 1`, `remove_on_exec = 1`, `sig_data = (gen << 4) | index`, one-shot auto-close inside signal handler.
  - `tools/ace3v-runtime-stack/`: 4-byte big-endian length-prefixed `AF_UNIX` stream framing (`<= 65536` bytes), 4-seal `memfd` (`F_SEAL_WRITE | F_SEAL_SHRINK | F_SEAL_GROW | F_SEAL_SEAL`), `SO_PEERCRED` check, loopback-only `adb forward` listener.

---

## 2. File + Line-Number Dissection of the 4 Repositories

All 4 upstream repositories were cloned into `.tmp/tool-audit/` (gitignored):

### 2.1 `arm64-virtual-page-breakpoint` (`0e00b762f1970f80375b7be6e6e0f4763e1a3097`)
- **Files audited:** `include/clone_breakpoint.h:1-32`, `src/clone_breakpoint.c:1-184`, `README.md:1-68`.
- **Detection vectors:**
  1. `src/clone_breakpoint.c:41-58,107-173` registers a kernel `uprobe_consumer` (`uprobe_register()`) and invokes `uprobe_write_opcode()` (`README.md:36,40-52`).
  2. `uprobe_write_opcode()` allocates a private COW executable page inside the target process, patches a `BRK` trap opcode into `.text` (breaking `.text` CRC/hash verification), adds an `[uprobes]` anonymous executable VMA in `/proc/<pid>/maps` / `/proc/<pid>/smaps`, and shifts `Private_Dirty` / `Anonymous` accounting in `smaps_rollup`.
  3. On ARM64, software `BRK` + kernel uprobe single-step also triggers context-switch and uprobe xol-slot overhead on hot functions.
- **Optimization / Replacement (`patches/four-tools/arm64-virtual-page-breakpoint.patch`):**
  - Introduces `include/hwbp_ring_collector.h`, `src/hwbp_ring_collector.c`, CLI binary `src/hwbp_collector_main.c` (`hwbp-ring-collector`), unit suite `tests/test_hwbp_ring.c`, and `Makefile`: zero-`.text`-modification alternative using `perf_event_open(PERF_TYPE_BREAKPOINT)` across the hardware `6 BRP / 4 WRP` budget with `sigtrap = 0`, `pinned = 1`, `remove_on_exec = 1`, `pthread_mutex_t` slot synchronization, `PERF_RECORD_LOST` (`lost_events`/`oversize_events`) reporting, `PERF_SAMPLE_REGS_USER` (`regs[33]` for `X0..X29, LR, SP, PC`), and an `mmap` ring buffer streaming `TAG_HWBP_SAMPLE` (`0x03`) frames over `AF_UNIX`. All FDs reside strictly inside the cloaked collector process.

### 2.2 `UAM-CoordDecrypt` (`aa05d12c026b53472194e5ad7e7eb070dbc078ce`)
- **Files audited:** `CMakeLists.txt:1-58`, `README.md:1-103`, `include/{MemoryRead,UamUdpOffsets,UdpReplicaCapture,UdpReplicaTransport,UdpReplicaRuntime}.h`, `src/{UdpReplicaCapture.cpp:1-332,UdpReplicaTransport.cpp:1-49,UdpReplicaMetadata.cpp:1-847,UdpReplicaRuntime.cpp:1-436,UamUdpOffsets.cpp:1-122,UdpReplicaFields.cpp:1-200,UdpReplicaConsumer.cpp:1-108}`.
- **Detection & bottleneck findings:**
  1. `src/UdpReplicaCapture.cpp:189,202,251-272`: opens raw `AF_PACKET` (`ETH_P_ALL`) without registering the dedicated capture UID in `ace3v_scope` (`ADD_UID`), leaving the packet socket visible in `/proc/net/packet` and `PACKET_DIAG`, and drains frames via a `recvmsg()` syscall loop with per-packet vector allocation instead of zero-copy `PACKET_MMAP` (`TPACKET_V3`).
  2. `src/UdpReplicaTransport.cpp:16-47`: allocates `std::vector<uint8_t> aligned` and instantiates/keys `mbedtls_gcm_context` + `mbedtls_gcm_setkey()` on every single incoming packet, burning CPU key-schedule cycles on mobile cores.
  3. `src/UdpReplicaMetadata.cpp:36-46,798-837` and `src/UdpReplicaRuntime.cpp:157-166,306-311`: perform single-field memory reads and repeated `/proc/<pid>/fd` + `/proc/<pid>/net/udp{,6}` scans on timer/miss paths, while also keeping full AES-GCM decryption on the Android device rather than offloading encrypted wire frames to PC.
- **Optimization (`patches/four-tools/UAM-CoordDecrypt.patch`):**
  - `src/UdpReplicaCapture.cpp`: strictly validates `ACE3V_SCOPE_UID` (`ValidateScopeUidEnv`, digits-only `1..UINT32_MAX`; malformed value fails `OpenSocket` with `EINVAL`), invokes `prctl(0x41434533, 3UL/1UL, ...)` with rollback in `CloseSource()`, enables `PACKET_VERSION = TPACKET_V3` + `PACKET_TIMESTAMP` (`SOF_TIMESTAMPING_SOFTWARE | SOF_TIMESTAMPING_RX_SOFTWARE`) + `PACKET_RX_RING` (32 blocks × 64 KiB, fail-closed on `MAP_FAILED`), and drains validated frames via `DrainTpacketV3Block()` with bounds-checked `tp_mac`/`tp_next_offset`.
  - `src/UdpReplicaTransport.cpp`: replaces per-packet allocations and AES key schedules with `thread_local` scratch `aligned` buffer and key-cached `mbedtls_gcm_context` (`CachedKeyedGcm`).
  - `src/UdpReplicaRuntime.cpp`: replaces deprecated C++20 `shared_ptr` free atomic ops with `std::atomic<std::shared_ptr<const RuntimeSnapshot>>` (plus mutex fallback when `__cpp_lib_atomic_shared_ptr` is absent), throttles `refreshSockets(false)` scans cleanly on `!Owned` packet misses, and adds CMake/CTest unit coverage in `tests/uam_unit_tests.cpp`.

### 2.3 `cfxf-physx-collision-reader` (`155e319194c6acd604262d9c5cc43957637104f6`)
- **Files audited:** `CMakeLists.txt:1-12`, `include/cfxf/collision_reader.h:1-160`, `src/offsets.h:1-35`, `src/offsets.cpp:1-69`, `src/collision_reader.cpp:1-1030`.
- **Detection & bottleneck findings:**
  1. `src/collision_reader.cpp:39-52,280-292`: `ReadName()` reads C-strings **1 byte per call** in a loop up to `kMaxNameBytes` (256 syscalls per object name).
  2. `src/collision_reader.cpp:623-632`: `ReadTriangleHeader()` issues 6 separate single-field memory reads (`vtable`, `vertexCount`, `triangleCount`, `vertices`, `indices`, `flags`).
  3. `src/collision_reader.cpp:755-816,871-927`: caches up to 128 MB of PhysX mesh geometry and executes `Revalidate()` across every tracked rigid body (`ReadBodyFields`, 9 field reads per body) sequentially on the device.
- **Optimization (`patches/four-tools/cfxf-physx-collision-reader.patch`):**
  - `include/cfxf/collision_reader.h` & `src/cfxf_offload_cli.cpp`: adds `MemoryReader::BatchEntry` + `MemoryReader::ReadBatch` (`ReadSingleProcessVm` / `ReadBatchProcessVm` 128-iovec scatter-gather), multi-frame `SerializeSnapshotFrame()` / `SerializeSnapshotFrames()` (`v2`, magic `0x46584643` `"CFXF"`, max 65536B with 68B body + 48B shape summaries), and offload CLI `cfxf_offload_collector` + CTest suite `tests/cfxf_collision_tests.cpp`.
  - `src/collision_reader.cpp`: upgrades `ReadName()` to page-safe 64-byte chunk reads (`std::memchr` NUL scan, scalar fallback at page boundaries), upgrades `ReadTriangleHeader()` to a single speculative 128-byte block read (`BlockView`) that never corrupts `meshStatistics.readBytes` on failure and stops cleanly on `LimitExceeded`, and adds bounds-checked 64-body batching in `Revalidate()` (`ReadBodyFields()` fallback on short reads/failures).

### 2.4 `radar-pages` (`3d6f54f29614cfaac7024223d028040639ec0b2d`)
- **Files audited:** `transport.js:1-269`, `entry.js:1-34`, `lolm/transport.js:1-261`, `radar-portal.js:1-188`, `uam/view.html:1-207`, `uam/radar.js:1-420,750-1053`, `dfm/room.mjs:1-250`, `online/online.js:1-115`, `chat/{index.html,room-join.js,room.js,peer-chat.js}`, `{uam,dfm,cfm,codm,lolm,SGAME,Valorant}/view.html`, `online/index.html`, `{cfm,codm,Valorant}/radar.mjs`, `SGAME/radar.js`.
- **Detection & exposure findings:**
  1. All game & chat viewer HTML entry points (`uam/view.html`, `dfm/view.html`, `cfm/view.html`, `codm/view.html`, `lolm/view.html`, `SGAME/view.html`, `Valorant/view.html`, `online/index.html`, `chat/index.html`) and default configs (`transport.js`, `lolm/transport.js`, `radar-portal.js`, `chat/*.js`) hardcode remote cleartext `ws://103.236.84.5:19558/radar-ws`. Running any relay/listener on the phone exposes open sockets in `/proc/net/tcp` & `INET_DIAG` and leaks telemetry off-host.
  2. External CDN asset/map URLs (`media.meilinvps.com`, `game.gtimg.cn`) leak local viewer requests unless gated in local loopback mode.
- **Optimization (`patches/four-tools/radar-pages.patch`):**
  - Rewrites all 10 hardcoded `ws://103.236.84.5:19558/radar-ws` endpoints (including `chat/index.html`) to loopback `ws://127.0.0.1:18080/radar-ws`, adds `resolveEndpoint()` (strictly restricted to `127.0.0.1` / `localhost` / `::1`) across `transport.js`, `lolm/transport.js`, `radar-portal.js`, `chat/{room-join,room,peer-chat}.js`, and gates external `media.meilinvps.com` / `game.gtimg.cn` CDN URLs when running on loopback hosts via `tools/ace3v-runtime-stack/pc_offload_runner.py`.

---

## 3. Primary-Source Linux 6.1.118 ARM64 Research Findings

Verified directly against `.tmp/kernel_src/kernel_platform/common` (`6.1.118`) and `man7.org` manual pages:

1. **ARM64 HWBP Stepping & `sigtrap` Semantics (`arch/arm64/kernel/hw_breakpoint.c:653-693`, `kernel/events/core.c:12067,12247-12262`, `include/linux/perf_event.h:1158-1168`, `arch/arm64/include/uapi/asm/perf_regs.h:1-49`):**
   - `perf_event_open(2)` (`PERF_TYPE_BREAKPOINT`) creates a `perf_event` FD owned solely by the caller (`mmap` ring buffer holds events + `PERF_SAMPLE_REGS_USER` for `X0..X29, LR, SP, PC` via mask `(1ULL << PERF_REG_ARM64_MAX) - 1`).
   - When `attr.sigtrap == 0`, `uses_default_overflow_handler(bp)` returns `true` (`include/linux/perf_event.h:1158-1168`), allowing `arch/arm64/kernel/hw_breakpoint.c` to program kernel single-step (`toggle_bp_registers(..., DBG_ACTIVE_EL0, 0)` + `user_enable_single_step`) transparently without re-triggering the same PC, without `SIGTRAP`, without `ptrace`, and without any `.text` `BRK` instruction.
   - Conversely, when `attr.sigtrap == 1`, `kernel/events/core.c:12067` attaches `perf_sigtrap_overflow_handler`, so `uses_default_overflow_handler(bp) == false` and kernel single-stepping is skipped (`step = 0` in `breakpoint_handler` / `watchpoint_handler`). Self-thread handlers must therefore close the FD (one-shot) or advance `ucontext->uc_mcontext.pc += 4` on fixed 32-bit ARM64 instructions. Cross-process `sigtrap = 1` also injects signals into the target process under `PTRACE_MODE_ATTACH_REALCREDS` + `CAP_KILL` — confirming that **`sigtrap = 0` + `mmap` ring buffer** is the clean stealth path for external target monitoring.
2. **Low-Syscall Capture & Memory Pipelines (`man7.org/man2/process_vm_readv.2`, `man7.org/man7/packet.7`, `include/uapi/linux/if_packet.h:170-290`):**
   - `process_vm_readv(2)` batches up to `IOV_MAX` (chunks of 128 `iovec` entries in `ace3v_scope_adapter`) per syscall once base addresses are cached from `/proc/<pid>/maps`.
   - `AF_PACKET` `PACKET_VERSION = TPACKET_V3` + `PACKET_RX_RING` eliminates per-packet `recvmsg()` syscalls via shared kernel/userspace block descriptors (`TP_STATUS_USER` / `TP_STATUS_KERNEL`). Registering the capture UID via `ACE3V_SCOPE_CMD_ADD_UID` omits the socket from restricted observers in `af_packet.c` and `net/packet/diag.c`.
3. **Split Android/PC Topology:**
   - The thin ARM64 Android collector registers its own PID, dedicated UID, and target `mm_struct` via `prctl(0x41434533, ...)`, keeping `perf_event` FDs and `TPACKET_V3` sockets inside the cloaked PID and streaming compact length-prefixed binary frames over a pathname `AF_UNIX` socket inside a hidden path (`adb forward` -> PC loopback `127.0.0.1`). Zero TCP/UDP listening ports exist on the phone.

```mermaid
flowchart LR
  subgraph Phone["Android 16 / GKI 6.1.118 (Thin Cloaked Collector)"]
    T["Target Game Process (No .text BRK / No ptrace / No [uprobes])"]
    C["Cloaked Collector (prctl 0x41434533: ADD_PID + ADD_UID + ADD_TARGET_MM)"]
    H["perf_event HWBP Ring (6 BRP / 4 WRP, sigtrap=0)"]
    P["TPACKET_V3 RX_RING (Scoped UID)"]
    M["scope_batch_vm_read (Cached Bases + 128-iovec)"]
    U["Pathname AF_UNIX Stream / 4-Seal memfd"]
    T -. "HW Debug + Memory + UDP" .-> H & M & P
    H & M & P --> C --> U
  end
  subgraph PC["Arch Linux PC Offload Host (127.0.0.1 Only)"]
    F["adb forward -> pc_offload_runner.py (65536B BE Frames)"]
    D["UAM-CoordDecrypt (AES-GCM Offload) + CFXF PhysX Math"]
    W["radar-pages Loopback HTTP + /radar-ws"]
    F --> D --> W
  end
  U == "USB ADB Loopback Tunnel (0 Phone TCP Ports)" ==> F
```

---

## 4. Delivered Components

1. **Static Adapter Library ([`tools/ace3v-scope-adapter/`](file:///home/yuukari_ne/My-Project/custom-phone/kernel-build/tools/ace3v-scope-adapter/ace3v_scope_adapter.h)):**
   - `ace3v_scope_adapter.h`, `ace3v_scope_adapter.c`, `smoke_android.c`, `Makefile`:
     - `scope_self_cloak_init(dedicated_uid, target_game_pid)`, `scope_self_cloak_add_port`, `scope_self_cloak_del_port`, `scope_self_cloak_status`, `scope_self_cloak_cleanup`
     - `scope_hwbp_arm64_pool_*` (`tools/ace3v-hwbp-pool/` wrapper) + `scope_hwbp_arm64_watch_{open,poll,close}` (`lost_events`/`oversize_events`, `pinned=1`, `remove_on_exec=1`)
     - `scope_module_cache_{init,invalidate}`, `scope_cached_module_base`, `scope_batch_vm_read`
     - `scope_pc_stream_send_fd`, `scope_pc_stream_send`, `scope_create_sealed_memfd`, `scope_pc_stream_send_memfd` (4096 B chunked `/proc/self/fd` memfd validation + `MSG_NOSIGNAL`)
   - Unit + mock-`prctl` test suite: [`tests/test_ace3v_scope_adapter.py`](file:///home/yuukari_ne/My-Project/custom-phone/kernel-build/tests/test_ace3v_scope_adapter.py) and [`tests/test_ace3v_scope_adapter.sh`](file:///home/yuukari_ne/My-Project/custom-phone/kernel-build/tests/test_ace3v_scope_adapter.sh).
2. **Verified Per-Repo Patches (`patches/four-tools/`):**
   - [`arm64-virtual-page-breakpoint.patch`](file:///home/yuukari_ne/My-Project/custom-phone/kernel-build/patches/four-tools/arm64-virtual-page-breakpoint.patch)
   - [`UAM-CoordDecrypt.patch`](file:///home/yuukari_ne/My-Project/custom-phone/kernel-build/patches/four-tools/UAM-CoordDecrypt.patch)
   - [`cfxf-physx-collision-reader.patch`](file:///home/yuukari_ne/My-Project/custom-phone/kernel-build/patches/four-tools/cfxf-physx-collision-reader.patch)
   - [`radar-pages.patch`](file:///home/yuukari_ne/My-Project/custom-phone/kernel-build/patches/four-tools/radar-pages.patch)
3. **PC Offload Runner & Verification Tests:**
   - [`tools/ace3v-runtime-stack/pc_offload_runner.py`](file:///home/yuukari_ne/My-Project/custom-phone/kernel-build/tools/ace3v-runtime-stack/pc_offload_runner.py) and [`tools/ace3v-runtime-stack/pc_offload_runner.sh`](file:///home/yuukari_ne/My-Project/custom-phone/kernel-build/tools/ace3v-runtime-stack/pc_offload_runner.sh)
   - [`tests/test_four_tools_patches.py`](file:///home/yuukari_ne/My-Project/custom-phone/kernel-build/tests/test_four_tools_patches.py) and [`tests/test_four_tools_patches.sh`](file:///home/yuukari_ne/My-Project/custom-phone/kernel-build/tests/test_four_tools_patches.sh)

---

## 5. Verification Boundary Table

| Verification Item | Status | Evidence / Scope |
|---|---|---|
| Kernel UAPI (`0x41434533`, opcodes `1..10`, 24B struct) | Static Verified | Audited directly against `ace3v_scope.h`, `ace3v_scope.c`, `ace3v-scopectl.c` |
| `ace3v_scope_adapter` host build (`cc`/`clang` `-Wall -Wextra -Werror`) + mock tests | Compile & Unit Verified | `make -C tools/ace3v-scope-adapter host`, `ace3v-scope-adapter-smoke --self-check`, `test_ace3v_scope_adapter.sh` |
| `arm64-virtual-page-breakpoint.patch` `git apply --check`, C11 `-Werror`, `make test` & CLI `--self-test` | Compile & Unit Verified | Clean apply on `0e00b76`; `hwbp_ring_test` + `hwbp-ring-collector --self-test` |
| `UAM-CoordDecrypt.patch` `git apply --check`, CMake `-Werror` (`g++`/`clang++` C++20/mbedTLS3) & CTest | Compile & Unit Verified | Clean apply on `aa05d12`; `ctest` `uam_unit_tests` PASS |
| `cfxf-physx-collision-reader.patch` `git apply --check`, CMake `-Werror` & CTest + CLI E2E | Compile & E2E Verified | Clean apply on `155e319`; `ctest` `cfxf_collision_tests` + `cfxf_offload_collector` -> `pc_offload_runner.py` -> WS PASS |
| `radar-pages.patch` `git apply --check`, zero public WS IP, `node --check`, RFC 6455/`::1`/`AF_UNIX` runner | Static & E2E Verified | Clean apply on `3d6f54f`; `node --check` (15 JS/MJS files) + `test_four_tools_patches.sh` |
| Static ARM64 Bionic API 30 cross-build (NDK `27.3.13750724`) | Local NDK Verified + Prior CI (`46571555012`) | Local NDK `27.3.13750724` `android-30` `-Wall -Wextra -Werror` cross-build + `llvm-readelf` PASS for `libace3v_scope_adapter.a`, `ace3v-scope-adapter-smoke` (static `AArch64`, 0 `INTERP`/`NEEDED`), `hwbp-ring-collector`, and `cfxf_offload_collector` |
| Live OnePlus Ace 3V (`6.1.118`) HWBP/TPACKET_V3/SELinux runtime execution | Pending On-Device Runtime Verification | Blocked offline: no physical phone / ADB connection in this environment |

---

## 6. Prior Commit CI Run & Binary Artifact Checksums (`a0846d84`)

- **Prior CI Workflow Run (`ci-validate.yml`):** Run `46571555012` on pre-rework commit `a0846d84f65f3c8547296e128aec3f5d92cf9901` (`https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46571555012`) — **`success`** (`1m32s`).
- **Pre-Rework Static ARM64 Artifact Checksums (`ace3v-scopectl-android-arm64`, Run `46571555012`):**
  - `ace3v-scopectl` (`2221224` B, ELF 64-bit LSB AArch64 static Android 30): `20472094dcb128e19f972e3beaa14f672de516eab367faa8739a9b847a2db63d`
  - `libace3v_scope_adapter.a` (`24738` B, deterministic AArch64 `ar` archive): `4ae71b66c9c9058f99dc24911a78b4bc47129f770cf5ae84b58997a917fdbb77`
  - `ace3v-scope-adapter-smoke` (`2234464` B, ELF 64-bit LSB AArch64 static Android 30): `a8fceb3fbf577281fc1d7fed8f092fa32a59d8d2334b44c1c48eb9aafb264904`
