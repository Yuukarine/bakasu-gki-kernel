# Multi-device staging qualification

Baseline: `9b7ddedb696480f6a8c7dde55426946f4fb53bc1`, branch `feat/multi-gki-architecture`.
Staging only: no release, tags, main merge, adb or fastboot. Ace3V profile,
original AK3 scripts, test01–05 artifacts and sim_baseline/sim_debug remain immutable.

| Phase | State | Evidence / next action |
|---|---|---|
| 1 Device/source audit | DONE | Official source inventory, Pixel/Tensor and Oplus isolation |
| 2 AOSP + Pixel | PARTIAL | Five AOSP DONE; Pixel-specific firmware/consumer qualification BLOCKED |
| 3 Oplus expansion | BLOCKED | Require independently verified ROM consumer/protected baseline |
| 4 Native 6.18 | PARTIAL / BLOCKED | Native pristine build+Google CRC0/0 DONE; no qualified SUSFS port |
| 5 Staging/gates | PARTIAL | Five hash-bound bundles + local/CI PASS; unqualified targets excluded |
| 6 Preservation/report | DONE (audit only) | 64files/refs preserved, temporary sources cleaned, final report written; does not complete blocked qualification |

## Integration discovery
- Loaded project BakaSU/GKI skill and installed `find-skills` skill.
- `autoskills` executable/integration not installed (exit 127); tool catalog has no such integration.
  Local equivalent: select project-specific skill, inspect active gates and preserve evidence.
- Existing five successful builds retained as historical evidence only; new guarded packaging
  requires fresh qualification. Never promote physical-device compatibility from QEMU alone.
- Four transaction roles extended at `artifacts/test05-transaction/`; previous ledger preserved.

Checkpoint Phase1: official boot/GKI/Pixel docs downloaded with hashes; Google 6.18 refs and OnePlusOSS inventory queried. Pixel compatibility explicitly unproven without firmware consumer evidence.

Checkpoint universal staging: 13 Rust tests, 37 multi-GKI tests, all 12 shell suites, fmt/clippy/ShellCheck/actionlint/YAML/diff passed locally. Generated guards tested before core access; golden scripts unchanged. Fresh CI builds will bind new guarded ZIPs to source/ABI/QEMU evidence.

Checkpoint Pixel/Oplus discovery: 8 exact Pixel Android16 manifest SHAs (Google source),
4 exact OnePlusOSS common SHAs and observed sublevels recorded. Discovery descriptors
reject build/release: device ROM consumer baselines are not present. This is an
explicit unmet qualification requirement, not a claim that source inventory is a build.

6.18 experiment: pinned musl pahole **v1.27 executes successfully** with native libs;
old linux-x86 layout blocker resolved. Native Rust1.91.1.p4 + Clang22/LLD22 pinned
from exact superproject. Exact `git apply --check` of SUSFS6.12 fails in 8 paths,
including XArray mount-ID allocation and changed namei/readdir/stat interfaces.
Incomplete port is diagnostic-only, not integrated or marked qualified. A separate
pristine native build/probe-negative workflow will establish toolchain/CRC evidence.

Checkpoint host regression: 13 Rust /38 multi-GKI /12 shell suites PASS, complete
fmt/clippy/ShellCheck/actionlint/YAML/diff PASS. Guard transaction observed on the
same Samsung input: BASELINE `CORE_TOUCHED\nFLASH\n` exit0; MODIFIED abort exit1
before core; ROLLBACK restored baseline output/exit0 and hashes/modes.
Ace offline recheck: 15,615 stock exports plus3,081 WLAN and2,642 cellular imports
zero errors; protected330, rfkill15/TIPC4, manual SELinux5/5; ZIP unchanged.

Checkpoint Phase2 DONE: real build-gki runs6.1=46263541526,6.6=46263544142,
6.12=46263547252,5.15=46263550127,5.10=46263553581 all PASS. Each includes
Google reference ABI0/0, actual QEMU init + active SUSFS UAPI, new guarded ZIP,
and multi-format staging export. Local downloads re-executed all five gates;
fresh local QEMU also PASS for all five. Staging index contains all five targets.
This does not unblock Tensor/Oplus firmware-specific qualification or6.18 SUSFS.

