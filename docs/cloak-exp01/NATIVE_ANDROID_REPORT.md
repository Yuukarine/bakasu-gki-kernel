# Native Android containment — observed handoff (2026-11-30)

**CHƯA RELEASE. ZERO-SAMSUNG. Userspace implemented; exp02 kernel BLOCKED_ABI_CRC.**
Branch `exp/ace3v-tool-cloak-v1`; resumed from research commit0d963e2.
No kernel concealment hooks, secret UAPI, smaps rewriting or audit suppression.

## 1. Kconfig and real kernel experiment

Audit command (repository root `/home/yuukari_ne/My-Project/custom-phone/kernel-build`):

```sh
python3 scripts/audit_ace3v_namespace_config.py artifacts/namespace-kernel/download/kernel.config
```

Run46350342509 config SHA256:
`9f16d0ac2dda4d78ba9537f72cfc058e89dbaae71095445068fa25287ef8fe9e`.
Requested perf/BPF flags and PID/NET/UTS/CGROUPS/FREEZER are y;
CGROUP_PIDS=n, IPC_NS absent, SYSVIPC/POSIX_MQUEUE=n. USER_NS and
BPF_STREAM_PARSER remain n. Therefore the all-y/no-rebuild branch did NOT apply.

Candidate profile `/home/yuukari_ne/My-Project/custom-phone/kernel-build/profiles/oplus/ace3v-6.1.118-namespace-exp02.yaml`
was built using the exact inherited Clang17 r487747c/LLD17.0.2/pahole1.23 recipe.
[Actual build46364564946](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46364564946)
on commit `ae7a5ac2dd80fbb20d54b0937172b47529509254`:

| Check | Observed |
|---|---|
| Real olddefconfig | PASS; only six declared flags differ from golden |
| Delta | PID_NS, CGROUP_PIDS, SYSVIPC, SYSVIPC_SYSCTL, SYSVIPC_COMPAT, IPC_NS: n→y |
| Real Image/modules compile | PASS |
| ARM64 Image/exact UTS gate | PASS: 6.1.118-android14-11-o-gac2e718ebee6 |
| Stock ABI15615 | **FAIL: missing0 / changed_crc10181**, exit2, added32 |
| WLAN3081 /16 modules, local replay of actual symvers | **FAIL: missing0 / changed_crc1065** |
| Cellular2642 /46 modules, local replay | **FAIL: missing0 / changed_crc1075** |
| exp02 AK3 / SHA256 | **NOT CREATED**: pipeline stopped before packaging |
| exp02 phone/runtime | NOT EXECUTED |

Concrete first mismatch:
`ANDROID_GKI_struct_dwc3: stock0xc1a5e6eb → candidate0x36e52b81`.
Complete mismatches/commands/stdout/stderr/exit codes are preserved in
`/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/namespace-tools/exp02-abi-replay.json`; downloaded symvers SHA256 is
`4ea8f2980a1f2903e03875f55176ca7171936ceac0516d1a6673565a57f617a3`.
Failure artifact15353230407 has upstream archive digest
`6ed0aca34966a76b5d8f9fd98283882deda33a8cf681789814e7e8d3bba302bd`.

Pinned OnePlus commit65c3035422d899d95bfde4e30dc426712ffe52f2 contains:
- include/linux/sched.h:1105–1108: existing SysV members selected by SYSVIPC;
- include/linux/cgroup_subsys.h:56–58: CGROUP_PIDS selects SUBSYS(pids);
- include/linux/cgroup-defs.h:218/258/447/464: arrays sized by CGROUP_SUBSYS_COUNT.
These are concrete structural mechanisms, not a per-option CRC ablation study.
No core struct source patch or CRC-table modification was made. Switching IPC to
POSIX queues alone would not remove the pids-controller array-size issue and has
not been qualified. Do not flash this candidate or bypass the gate. Full features
under the unchanged stock/vendor-module ABI remain unresolved; they need a
vendor-compatible config/module set, not CRC masking.

Configuration at the prebuild gate was reconstructed from the uploaded exact
patch + pinned golden config. SHA256503ae11539fb090add7790ccdc562611cf9dfea2172fb3d2e8c34ddfcb26ac35
matches the CI gate log. Default artifact hidden-file filtering omitted out/.config;
this is **prebuild**, not independently captured postbuild config. Future failure
handling copies the config to a visible diagnostic name. No rebuild was falsely
claimed after that upload-only correction.

## 2. Implemented userspace artifacts

| Component | Absolute source path |
|---|---|
| Shell config/release preflight | `/home/yuukari_ne/My-Project/custom-phone/kernel-build/scripts/launch-ace3v-isolated.sh` |
| Native namespace supervisor | `/home/yuukari_ne/My-Project/custom-phone/kernel-build/tools/ace3v-isolation/isolate.c` |
| Self-only probe | `/home/yuukari_ne/My-Project/custom-phone/kernel-build/tools/ace3v-env-probe/probe.c` |
| Pinned Android build | `/home/yuukari_ne/My-Project/custom-phone/kernel-build/scripts/build_ace3v_android_tools.sh` |
| Deployment contract | `/home/yuukari_ne/My-Project/custom-phone/kernel-build/profiles/isolation/ace3v-namespace.json` |
| Offline policy | `/home/yuukari_ne/My-Project/custom-phone/kernel-build/policy/ace3v-namespace/ace3v_diag_offline.cil` |
| Self-probe policy | `/home/yuukari_ne/My-Project/custom-phone/kernel-build/policy/ace3v-namespace/ace3v_diag_self_probe.cil` |
| Runtime read-only verifier | `/home/yuukari_ne/My-Project/custom-phone/kernel-build/scripts/verify-ace3v-cloak-runtime.sh` |

Launcher accepts a non-empty suffix after `6.1.118-android14-11-o-`, including
spoof/stock/custom suffixes. Wrong5.15/6.6/sublevel/Android/Oplus generation and
PID_NS=n remain rejected. UTS_NS/CGROUPS preflight matches native requirements.
Original AK3 Samsung/device/KMI/4K guards and the immutable exp01 ZIP are unchanged.

Native standard namespace calls isolate PID/NET/MNT/UTS/CGROUP; IPC is selected
only if supported and otherwise explicitly prints UNAVAILABLE on retained exp01.
Cgroup namespace is **not** a cgroup resource-controller allocation. No host
cgroup/quota/freezer mutation. MS_PRIVATE, fresh proc, read-only sysfs, bounded
16MiB/4096inode noexec/nodev/nosuid tmpfs, PID1 reaping and parent-death cleanup.
A5-second shutdown bound handles payloads ignoring termination.

Cooperative input is an owner-checked <=8MiB immutable-producer file copied into
sealed memfd FD3. No secret IPC; no third-party memory/traffic acquisition.
All other inherited descriptors close; socket stdout is refused. stdin=/dev/null,
stdout/stderr explicit logs; clear groups/capability sets/environment and NNP.
Normal SELinux exec transition only. This is not a chroot or invisibility boundary:
ancestors see descendants, and accessible host paths follow DAC/SELinux.

### Static Android build and hashes

```sh
cd /home/yuukari_ne/My-Project/custom-phone/kernel-build
NDK_ROOT=/home/yuukari_ne/.cache/root-aio-android-toolchain/ndk/android-ndk-r27d bash scripts/build_ace3v_android_tools.sh
```

NDK27.3.13750724/API30/Bionic, AArch64 ELF, -Werror, no INTERP or NEEDED.
Local bytes match independent CI46366900606 downloads. These binaries have NOT
been executed on PJF110 in this session.

| Binary absolute path | SHA256 |
|---|---|
| `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/namespace-tools/android-arm64/ace3v-isolate` | `87d3eeb6b6bbd9fd1c7d039ed662ed8f53b7822c03a79a9653ede87680962f10` |
| `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/namespace-tools/android-arm64/ace3v-env-probe` | `2183cb60ee2dcf7fc7d1475ba09fe272e7ed4fb8b6d082340655085686ae728b` |

SHA256SUMS/BUILD_PROVENANCE are beside the binaries; large binaries are not in Git.
Latest per-HEAD CI metadata is saved at `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/namespace-tools/final-head-ci.json`.

On the owner's phone, one self-only observation command after manual deployment:

```sh
/system_ext/bin/ace3v-ns/ace3v-env-probe > /absolute/ace3v-env-proof.json
```