Checkpoint staging inventory: five new real CI runs all PASS; each ZIP and Image/raw/gz/lz4
hash verified, all five local QEMU reboots PASS. Machine-readable STAGING_MANIFEST.json
contains 5 ci-verified bundles, 1 immutable hardware-verified legacy reference, and
13 BLOCKED discovery descriptors. No fake Pixel/Oplus hardware claims. Final local
rerun: 13 Rust /40 multi-GKI /12 shell suites, fmt/clippy/ShellCheck/actionlint/YAML
all PASS (exit0). Preservation recheck:64 files byte-identical; local/remote main,
annotated tag object, all remote tags and release inventory unchanged.

Checkpoint report: FINAL_STAGING_REPORT.md records real build IDs, Linux releases,
Google reference counts, all20 payload hashes, golden ABI/protected/SELinux results,
and remaining Pixel/Oplus/6.18 requirements. Full Phase2 remains PARTIAL because
Pixel-specific qualification is not satisfied by generic QEMU. Native6.18 diagnostic
retry46265263820 is still running; no SUSFS port qualification or readiness granted.

Checkpoint6.18 terminal:46265263820 PASS pristine native build;10.029 Google
references0missing/0CRC. Downloaded actual Image/config/symvers/logs and reran CRC
locally. QEMUnegative `/init` rejects absent SUSFS, expected PID1 exit/panic; a
separate control init boots/powers off cleanly (exit0), no KSU/SUSFS. This resolves
native toolchain/pristine build blocker but NOT GoldenStack qualification. No
6.18 experimental-QEMU+SUSFS label or ci-verified artifact issued.

Checkpoint Phase6 audit DONE: temporary research sources removed, only sim_baseline
and sim_debug retained under.tmp. All64 preserved files and remote tag/release/main
inventory rechecked unchanged. Final report and staging manifests reopened.
Campaign remains PARTIAL: Phase2 Pixel, Phase3 Oplus and Phase4 SUSFS6.18 require
qualification evidence; no completion sentinel appended.

## Partial-gap continuation from af6be6a

Mũi1 RUNNING: restore pinned native6.18 source for complete API/ABI port trial;
prior pristine run46265263820 and negative control reused, not relabelled PASS.
Mũi2 RUNNING: fetched Google official OTA inventory; selected Pixel7/panther and
Pixel8/shiba Android16 public dl.google.com full OTAs. HTTP Range206 confirmed;
extract selected partitions and validate payload/partition hashes before ABI claims.
Mũi3 RUNNING: query public OTA indexes and official download provenance for
OnePlus12/12R, without inheriting Ace3V consumer/protected allowlist.
CHƯA RELEASE and ZERO-SAMSUNG remain mandatory. All prior5 staging bundles immutable.

Checkpoint Pixel firmware: full official Google OTA streams SHA256 matched published
checksums for panther/shiba; all5 selected partitions verified operation+partition
hashes. Local recheck of exact parent build46263541526 passed all5 gates; fresh
QEMU init+Active SUSFS PASS. Pixel7 34555imports/591modules and Pixel8
20027imports/331active4K modules:0missing/0CRC, nine Samsung/KMI guard cases PASS.
Pixel8 additionally inventories320alternate16K modules, explicitly not qualified.
Added pinned firmware-qualified descriptors and12 hostile/positive consumer tests.
Independent CI workflow pending; no claim of Tensor hardware runtime.

Checkpoint6.18 DOCUMENTED_PARTIAL: exact apply trial exit1/eight rejected paths;
source-line/hash audit records XArray vs IDA/counter ownership, mount hlist,
namei/readdir/statx/GUP changes. No complete BakaSU+SUSFS port, no integrated
CRC result inferred from pristine10029/0/0, no qualified ZIP issued. Existing
no-log fallback repair verified on temporary source. Remaining work explicitly
listed in05-partial-gap-followup.md; no gate/profile/baseline weakened.