Root-shell invocation measures root-shell permissions, not the enrolled policy.
For the declared self-probe domain, init/product integration must exist; see
`/home/yuukari_ne/My-Project/custom-phone/kernel-build/docs/cloak-exp01/NAMESPACE_ISOLATION.md` for service/labels and invocation.
Probe opens only pid0/cpu-1 perf events at its own function/variable addresses,
bounded64 events, all closed. Reports actual errno/affinity/admissions until
ENOSPC; denied !=0 physical slots. These are reservation admissions, NOT physical
architectural BRP/WRP counts or delivery proof. No target PID/address CLI exists.
JSON includes honest self smaps_rollup, SELinux context/enforcement, caps/NNP,
config, perf policy, proc mounts/hidepid, memfd negative-write and cgroup visibility.
Desktop results do not remove unknown phone measurements. Audit delivery stays
UNVERIFIED until real phone evidence; no AVC absence-as-success inference.

## 3. Observed verification

- Full local gates PASS: Rust13; Python87; shell14; fmt/clippy-Dwarnings/test--locked,
  multi-GKI/Pixel/Samsung/KMI/4K/Oplus, ShellCheck/actionlint/YAML.
- Native real host smoke PASS: six namespaces, cap/NNP, no inherited host socket,
  sealed-FD3 negative write, tmpfs bounds/cleanup, snapshot type/size negatives,
  supervisor termination. Host checks are not ColorOS runtime proof.
- Both CIL variants with common fragment compile against the minimal fixture.
  Malicious offline perf/network and self-probe kernel-event/ptrace/cross-domain
  perf/CAP_PERFMON grants FAIL neverallow. No dontaudit/permissive/live loader.
  **Full AOSP16 + actual ColorOS policy link/neverallows are NOT verified** because
  the product policy/build inputs are not supplied. Device enrollment remains a gate.
- Actual source validation [46367269665](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46367269665)
  PASS on73a581e05c1fd258206051f9492fba89eb435129. Subsequent final-HEAD validation
  is captured in the local final-head-ci.json ledger and final handoff, not inferred.
- Earlier CI46365799584 failed on missing ignored artifacts/ workspace; fixed.
  CI46365930381 cross-build exited74 without sufficient diagnostics; failure logs
  retained. New provisioning uses official Google archive checksum/size; ELF
  checks avoid early-consumer pipelines and print failing line/exit. The old
  header-pipeline stress replay200/200 passed; that exit74 root cause is not proven.

## 4. Golden preservation and rollback

Fresh exp01/test05 offline rechecks: exact UTS/ARM64/4K; stock15615/WLAN3081/
cellular2642 (46 modules) all missing0/CRC0; protected330, rfkill15, TIPC4,
SELinux manual5/5; unzip/installer guards PASS. This does NOT certify exp02.

- exp01 Image SHA256245506406af94a10596219625dc1f08e7e7c946e659bd9eec855aee67001e203
- exp01 ZIP SHA2565e854d4108baa6b4182e4370277af0008918cab263d3fe11f319d7effc217f65
- test05 ZIP SHA25677c823cffaec54f47da3a18240ac2c7a2fc2376660122d204bf53679da62f0ef
- All68 protected file hashes PASS; main cd676aa08150c627de84796104ed4baa6aed00b6,
  tag objecte02fe2a1eeb50d9a74523a4f60e630d4c8b7c78f, feature40ee37775af7b5209d28c1b2b55def58148f7421 unchanged.

Same four role files reopened (scope: launcher preflight copy, not full-project rollback):

1. `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/lane1-transaction/MODIFIED_FILE`
2. `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/lane1-transaction/DIFF_FILE`
3. `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/lane1-transaction/VERIFICATION.txt`
4. `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/lane1-transaction/ROLLBACK.sh`

Identical spoof release/config input: BASELINE exit1 (old interface usage failure),
MODIFIED exit0 ISOLATION_CONFIG_PASS, ROLLBACK exit1. Restored SHA equals original;
patch reconstructs modified copy. Earlier role evidence archived under history.
Full literal stdout/stderr and exit codes are in the transaction ledger.

No release/tag/main merge/force-push/device commands. No local heavy kernel clones
or firmware downloads were created; protected sim directories untouched. Git has
one **pre-existing user edit** in `/home/yuukari_ne/My-Project/custom-phone/kernel-build/docs/cloak-exp01/DEEP_RESEARCH_STEALTH_ARCHITECTURE.md`
(Samsung→Samung typo), preserved unstaged; do not claim global clean status.