Checkpoint Oplus DOCUMENTED_BLOCKED: OnePlus12EU128/12REU131 official-source
candidates checked. OxygenUpdaterv2.10 inventory200 but methods/recent403
(after131522retry), OnePlus repair API DNS failure; public Telegram Oplus-CDN
link HTTP200 returns responseCode2306/body:null, not a valid OTA. No invented
baseline/build/consumer count and no Ace allowlist copied to new SoCs.

Checkpoint Pixel DONE (firmware4K CI scope): qualification46270685948 PASS at
1084f12; downloaded real CI artifact confirms Google8912/0/0, fresh QEMU init+
Active SUSFS UAPI, Pixel7 34555/591 and Pixel8 20027/331 consumers0/0, AK3/
Samsung/KMI guard PASS. Parent build46263541526 reused byte-identically. Two
firmware profiles enrolled in STAGING_MANIFEST.json; no Tensor hardware claim.

Checkpoint final gates: ci-validate46270685974 PASS. Local13Rust/40multi-GKI/
12Pixel tests/12shell suites+fmt/clippy/ShellCheck/actionlint/YAML/diff PASS;
all5 retained AOSP Images rechecked through5gates and fresh QEMU:10commands exit0.
Ace real offline recheck stock15615/WLAN3081/cellular2642(46modules)0/0,
protected330/rfkill15/TIPC4/SELinux5/5 and original ZIP SHA unchanged.

Checkpoint cleanup DONE: removed pixel-fw/oplus-fw/partial618 and all newly
created.tmp working trees; only sim_baseline/sim_debug remain.64protected files
and78 immutable prior staging/evidence files hash-identical (only consolidated
STAGING_MANIFEST.json intentionally extended). Local/remote main cd676aa and
annotated tag object unchanged; remote tag/release inventory unchanged.

Outcome: Mũi1 DOCUMENTED_PARTIAL (port incomplete, no qualified6.18 ZIP);
Mũi2 DONE for2exact4K firmware profiles; Mũi3 DOCUMENTED_BLOCKED for2Oplus
candidates. Completion token means resolved OR evidenced/documented, **not**
all devices ci-verified or all requested kernel porting complete. CHƯA RELEASE.
ALL_PARTIAL_GAPS_RESOLVED_OR_DOCUMENTED

## Tiếp tục từ bfbcc06

Mục 1: 6.18 **DOCUMENTED_PARTIAL** — exact native trial `git apply --reject` exit1,
8 reject paths; no-log fallback verified only on temporary SUSFS source; no
integrated build/ABI/QEMU/ZIP claim.

Mục 2: Universal AK3 renderer **4K GUARD IMPLEMENTED** before `ak3-core`; 4K
allow, 16K/64K/unknown abort fixtures PASS. Existing five AOSP/Pixel bundles
remain byte-identical; new packaging receives guard.

Mục 3: Oplus **BLOCKED (manual OTA required)** — offline drop-in command and
bounded full-payload/vendor_dlkm enrollment tool plus fixtures added. It never
modifies source or infers 0/0 from unverified input.

Checkpoint guard/drop-in: local `13 Rust /40 multi-GKI /12 shell + page-guard 2 /
Oplus-enrollment 6` tests PASS; old AOSP/Pixel package hashes remain unchanged.
Offline Oplus parser requires exactly one full payload v2 or vendor_dlkm.img,
never mutates source and emits ENROLLED_UNQUALIFIED until real build gates pass.
Temporary firmware/source trees are removed after checks; only sim_baseline/sim_debug
remain. No main/tag/release/adb/fastboot operation.
ALL_REMAINING_BLOCKERS_PROCESSED

Validation cuối trên `ba778689d892156c7a9e3a453d3d561ba97af0cd`: ci-validate
46275969803 PASS; qualify-pixel-consumers 46275687419 PASS trên parent b6 (không đổi kernel artifact). Working tree sạch,
main cd676aa và tag object e02fe2a1 nguyên vẹn, test-05 SHA256 giữ nguyên.
Lane1 checkpoint started

Lane1 complete: Android17/6.18 profile, ABI inventory, research workflow, and active matrix entries retired. Five AOSP profiles remain; Pixel 7/8 4K and offline Oplus enrollment remain. Local gates passed and ci-validate Run 46282518437 passed on eb1c530209c306fef3b9bb667aabd350fd53cd86.
