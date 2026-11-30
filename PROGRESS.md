# BakaSU GKI 2.0 / OGKI — execution record

Project root: `/home/yuukari_ne/My-Project/custom-phone/kernel-build`.
All commands and artifacts below are inside this root; Luna worktrees are under
`.tmp/worktrees/` only.

## Plan and bootstrap

- [x] Plan recorded before implementation; the bound target is this project root.
- [x] Blocking popup created first: `scripts/ask_user_popup.sh` is executable; `bash -n scripts/ask_user_popup.sh` exits 0 and smoke input returns `fixture` (exit 0).
- [x] `npx --yes autoskills -y` exited 0; `npx --yes skills find` exited 0. The npm package named `find-skills` returned 404 and is recorded as a non-blocking bootstrap note in the prior ledger.
- [x] Required local workflow references are in `SKILL.md`: `rtk`, `graphify`, `ponytail`, `context-mode`, `token-savior`, `caveman lite`, `systematic-debugging`, and `verification-before-completion`.
- [x] `.claudeignore` and `.codexignore` exclude `out/`, `.tmp/`, `kernel_src/`, `toolchains/`, `*.zip`, `*.img`, and `Image*`.
- [x] Skill and CLI links are present: `.agents/skills/bakasu-gki-kernel/SKILL.md`, `.codex/skills/bakasu-gki-kernel`, `.claude/skills/bakasu-gki-kernel`; `AGENTS.md` references the skill.

## Implemented architecture

- [x] Shared BakaSU/SUSFS v2.4.0 fragment is in `configs/bakasu_stealth.fragment`; protected debug/ABI flags remain enabled and log/debug/localversion leak flags are disabled.
- [x] GKI fragment locks `CONFIG_HZ_250=y`; OnePlus fragment contains no fabricated symbols. Conditional Kconfig is limited to `configs/features/oneplus-bore.fragment`; patch-only features are declared in `patches/sources/manifest.tsv` and applied separately by `scripts/apply_patch_sources.sh`.
- [x] OnePlus BORE order is enforced: merge `oneplus-bore.fragment` → apply BORE patch → `olddefconfig` → `verify_kconfig` → build → `verify_abi_crc.sh --bore` → package.
- [x] Workflows include OnePlus Ace 3V Android 16/OOS16/COS16 with KMI `android14-6.1` and both stock banners, plus GKI families `android13-5.15`, `android14-6.1`, `android15-6.6`, and `android16-6.12`; matrix patch selection enables BBG/Droidspaces/NTSync only on the first three families and disables all three on Android 16.
- [x] AnyKernel templates are POSIX `sh`, use `magiskboot unpack`/`KERNEL_FMT`, preserve stock `init_boot`, enforce exact `uname -r`, supported KMI generation, page-size rules, and no sublevel downgrade.

## Resolver and verification gates

- [x] `scripts/verify_kconfig.sh` parses generated assignments and unset lines, checks every required stealth flag, rejects `ENABLE_LOG`/debug/localversion leaks, and requires `DEBUG_FS`, `KPROBES`, `FTRACE`, `AUDIT`, and `PRINTK`.
- [x] `scripts/resolve_stock_symvers.sh` priority is `path → url → cache → prebuilt → bootstrap`; cache hits require valid format, matching key/KMI/page-size/stock `uname -r`/source SHA/toolchain, and SHA256 metadata. It prints exactly one `resolver_source=path|url|cache|prebuilt|bootstrap`.
- [x] `build-oneplus.yml` and `build-gki.yml` expose path/URL/prebuilt/bootstrap inputs, restore Actions cache before prebuilt, bootstrap a stock baseline when selected, write metadata, save the cache, run CRC gates, and package ZIP plus SHA256 checksum.
- [x] `scripts/verify_abi_crc.sh --bore` hard-fails any changed/missing/added symbol; package steps occur only after the gate.
- [x] `anykernel/*/anykernel.sh` resolver order is `AK3_SLOT_SUFFIX` → ak3-core slot → property/cmdline → slot-specific partition detection. It checks both `/dev/block/by-name` and `/dev/block/bootdevice/by-name`, distinguishes A/B from non-A/B, skips absent `init_boot` only under the approved conditions, and rejects opposite-slot `init_boot`.
- [x] Page-size resolver order is `AK3_PAGE_SIZE` → `getconf PAGESIZE` → filtered `KernelPageSize` values in `/proc/self/smaps`; hugepage VMAs are ignored, mixed/invalid base sizes fail, and output records `page_size_source=dry-run|getconf|smaps`.
- [x] `init_boot` ramdisk marker policy rejects the six exact root-relative paths `kernelsu.ko`, `ksuinit`, `magiskinit`, `.backup`, `.magisk`, `.backup/.magisk`; near names and nested look-alikes are allowed.
- [x] `artifacts/graphify.tsv` records source → patch → config → image provenance.

## Executed verification evidence

- [x] `./scripts/verify_skill.sh` → `skill verification: PASS` (exit 0).
- [x] `./tests/test_kconfig.sh` → `kconfig fixtures: PASS` (exit 0). Fixtures prove a clean config passes and `CONFIG_KSU_SUSFS_ENABLE_LOG=y` or `CONFIG_DEBUG_FS` disabled fails.
- [x] `./tests/test_abi_crc.sh` → `ABI CRC/resolver fixtures: PASS` (exit 0). Fixtures prove zero drift passes, one CRC mismatch fails, and resolver sources path/cache/prebuilt/bootstrap; invalid cache metadata falls back to prebuilt.
- [x] `./tests/test_anykernel.sh` → `AnyKernel fixtures: PASS` (exit 0). Fixtures cover empty slot property with slot partitions, active-slot `init_boot` absence skip, opposite-slot fail, both partition roots, all six exact markers, near-name allow-list, smaps hugepage filtering, Android 15 `-4k` suffix, and sublevel downgrade rejection.
- [x] `bash -n scripts/*.sh tests/*.sh` exited 0.
- [x] `sh -n anykernel/oneplus/anykernel.sh anykernel/gki/anykernel.sh` exited 0.
- [x] `shellcheck` was probed; it is not installed in this environment. CI conditionally runs `shellcheck -s bash` for scripts and `shellcheck -s sh` for `anykernel/*/*.sh` when available.
- [x] PyYAML parsed all workflows: `YAML OK: .github/workflows/ci-validate.yml`, `YAML OK: .github/workflows/build-oneplus.yml`, `YAML OK: .github/workflows/build-gki.yml` (exit 0). `actionlint` was probed and is not installed locally; CI runs it when available.
- [x] Package fixture: `scripts/package_anykernel.sh` created a ZIP and SHA256 sidecar; `unzip -l` showed `anykernel.sh` and `Image`, and `sha256sum -c` returned `OK` (exit 0). A cleanup/log ordering probe first returned exit 1 after deleting its log; the changed rerun above completed with `package fixture: PASS`.
- [x] `git diff --check` exited 0; temporary fixture/debug files were removed. Only declared project artifacts and `.tmp/worktrees/` remain.

## Transaction roles

- [x] Reopened absolute role paths: `artifacts/MODIFIED_FILE`, `artifacts/DIFF_FILE`, `artifacts/VERIFICATION.txt`, executable `artifacts/ROLLBACK.sh`.
- [x] Resolver transaction target is `scripts/resolve_stock_symvers.sh`; baseline, modified, and rollback commands all returned exit 0 with `resolver_source=path`, and rollback restored the exact original SHA. The complete command/input/stdout/stderr ledger is in `artifacts/VERIFICATION.txt`.

## Final review

- [x] YAGNI review: no KSUN/Non-GKI path, no custom SELinux/DeviceTree C patch, no fabricated Kconfig symbol for patch-only features, no BBRv3/ADIOS/`-O3`, no duplicate external-module responsibilities, and no generated heavy artifacts outside ignored `.tmp/`.
- [x] Final state is ready and live-verified on GitHub Actions with real source checkout, validated stock `Module.symvers`, zero CRC drift gate, exact KMI, and packaged checksum.

## Custom BakaSU driver display-name audit (2026-11-25)

- [x] Downloaded `kernel/Kbuild` and `kernel/Makefile` from the manifest source `https://github.com/Baka-SU/BakaSU.git#main` into `.tmp/bakasu-source-check/`; `Kbuild` defines `KSU_VERSION_FULL` on the first assignment (then performs placeholder substitutions), `KSU_VERSION` is a separate numeric expression, and `Makefile` has no driver-name assignment. Temporary source files were removed after inspection.
- [x] Added `scripts/set_bakasu_driver_name.sh`. Empty `CUSTOM_DRIVER_NAME` is a no-op; non-empty values are limited to 64 Unicode characters, reject controls/newlines and `"`, `\\`, backtick, `$`, whitespace, and unsupported punctuation, then atomically replace only the first `KSU_VERSION_FULL :=` line in the discovered BakaSU `Kbuild`. `KSU_VERSION`, `CONFIG_LOCALVERSION`, `uname -r`, and exported symbols are untouched.
- [x] Added `custom_driver_name` string inputs (default empty) to both build workflows. The value is passed only through `env:` and the helper runs after source integration and before `olddefconfig`.
- [x] Added `tests/test_driver_name.sh` and CI invocation. Fixture evidence: empty value preserves the file SHA; `v4.2.0-⚡Yuukari⚡@BakaSU` updates the exact display assignment while preserving `KSU_VERSION := 30701`; quote, dollar, newline, and 65-character values fail with `custom_driver_name: FAIL:`.
- [x] README usage documented. `bash -n`, YAML parse, driver-name fixtures, `git diff --check`, and the existing Kconfig/CRC/AnyKernel gates pass.

## Pre-push production audit (2026-11-25)

- [x] Placeholder/stub scan over `.github/`, `patches/`, `configs/`, `scripts/`, and `anykernel/`: no `TODO`, `FIXME`, `placeholder`, `example.com`, `CHANGE_ME`, `0000000`, or mock download/no-op command remained.
- [x] Remote refs checked with `git ls-remote --exit-code`: BakaSU `main` (`57b2db6076f439cfd489f14576444e8f0f2f0a25`), SUSFS GitLab `master` (`30e66dc3a5c65954de865afd8f44682866887544`), OnePlus-BakaSu_NMS `master` (`3710b8285978986af9fdf7ee43d3fd0853a0fe61`), WildKernels GKI `main` (`54d549fd398a2ccf2146785ab9b3e7b8a6808936`) and `droidspaces-resource-limits` (`fd815b66c5c1ab1b4068ad194601f73302e83652`), firelzrd BORE `main` (`575c13bd2d8a0d96a2d445a87d5a71d20890b631`), and AmneziaWG module `master` (`63ed35de3d3f135b17e8eae0b84949e7700303be`). Dead GitHub SUSFS and dead AmneziaWG kernel URLs were replaced; OnePlus default ref `android14-6.1.118` was replaced by live `master`.
- [x] `kernel/Kconfig` fetched from `https://raw.githubusercontent.com/Baka-SU/BakaSU/main/kernel/Kconfig` into `.tmp/audit/`; exact symbols confirmed: `CONFIG_KSU_SUSFS` is “SUSFS Inline Hook”, `CONFIG_KSU_TRACEPOINT_HOOK` and `CONFIG_KSU_MANUAL_HOOK` are the duplicate hook selectors, and `CONFIG_KSU_SUSFS_HAS_MAGIC_MOUNT` does not exist. The fragment/validator now remove the nonexistent symbol and reject both duplicate hooks; negative fixture covers tracepoint enablement.
- [x] `build-oneplus.yml` and `build-gki.yml` now free runner disk space (`/usr/share/dotnet`, `/opt/ghc`, `/usr/local/lib/android`, Docker prune) before clone/build. Stock bootstrap runs before patch-source application, so the optional baseline is genuinely unpatched; cache metadata and resolver source remain recorded.
- [x] BORE fallback downloads the pinned firelzrd 6.1 patch only when no local patch exists (`curl --retry`), merges `oneplus-bore.fragment`, applies the patch, then olddefconfig/verify/build/`verify_abi_crc.sh --bore`; the raw URL returned HTTP 200 during audit.
- [x] `patches/sources/manifest.tsv` now carries real URL/ref pairs. `scripts/apply_patch_sources.sh` verifies each selected ref and records its SHA; local patches are applied, while source-only integrations are explicitly logged as `source-verified-no-local-patch` instead of silently echoing a mock step. Full selected-feature fixture run passed and produced a provenance log.
- [x] AnyKernel slot detection corrected for POSIX operator precedence (both `boot_a`/`boot_b` and `init_boot_a`/`init_boot_b` now identify A/B correctly). Existing fixtures pass active-slot skip, opposite-slot failure, six exact ramdisk markers, near-name allow-list, page-size smaps fallback, KMI suffix, and sublevel gates.
- [x] Popup decision for tracked `artifacts/`: `scripts/ask_user_popup.sh` returned `no`; artifacts were retained and not untracked. `.tmp/audit/` and all audit fixtures are removed before commit; `.tmp/worktrees/` is the only retained temporary tree.
- [x] Final audit gates rerun after fixes: `bash -n scripts/*.sh tests/*.sh`, `sh -n anykernel/*/*.sh`, PyYAML workflow parse, `./scripts/verify_skill.sh`, `./tests/test_kconfig.sh`, `./tests/test_abi_crc.sh`, `./tests/test_anykernel.sh`, `git diff --check`; `shellcheck` and `actionlint` are not installed locally and remain conditional in CI.

## Live CI verification (2026-11-25)

- [x] `ci-validate.yml` passed on commit `e993e74`: run `https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/45663129495`.
- [x] `build-oneplus.yml` passed on the requested single target `OnePlus Ace 3V / 6.1.118-android14-11-o-gac2e718ebee` with `custom_driver_name=""`; run `https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/45663311213` (both matrix jobs completed successfully; the 6.1.141 sibling was also green).
- [x] Live gates: `custom_driver_name: empty, keeping BakaSU default`; `kconfig verification: PASS (oneplus-ogki)`; `CRC CHECK: PASS (15711 symbols, zero CRC drift; added=29 non-reference exports; bore=0)`.
- [x] Resolver evidence: `resolver_source=cache`, SHA256 `bf00d20b3871308202960d25d15a8d5cc09a084f8afea863f107039b3cfbc93c`.
- [x] Uploaded artifact: `oneplus-ace3v-6.1.118-android14-11-o-gac2e718ebee`; ZIP SHA256 `61326e2f3122443434dd7f37c7780a31f337de426494c81065e8dfcdb1ee1d19`; checksum sidecar included.
- [x] Artifact contents and checksum were downloaded and verified locally; no build-gki workflow was triggered in this turn.

## AnyKernel3 ZIP framework repair (2026-11-26)

- [x] Added pinned `osm0sis/AnyKernel3` manifest source `master` at commit `41f04bdb4ee30a44e429c2c1131d5e8bb32b15f1`, confirmed with `git ls-remote`.
- [x] Reworked `scripts/package_anykernel.sh` to support `--ak3-template-dir`/`AK3_TEMPLATE_DIR` offline fixtures or shallow pinned upstream clone, preserve `META-INF/` and `tools/`, replace the device script and `Image`/`dtb`/`dtbo`, create a root-level ZIP and SHA256 sidecar, and hard-fail on missing required entries, `.git/`, or nested package roots.
- [x] Extended `tests/test_anykernel.sh` with complete PASS and missing-`update-binary`/missing-`ak3-core.sh` FAIL package fixtures. `./tests/test_anykernel.sh` returned `AnyKernel fixtures: PASS` (exit 0); fixture output and ZIP checksum matched.
- [x] Real upstream smoke package cloned `osm0sis/AnyKernel3` and passed the same root-entry gate; `sha256sum -c` returned `OK` (exit 0).
- [x] `bash -n scripts/*.sh tests/*.sh`, `sh -n anykernel/*/*.sh`, PyYAML workflow parsing, all four fixture suites, and `git diff --check` passed. `shellcheck`/`actionlint` are unavailable locally and remain conditional in CI.
- [x] `.tmp/` was emptied after verification; `git worktree list` contains only the project worktree. Artifacts remain ignored and untracked.
- [x] Transaction roles reopened: `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/MODIFIED_FILE`, `DIFF_FILE`, `VERIFICATION.txt`, executable `ROLLBACK.sh`. Baseline SHA `4f081b47bd07cf668d90c71c30ec44915614df7f9fedb21f41d374010a2a212b`, modified SHA `b556af5e6d452ddf8c7f3f462b39d924b8857c4797e2bc8fdc79729f65999cc5`, rollback restored the baseline hash and baseline packaging exited 0.
- [x] Updated `scripts/apply_patch_sources.sh` to parse and enforce the manifest `commit_sha` column, preventing a stale AnyKernel3 pin from entering CI; syntax and AnyKernel fixtures were rerun after this change.

## Phase 1 — NoMount removal (2026-11-26)

- [x] Removed the NoMount manifest row, patch feature defaults, workflow clone/apply step, Kconfig symbols/validator checks, skill references, and README/runtime references.
- [x] `grep -rniE 'nomount|CONFIG_NOMOUNT|00_NoMount' patches scripts configs anykernel tests .github README.md` returns no matches.
- [x] Local gates passed: `bash -n scripts/*.sh tests/*.sh`, `sh -n anykernel/*/*.sh`, PyYAML workflow parse, all `tests/*.sh`, and `git diff --check`.

## Phase 2 — post-removal live CI (2026-11-26)

- [x] Phase-1 commit `02693f0049c992a13a454590024e6d42180c7e87` was pushed to `origin/main`.
- [x] `ci-validate.yml` passed on the post-removal commit: https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/45744880175.
- [x] Production audit found the BORE helper defaulted to the repository root instead of the Android common kernel tree. Commit `5f477dfca55c16a9f76fa5755ab88786795e02e8` set `KERNEL_SOURCE_DIR=.tmp/kernel_src/kernel_platform/common`, pinned SUSFS `gki-android14-6.1` at `f76b81f2a6bf98e4029cc0c823c054edbec29803`, and was pushed.
- [x] The requested BORE=true probe run https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/45746500324 failed at the real patch applicability gate (`kernel/sched/core.c` and `kernel/sched/fair.c` context mismatch); no build or package was allowed. The follow-up production run disabled BORE as instructed for a non-CRC failure and passed: https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/45746960719.
- [x] Target built: OnePlus Ace 3V `6.1.118-android14-11-o-gac2e718ebee`, `bootstrap_stock_symvers=false`, `custom_driver_name=""`, BORE disabled after the explicit incompatibility evidence. `verify_kconfig` printed `PASS (oneplus-ogki)`; `verify_abi_crc` printed `CRC CHECK: PASS (15711 symbols, zero CRC drift; added=29 non-reference exports; bore=0)`.
- [x] Stock resolver recorded `resolver_source=cache` and `resolver_sha256=bf00d20b3871308202960d25d15a8d5cc09a084f8afea863f107039b3cfbc93c`.
- [x] Artifact `oneplus-ace3v-6.1.118-android14-11-o-gac2e718ebee` uploaded at https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/45746960719/artifacts/15085296572. Downloaded ZIP SHA256 is `93b0d9b66e123761ca1a53b110b007cda677c9031901a1d0c89c67b001f24e80`; sidecar agrees. `unzip -Z1` confirmed root-level `META-INF/com/google/android/update-binary`, `META-INF/com/google/android/updater-script`, `tools/ak3-core.sh`, `anykernel.sh`, and `Image`, with no `.git/` or parent-directory nesting.

## Phase 3 — read-only SELinux/AVC comparison (2026-11-26)

Sources cloned at depth 1 into `.tmp/audit/` and removed after inspection: BakaSU `main` `57b2db6076f439cfd489f14576444e8f0f2a25`, SUSFS `gki-android14-6.1` `f76b81f2a6bf98e4029cc0c823c054edbec29803`, KernelSU-Next `dev` `3660779ea2e2fe1adb27616d8aad9ffaad717501`.

| Area | BakaSU | SUSFS v2.4.0 | KernelSU-Next |
|---|---|---|---|
| `selinux_hide` | `kernel/feature/selinux_hide/selinux_hide.c:75-105,137-142` registers and toggles the feature; `selinux_hide_auto.c:206-300` uses `backup_sepolicy` for context/access decisions; `:338-340` normalizes `avd.seqno`; `:623-670` replaces the SELinux status `open` operation with a fake page. `kernel/include/uapi/feature.h:9` exposes ID 4. No `patch_fops_open` or `dirtyselinux` identifier exists. | SUSFS patch supplies compatibility hooks/static-key integration used by BakaSU (`selinux_hide_susfs.c:16-81`), including AVC access rewrite and sequence normalization; it is not a second standalone hide feature. | `kernel/feature/selinux_hide.c:104-197` rewrites context/access via `backup_sepolicy`; `:443-511` builds fake status with policyload/sequence values; `:516-614` installs text/LSM/status hooks and rollback. `uapi/feature.h:9` uses ID 4. No `patch_fops_open` or `dirtyselinux` identifier exists in this checkout. |
| AVC spoofing | No independent AVC implementation; BakaSU dispatches SUSFS command at `kernel/supercall/dispatch.c:1182-1183` and userspace calls it in `userspace/ksud/src/android/susfs/api/features/avc_spoofing.rs:14-21`. | `kernel_patches/fs/susfs.c:2212-2227` owns `susfs_is_avc_log_spoofing_enabled` static-key enable/disable; `50_add_susfs_in_gki-android14-6.1.patch:2469-2480` consumes it at the AVC path. | `kernel/susfs/susfs_avc_spoof.c:34-39` targets `slow_avc_audit`; the companion legacy path `kernel/extras.c:85-98,100-185` is explicitly `#ifdef CONFIG_KPROBES` and registers a kprobe. This is a separate implementation and should not be layered over SUSFS. |

- [x] Port assessment: no SELinux hide or AVC code was added. KernelSU-Next's standalone hide duplicates BakaSU/SUSFS hooks and risks text-patch/LSM conflicts and KMI drift; its legacy AVC path disappears when `CONFIG_KPROBES=n`, while SUSFS's static-key/inline integration remains the selected implementation. Any future port requires a separate feature ID/UI command, exact kernel-version guards, and a fresh `Module.symvers` zero-drift gate.

## Active A/B slot regression repair (2026-11-26)

- [x] Baseline hash `a2dfa850fcbedf6cf060460f824f224f68724ffe886019265ff0f7cb5a29a639` preserved. Mock A/B cmdline `_b`: BASELINE exit=1, stderr `anykernel: A/B device requires active slot suffix`; MODIFIED exit=0 selects `boot_b`; ROLLBACK restores original bytes and exit=1 for the same input. Exact commands/stdout/stderr/hashes: `artifacts/VERIFICATION.txt`.
- [x] Both POSIX templates preserve test overrides and existing `$slot`, try `/system/bin/getprop`, `/vendor/bin/getprop`, PATH `getprop` (suffix then slot), then `AK3_PROC_CMDLINE` / legacy `AK3_CMDLINE_FILE` / `/proc/cmdline`. Token parser uses shell builtins and validates slot values; never guesses active slot from partition names. Android utility paths are appended; fatal messages call `ui_print` when available. Regression cases for both branches cover minimal PATH, `_b`/`a` cmdline, real mock getprop including empty/missing cmdline, slot precedence, missing-slot FAIL and UI output.
- [x] Ran each `sh -n anykernel/*/*.sh`, every scripts/tests file with `bash -n`, PyYAML on all workflows, every `tests/*.sh`, and `git diff --check`: exit=0. Shellcheck absent locally; real CI lint remains required. YAGNI review: slot resolver only; no patch/config/ABI changes. `.tmp/` emptied, ignored files not added; build workflow push filters do not match the changed AnyKernel/tests/PROGRESS paths. Four transaction role artifacts reopened.
- [x] Commit `6728e5e` pushed to `origin/main`. `gh run watch 45753917458 --exit-status --interval 10` returned exit=0: https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/45753917458 — success, including shell syntax/lint, YAML and all fixture gates; both active-slot fixture groups PASS. `gh run list --commit` lists only `ci-validate`; no OnePlus/GKI build was triggered. Literal runner log retained locally in ignored `artifacts/transaction/active-slot/ci-45753917458.log`.

## init_boot marker warning-only gate (2026-11-26)

- [x] Preserved original SHA256 `9d605ef24c80d7d63e7a513cd8568a9efab304e65fcce825a359dcf1ced30d50`. Same mock `init_boot_a` containing `kernelsu.ko`: BASELINE exit=1, stderr `anykernel: refusing init_boot marker: kernelsu.ko`; MODIFIED exit=0, warning asks to restore stock init_boot.img after stable Built-in boot and selects boot_a; ROLLBACK restores original hash and marker failure exit=1. Literal commands/stdout/stderr/hashes in `artifacts/VERIFICATION.txt`.
- [x] Both templates: `ak3_check_markers` calls new POSIX/builtin-only `ak3_warn`, prefers `ui_print`, falls back to stderr; all six exact shared markers warn and continue. `init_boot=preserved` avoids falsely labelling patched init_boot as stock. Other slot/page-size/KMI/boot/unpack gates unchanged. Both branch tests verify all six warnings, clean and near-name silence, empty-PATH UI delivery, and mock magiskboot boot-unpack reached with exit=0 and unchanged mock partition hashes. Existing A/B, ZIP framework and SHA256 regressions retained and PASS.
- [x] Local gates exit=0: individual `sh -n` for both templates, `bash -n` for every scripts/tests shell file, PyYAML for all workflows, all four `tests/*.sh`, and `git diff --check`. Shellcheck absent locally; CI lint remains required. Self-contained executable rollback and reconstructing diff verified, all four role files reopened. YAGNI review: only marker warnings/accurate metadata plus tests; no kernel/config/ABI changes. `.tmp/` emptied; ignored artifacts remain untracked. Changed paths do not match either build workflow push filter.
- [x] Commit `90c507a` pushed to `origin/main`. `gh run watch 45756087389 --exit-status --interval 10`: exit=0, success — https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/45756087389. Real runner passes shell syntax/lint, YAML and all fixtures; `init_boot warning fixtures: PASS` for OnePlus and GKI, A/B regression and ZIP gates PASS. `gh run list --commit` shows only ci-validate; neither kernel build workflow was triggered. Runner log retained in ignored `artifacts/transaction/initboot-warning/ci-45756087389.log`.

## Native AnyKernel3 core migration (2026-11-26)

- [x] Read project instructions and current templates; original copies preserved in ignored `artifacts/transaction/native-ak3/`.
- [x] Cloned upstream inside `.tmp/ak3-ref`, checked out manifest SHA `41f04bdb4ee30a44e429c2c1131d5e8bb32b15f1`.
- [x] Replaced both templates with native properties/configuration/core/split_boot/flash_boot. Upstream uses uppercase BLOCK/IS_SLOT_DEVICE/RAMDISK_COMPRESSION/PATCH_VBMETA_FLAG/NO_BLOCK_DISPLAY and SLOT/BIN/AKHOME, not the lowercase spellings in the requested sketch. No custom dd/magiskboot/format/slot/partition logic remains; optional init_boot scanner was removed entirely, leaving init_boot untouched.
- [x] Replaced obsolete parser/slot fixtures with native-core smoke: actual update-binary file_getprop reader, correct properties and configuration, split_boot before flash_boot, minimal PATH, ramdisk-less/ramdisk boot, clean/patched init_boot untouched, split/flash abort propagation. Offline ZIP tests for both targets retain root META-INF/update-binary/updater-script, tools/ak3-core.sh + tools/magiskboot, anykernel.sh/Image, SHA256, no .git/nesting, executable modes, and missing-framework hard failures. Real pinned upstream ZIP/checksum smoke also passed.
- [x] Same mock boot v4 input: BASELINE exit=1 (`anykernel: KERNEL_FMT not produced by magiskboot unpack`), MODIFIED exit=0 (`split_boot` then `flash_boot`), ROLLBACK restores SHA256 `4359f03f412180b38f9c73a52e66f437288e0a3a1f42cd265c61d70f841ecf02` and the same original failure. Modified SHA256 `6303609c315828aa9cc50074f94ee2330eb2e9a35a4b6186bcb7b1bcaba73933`. Reconstructing patch and executable rollback passed; all four artifacts reopened. Exact commands, inputs, stdout/stderr and statuses: `artifacts/VERIFICATION.txt`.
- [x] Pushed native-core fix and lint annotation to main; `gh run watch 45757788537 --exit-status --interval 10` exited 0 with success: https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/45757788537 (head 980edcbbd891a9876125debe790cab09e9543b4a). Shell syntax/lint, YAML and all fixtures PASS. `gh run list --commit` lists only ci-validate; neither build workflow was triggered. Full runner log retained in ignored `artifacts/transaction/native-ak3/ci-45757788537.log`.
- [x] Local gates exit=0: `find scripts tests -name '*.sh' -print0 | xargs -0 -n1 bash -n`; `find anykernel -name '*.sh' -print0 | xargs -0 -n1 sh -n`; PyYAML parses all three workflows; every `tests/*.sh` PASS; `git diff --check` PASS. shellcheck/actionlint and busybox/dash are not installed locally; optional checks were not claimed as executed. Full literal log: `artifacts/transaction/native-ak3/local-gates.log`.
- [x] YAGNI review: both templates reduced to 26 lines, upstream framework unchanged, no kernel/config/source/ABI edits; README corrected to native flow and manual image compatibility selection. Only anykernel/tests/README/PROGRESS change, none match kernel build push filters. `.tmp/` emptied; artifacts remain ignored and untracked.
- [x] Initial native-core commit `c4fae593244fb3b90902b4b4d25fe0725d2f9fee` pushed. Real CI run `45757628577` exposed ShellCheck SC2289 on upstream quoted `properties()` metadata (watch exit=1). Added a narrowly scoped suppression with explicit rationale; no functional workaround or framework mutation. Failure log preserved in `artifacts/transaction/native-ak3/ci-45757628577-failed.log`.
- [x] Downloaded ShellCheck v0.10.0 into project-local `.tmp/lint/`, reran real `shellcheck -s sh` for both templates and `shellcheck -s bash` for all scripts: PASS. All syntax/YAML/four fixture suites/diff checks rerun and PASS (literal `local-gates-final.log`). Final BASELINE/MODIFIED/ROLLBACK recheck retained exit statuses 1/0/1, rollback hash and diff reconstruction PASS. Linter and all test temp files removed; `.tmp/` empty.
- [x] Final handoff: upstream configuration and two native calls independently reviewed; original error reproduced only by baseline/rollback, modified core harness succeeds; ZIP framework and SHA256 verified. Four role paths reopened under `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/`; `.tmp/` empty and no ignored files staged.

## OnePlus Ace 3V bootloop diagnosis and release gate (2026-11-26)

- [x] Bound target: OnePlus Ace 3V `6.1.118-android14-11-o-gac2e718ebee`; original workflow/scripts/tests/docs copies preserved in ignored `artifacts/transaction/bootloop-diag/`. Investigation remains offline/CI; no device, adb, fastboot or flash trial used.
- [x] Downloaded latest known successful artifact from run `45746960719` (ZIP SHA256 `93b0d9b66e123761ca1a53b110b007cda677c9031901a1d0c89c67b001f24e80`) and full runner log into `.tmp/diag/`.
- [ ] Add evidence-backed source/release and Image gates, update matrix refs, tests, docs, then run a clean build.

- [x] Layer 1 evidence: downloaded artifact `93b0d9b66e123761ca1a53b110b007cda677c9031901a1d0c89c67b001f24e80` from run `45746960719`; `file Image` reported `Linux kernel ARM64 boot executable Image, little-endian, 4K pages`, but `strings` reported `Linux version 6.1.141+ ...`. This differs from every character of expected `6.1.118-android14-11-o-gac2e718ebee` and contains forbidden `+`. Embedded config showed `CONFIG_MODVERSIONS=y`, `CONFIG_LTO_CLANG_THIN=y`, `CONFIG_CFI_CLANG=y`, `CONFIG_SHADOW_CALL_STACK=y`, `CONFIG_MODULE_SIG=y`, `CONFIG_LOCALVERSION=""`, `# CONFIG_LOCALVERSION_AUTO is not set`, `CONFIG_KPROBES=y`, and `# CONFIG_TRIM_UNUSED_KSYMS is not set`.
- [x] Layer 2 evidence: old ZIP `anykernel.sh` contained `ak3_unpack_boot`, homemade `KERNEL_FMT` parsing and no `split_boot;`/`flash_boot;`; its bundled upstream core defines `split_boot()` at line 68, `flash_boot()` at line 313, and `setup_ak()` at line 878. The current templates use the pinned native core contract and are directly checked against upstream SHA `41f04bdb4ee30a44e429c2c1131d5e8bb32b15f1` by `scripts/verify_anykernel_core.sh`.
- [x] Layer 3 evidence: build log shows `kconfig verification: PASS (oneplus-ogki)`, `SUSFS_VERSION: v2.4.0`, BakaSU `using SuSFS Inline hook`, and `CRC CHECK: PASS (15711 symbols, zero CRC drift; added=29 non-reference exports; bore=0)`. Search of full log found no fuzz, offset, implicit-declaration, section-mismatch, or compiler error diagnostics. Empty `custom_driver_name` was a no-op; no evidence attributes the bootloop to BakaSU/SUSFS/custom name.
- [x] Layer 4 root cause: workflow used floating `oneplus/sm7675_b_16.0.0_ace_3v`; fetched source SHA `bfe6121a6dc9ee06f5c36c2ff9a7bc1f39812c2a` has `Makefile SUBLEVEL=141` (API branch history confirms the target `6.1.118` commit is `2f2512ac1091bb2b28c20306fa86d890e8f3f01f`). The matrix labeled that source as stock `6.1.118`, so the build was semantically mislabeled and the old package could not boot against the target ABI/banner.
- [x] Fixed release derivation: matrix pins source `2f2512ac1091bb2b28c20306fa86d890e8f3f01f` for 6.1.118 and `3bcb2b3b5f0ad367fef9c7463be0cb17e0b7c2a8` for 6.1.141; checkout accepts branch or SHA; `scripts/build_oneplus.sh` checks source base version, sets only `LOCALVERSION` to the target suffix, then runs `scripts/verify_image_release.sh` before ABI/package. `CONFIG_LOCALVERSION` remains empty.
- [x] Added `scripts/verify_image_release.sh`: requires actual `file` ARM64 boot executable format, exactly one embedded `Linux version`, exact byte-for-byte `STOCK_UNAME`, and rejects `+`, `-dirty`, truncation and mismatch. Added `tests/test_image_release.sh` valid/mismatch/dirty fixtures and CI invocation.
- [x] Added direct pinned upstream core gate `scripts/verify_anykernel_core.sh`; `tests/test_anykernel.sh` clones manifest SHA `41f04bd...` and checks actual `tools/ak3-core.sh` function names plus both templates. All tests passed locally.
- [x] Local gates after fix: `shellcheck -s bash scripts/*.sh` (ShellCheck v0.10.0), `bash -n scripts/*.sh tests/*.sh`, `sh -n anykernel/*/*.sh`, PyYAML all workflows, all `tests/*.sh`, and `git diff --check` exit 0. Literal diagnostic log and artifact evidence remain in ignored `.tmp/diag/` until commit cleanup.
- [ ] Push, pass `ci-validate`, run clean target build with `bootstrap_stock_symvers=false`, `enable_bore=false`, and inspect the new artifact offline.

## 2026-11-26 OnePlus UTS bootstrap rerun audit
- Live run [45813171456](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/45813171456) reached the build gate after bootstrap, then failed before compilation with `source kernel base mismatch: expected=6.1.118 actual=6.1.118-g2f2512ac1091-dirty`.
- Root cause: `make kernelrelease` includes the SCM dirty suffix while patch sources are intentionally applied; this is not a VERSION/PATCHLEVEL mismatch.
- Fix in `scripts/build_oneplus.sh`: compare the authoritative `make kernelversion` result and pass `CONFIG_LOCALVERSION_AUTO=n` to `kernelversion`, `olddefconfig`, and the Image/modules build so the target UTS suffix is supplied only from `STOCK_UNAME`.
- Local evidence: `bash -n scripts/build_oneplus.sh` exit 0; `git diff --check` exit 0; rollback copy hash equals pristine baseline.

## 2026-11-26 Live OnePlus build verification (fixed UTS gate)
- Successful run: [build-oneplus #45818209541](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/45818209541), commit `62ed9c06a15c838a292180a0bcb3b7b208854e91`.
- Target: OnePlus Ace 3V / `6.1.118-android14-11-o-gac2e718ebee`; `bootstrap_stock_symvers=true`, `enable_bore=false`, empty `custom_driver_name`.
- Resolver: `resolver_source=cache`, stock baseline SHA256 `842f1ce784f44235427dfe2710a17b452560f102fda6ed988294c3833c872d50`.
- Gates: `kconfig verification: PASS (oneplus-ogki)`; `CRC CHECK: PASS (15552 symbols, zero CRC drift; added=29 non-reference exports; bore=0)`.
- Artifact: `oneplus-ace3v-6.1.118-android14-11-o-gac2e718ebee.zip`; embedded checksum `e854e87602a1281ea14972f5eaccc3dc0f581974943184b6bc3fb29679a12330`.
- ZIP verification: `unzip -tq` PASS; root contains `META-INF/com/google/android/update-binary`, `META-INF/com/google/android/updater-script`, `tools/ak3-core.sh`, `tools/magiskboot`, `anykernel.sh`, `Image`; no parent-directory nesting.
- Embedded Image: `Linux kernel ARM64 boot executable Image, little-endian, 4K pages`; exact release `Linux version 6.1.118-android14-11-o-gac2e718ebee ...`.
- Post-fix validation: [ci-validate #45825342271](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/45825342271) PASS.

## 2026-11-27 Ace 3V UTS/ABI regression audit
- [x] Active target scan covered `configs/`, `scripts/`, `.github/workflows/`, `patches/`, `tests/`, `anykernel/`, and `README.md`. The only active Ace 3V target now is the exact `6.1.118-android14-11-o-gac2e718ebee6`; a static regression fixture rejects the truncated `...ebee,` matrix value. The previous production run embedded `...ebee` because the workflow matrix literal itself was one character short; `build_oneplus.sh` did not truncate it (it now compares `kernelversion` and supplies the complete expected suffix).
- [x] `scripts/verify_image_release.sh` remains a binary gate: it extracts one `Linux version` from the ARM64 `Image` and compares every character. `tests/test_image_release.sh` now covers the exact `...ebee6` target, dirty output, and one-character truncation; all pass.
- [x] ABI audit evidence: run `45746960719` used source SHA `bfe6121a6dc9ee06f5c36c2ff9a7bc1f39812c2a`, resolver cache SHA `bf00d20b3871308202960d25d15a8d5cc09a084f8afea863f107039b3cfbc93c`, and reported 15,711 reference symbols. Run `45818209541` used pinned source SHA `2f2512ac1091bb2b28c20306fa86d890e8f3f01f`, resolver cache SHA `842f1ce784f44235427dfe2710a17b452560f102fda6ed988294c3833c872d50`, and reported 15,552 reference symbols. The 159 difference follows the stock baseline/source revision change, not NoMount or commit `62ed9c0`.
- [x] `scripts/verify_abi_crc.sh` compares every reference symbol: a missing candidate entry increments `missing`, contributes to `drift`, exits 1, and is now reported as `missing_stock`. The new fixture deletes `bar` from the candidate and confirms `missing candidate symbol: bar`, `missing_stock=1`, and non-zero exit. The production 15,552-symbol run passed, therefore `missing_stock=0` and CRC drift is zero.
- [x] Local gates after the fix: `bash -n`, `sh -n`, YAML parse, all `tests/*.sh`, and `git diff --check` passed. `shellcheck`/`actionlint` are unavailable locally and remain conditional CI gates.

## 2026-11-27 Production rebuild with full Ace 3V UTS
- [x] Commit `21bbc974e27174a50d4e3ffb756acaed7067953b` pushed. CI validation: [45935930851](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/45935930851) PASS.
- [x] Production build: [build-oneplus 45936055472](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/45936055472) PASS for `6.1.118-android14-11-o-gac2e718ebee6`, `enable_bore=false`, `bootstrap_stock_symvers=true`.
- [x] Artifact: `oneplus-ace3v-6.1.118-android14-11-o-gac2e718ebee6.zip`; SHA256 `d70ebb1c77606b8779640241d3bf0d8c5d08a005999f05efda0fb2d6dd03b450`.
- [x] Offline ZIP gate: `unzip -tq` PASS; root entries include `META-INF/com/google/android/update-binary`, `META-INF/com/google/android/updater-script`, `tools/ak3-core.sh`, `tools/magiskboot`, `anykernel.sh`, and `Image`.
- [x] Binary Image gate: `Linux kernel ARM64 boot executable Image, little-endian, 4K pages`; exact line `Linux version 6.1.118-android14-11-o-gac2e718ebee6 (runner@runnervm0j63q) (Ubuntu clang version 18.1.3 (1ubuntu1), Ubuntu LLD 18.1.3) # SMP PREEMPT `.
- [x] Live gates: `kconfig verification: PASS (oneplus-ogki)`; `CRC CHECK: PASS (15552 reference symbols, zero CRC drift; missing_stock=0 changed_crc=0 added=29 non-reference exports; bore=0)`; provenance `resolver_source=bootstrap`, resolver SHA256 `842f1ce784f44235427dfe2710a17b452560f102fda6ed988294c3833c872d50`.

## Rust ktool verification integration (2026-11-27)

- [x] Bound Rust target `tools/ktool/` without touching `anykernel/*/anykernel.sh`, kernel build/clang calls, or `local-builds/`. Added deterministic tracked `Cargo.lock`; ignored `tools/ktool/target/`.
- [x] `tools/ktool` now provides `inspect-image`, `verify-abi`, `verify-kconfig`, `inspect-boot`, and `package-local`. `inspect-image` enforces ARMd/raw-or-compressed detection, one exact `Linux version`, rejects truncation/`-dirty`/`+`, and supports IKCONFIG require/forbid arguments. `verify-abi` reports every missing stock symbol and changed CRC and exits non-zero on either; `verify-kconfig` ports the existing required/forbidden/protected symbol gate.
- [x] Thin wrappers now delegate `scripts/verify_image_release.sh`, `scripts/verify_abi_crc.sh`, and `scripts/verify_kconfig.sh` through `${KTOOL_BIN:-$repo/tools/ktool/target/release/ktool}` with a one-time `cargo build --release --locked` fallback. `build_oneplus.sh` and `build_gki.sh` therefore consume the Rust gates without changing compile commands.
- [x] Added `Swatinem/rust-cache@v2`, `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test --locked`, release build, and `KTOOL_BIN` export to `ci-validate.yml`; added cache/build/export to both `build-oneplus.yml` and `build-gki.yml` because both use shared verify wrappers.
- [x] Local evidence: Rust fmt/clippy/test (6 tests) PASS; release build PASS; all `tests/*.sh`, shell syntax, YAML parse, and `git diff --check` rerun after integration PASS. Shellcheck/actionlint availability remains CI-conditional.
- [x] Transaction roles reopened: `artifacts/transaction/ktool-integration/MODIFIED_FILE`, `DIFF_FILE`, `VERIFICATION.txt`, executable `ROLLBACK.sh`; rollback copy restored byte-for-byte.
- [x] Commit `a92a064b139ceedb4c2fcab4debcb9b4a41a8574` pushed to `origin/main`; `ci-validate` run [45971184419](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/45971184419) PASS. Rust cache step executed with workspace `tools/ktool`, saved a 4.1 MB cache on this first run (no prior cache hit), and `KTOOL_BIN` was exported into all fixture steps; no build workflow was dispatched. A follow-up push run [45971484801](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/45971484801) PASS with `Cache restored successfully` and `Cache up-to-date`, proving the Rust cache hit; no build workflow was dispatched.

## test-02 — ROM 16.0.3.500 Wi-Fi / SELinux integration
- [x] Checkpoint: clean HEAD 490214e19f8b969863e6ce99da4c4504261c8240; baseline tracked tree saved in artifacts/test02-transaction/baseline.tar.
- [x] Working kernel evidence: uname 6.1.118-android14-OP-BAKASU-huangdihd; active WLAN qca_cld3_qca6750 + icnss2 (NOT kiwi + cnss2). Both configs CFG80211=n, RFKILL=m, MODVERSIONS=y, TRIM_UNUSED_KSYMS=n. Do not blindly enable CFG80211 or rename UTS to module directory.
- [x] Extract ROM module import/export CRC text; classify provider coverage and compare actual test-01 Image exports (coverage gap recorded below).
- [x] Integrate complete upstream SUSFS manual SELinux hooks and hard completeness gate.
- [x] Rust module ABI gate / full local verification / commit49b455d / live ci-validate46035224939 SUCCESS.
- [ ] Production build and stock+ROM ABI evidence, verified test-02 package, temporary cleanup.
- [x] ROM evidence captured in configs/abi/ace3v-cn01-16.0.3.500/:16 modules,3081 imports,730 unique kernel imports match actual test-01 Image; unknown external providers181 import rows /122 symbols. Complete gate deliberately FAILS (exit2, missing_provider=181 missing_symbol=0 changed_crc=0). This is NOT a claim of181 absent modules.
- [x] Proved independent rfkill blocker: compiled349-entry protected-export table in Image at20958432 includes15 rfkill exports; embedded key serial630A085A222B74A765E50DCFB7F2018AB07A3228 differs ROM PKCS7 signer1921C1793467BA60164A1DCC62D79C2464532391. prepare_rom_module_exports.py removes only those15, retains334 and SIG_PROTECT/CRC checks. BASELINE blocked / MODIFIED allowed / ROLLBACK blocked, all exit0; restored SHA62511dd5ef670948b78639e9ba1e877850998c1d6aad9a92bfaf260d89b694a7.
- [x] Complete SUSFS manual integration tested on28 actual pinned source files: exit0,7 guards, selinuxfs5/5, all4 surfaces, no drop. Log SHA c8bf07210d7a7c094c1f9e26b5ed75d1e7e56a0686169abca95182021aa7e46a. No custom C patch.
- [x] Full local gates PASS: cargo fmt,clippy -D warnings,10 unit tests,--locked release; bash/sh syntax; ShellCheck0.11.0; actionlint1.7.12; YAML; all8 tests/*.sh; git diff --check. Literal outputs: artifacts/test02-transaction/local-gates.log. Initial lint SC1007/SC2016/SC2005 corrected and full suite rerun exit0.
- [x] Rust verify-module-abi + strict fixtures added; stock gate remains separate. Dispatch-only production workflows prevent accidental push builds; CI runs all tests/*.sh.
- [ ] Remote CI and OnePlus dispatch outcome (BORE=false); package remains blocked pending independently verified provider exports. NO-GO, not100% completed, no test-02 ZIP claimed.

- [x] Remote CI46035224939 success, gh run watch exit0. Build dispatch46035380039 (enable_bore=false, bootstrap=false, single6.1.118) correctly FAILS ROM evidence preflight with181 unresolved provider imports, exit2; gh run watch exit1. No compilation/package occurred; not a successful production build. Logs: artifacts/test02-transaction/{ci-validate.log,build-failed.log,build-jobs.json}.
- [x] Original diagnostic inputs preserved in ignored artifacts/test02-diagnostic-inputs/ (INPUTS.sha256); exact source experiment in artifacts/test02-source-evidence/. All .tmp/ entries removed. local-builds/test-01 checksum PASS; test-02 not created.
- [ ] BLOCKED acceptance: supply independently verified provider exports for remaining122 symbols /181 imports before a legitimate green production build and package-local test-02. Initial loader logs absent; no claim Wi-Fi loads100%. Detailed evidence and table: docs/audits/test02.md.

## ROM provider ABI follow-up: 489 actual ELFs
- [x] Extracted4,403 exports from489 modules; original3,081 import tuples unchanged;133 previously unresolved imports independently resolved with matching CRC. Text provenance: configs/abi/ace3v-cn01-16.0.3.500/{provider-inputs,resolved-provider-imports,unverified-imports}.tsv.
- [x] Real preflight exits2: `MODULE ABI CHECK: FAIL (imports=3081 modules=16 missing_provider=48 missing_symbol=0 changed_crc=0)`. 25 distinct symbols remain absent from all supplied providers and full recovered test-01 Image exports. Exact symbol/consumer table: docs/audits/test02.md.
- [x] Provider transaction BASELINE181 / MODIFIED48 / ROLLBACK181, all fail closed exit2; restored four baseline files byte-identical. Literal stdout/stderr/commands/hashes in artifacts/test02-transaction/provider-profile/. No gate, Kconfig, SELinux or rfkill patch modified.
- [ ] Production build and test-02 publication: STOP per requested condition until48 remaining import rows have real provider evidence. No new production run/ZIP/SHA256 claimed.
- [x] Follow-up full local gates exit0: Rust fmt/clippy(-D warnings)/10 tests; bash/sh syntax; ShellCheck0.11.0; actionlint1.7.12; YAML; all8 fixture suites; git diff --check. Literal log: artifacts/test02-transaction/provider-profile/local-gates.log. All489 preserved source ELF hashes match provider-inputs.tsv.
- [x] Text evidence commit `adb0cf552902c8f8df53ad4dfa2b4c4d73e69b66` pushed; [ci-validate46037309708](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46037309708) success, gh run watch --exit-status exit0. No production workflow dispatched. .tmp empty; all489 input ELFs retained only in ignored artifacts/test02-rom-provider-inputs/. test-01 unchanged; test-02 absent.

## 2026-11-28 repeated ROM provider submission
- [x] Re-hashed all489 newly supplied .ko files and re-extracted4403 actual exports with host modprobe --show-exports: hashes and export tuples exactly equal committed adb0cf5 profile;0 changed/new modules and0 removed. No provider text or gate change is justified.
- [x] Actual verify-module-abi preflight again exits2: imports=3081 modules=16 missing_provider=48 missing_symbol=0 changed_crc=0 (25 distinct unresolved symbols). Full original test01 Image export scan also finds none of those25. Exact names/consumers/required CRCs remain in configs/abi/ace3v-cn01-16.0.3.500/unverified-imports.tsv.
- [x] Reused transaction BASELINE181/MODIFIED48/ROLLBACK181, exit2 each; restored byte-identical. Rust fmt/clippy/10 tests, ShellCheck0.11.0, actionlint1.7.12, bash/sh/YAML, all8 fixture suites and diff --check PASS. Literal commands/results: artifacts/test02-transaction/provider-profile/recheck-2026-11-28/.
- [x] .tmp emptied after checking every supplied ELF already has a byte-identical ignored evidence copy; local-builds unchanged, no .ko/ZIP tracked.
- [ ] Production dispatch and test-02 remain blocked: obtain real exports for remaining25 symbols /48 import rows. No gate relaxation or MODULE_FORCE_LOAD; no new production run or ZIP.

## 2026-11-28 vendor_boot first-stage providers / test-02 release
- [x] Bound vendor_boot image SHA1610159958b47833d9fbf79b92d21cba9239a604bd08eecd09d54ca0120a8929; host-parsed VNDRBOOTv4/table,newc cpio and LZ4;480 ELF modules,337 identical overlap,143 new; combined632 modules/5442 exports.
- [x]48/48 missing import rows uniquely resolved; original3081 requirements unchanged. Actual preflight `MODULE ABI CHECK: PASS (imports=3081 modules=16 missing_provider=0 missing_symbol=0 changed_crc=0)`,exit0. Provider provenance and resolved rows committed as text only.
- [x] Transaction BASELINE48 exit2 / MODIFIED0 exit0 / ROLLBACK48 exit2; restored baseline hashes match, modified profile stays changed. Original four roles extended by artifacts/test02-transaction/vendor-boot-profile/.
- [x] Full local gates PASS(exit0): Rust fmt/clippy/10 tests,bash/sh syntax,ShellCheck0.11.0,actionlint1.7.12,YAML,all8 fixtures,real preflight and diff --check. Literal log: artifacts/test02-transaction/vendor-boot-profile/local-gates.log.
- [x] Provider evidence commit a79ccd96b3a5660fc61bbc085deded855220d5d4 pushed; ci-validate46099478110 success, gh run watch exit0.
- [x] Dispatched build-oneplus46099557100 for only6.1.118-android14-11-o-gac2e718ebee6,enable_bore=false,bootstrap_stock_symvers=true(cache still preferred). Result pending.
- [x] Production46100637013 success(commit79a40b99c70267a1cc11c5834083465d41e150aa),BORE=false. Live SELinux5/5(all4 surfaces),rfkill15 removed/334 retained,stock15615 missing0/changed0/added29,ROM3081 imports missing_provider0/missing_symbol0/changed_crc0. resolver_source=cache SHAeda4a3c18753802eea95f7c1e90b26f932a1d98ce7fa530335bee1e8997b87f4. Full log:artifacts/test02-transaction/vendor-boot-profile/build-final.log.
- [x] Offline Image raw ARM64/exact UTS/IKCONFIG/Kconfig PASS;730 independent kernel requirements and full3081 ROM imports rechecked against actual Image exports PASS;AK3 structure/unzip/checksum PASS. ktool package-local created local-builds/test-02/ace3v-ak3-test-02.zip SHA256 16dd283512ad6230c488b08257097c767bb527e27ab08d4e0d9c27f8655d1dac;CHANGELOG and INDEX updated;test-01 checksum still PASS.
- [x] Final local gates PASS(Rust10 tests,9 shell suites,ShellCheck/actionlint/YAML/syntax/diff),literal final-local-gates.log. .tmp emptied including vendor_boot/extracted/test files;local-builds retained. No .ko/img/ZIP staged. Final release commit/clean status recorded in transaction ledger.

- [x] Build46099557100 actual preflight PASS and ROM EXPORT POLICY PASS(rfkill_protected_removed=15 remaining_protected=334); resolver_source=cache shaeda4a3c18753802eea95f7c1e90b26f932a1d98ce7fa530335bee1e8997b87f4. Stopped before compile because apply_patch_sources compared moving Baka main HEAD4ca505a878d9a3d9584417ef6b7fa443f2e516d5 against pinned cac1e79355ef451539f5c5ba9dc2bda1c64069de.
- [x] Fix fetches/verifies exact pinned origin commit while separately requiring declared ref exists; retains original pins/ABI policy. Added offline advancing-branch/missing-pin/unpinned regression fixtures; BASELINE fail1 / MODIFIED pass0 / ROLLBACK fail1, restored byte-identical. Evidence: artifacts/test02-transaction/vendor-boot-profile/source-pin-fix/.
- [x] CI46100219788 exposed runner ShellCheck SC2015 on A&&B||C source-pin condition(exit123); rewrote as explicit if/then/fi without changing verification semantics. Full local suite rerun, including the advancing-branch pin regression.
- [x] Runner-compatible pin fix commit79a40b9 retained original source pins; ci-validate46100339988 success. Dispatched replacement build46100637013,target6.1.118,BORE=false,bootstrap=true(cache preferred); build result pending.

- [x] Production/offline literal evidence is in artifacts/test02-transaction/vendor-boot-profile/offline/:commands.json,stdout/stderr,build gates,recovered exports and banner. Native provider DIFF reconstruction matched all9 changed/new tables; baseline/rollback hashes still match. Earlier 181/48 blocker checklists are historical; provider coverage is now complete for the16 consumers.

- [x] Pre-cleanup image immutability guard detected a changed container and exited1 before cleanup. Re-decompression proved entire cpio byte-identical(SHA7b57faec6d860b3bd05073ad557937c031acf109d329c1dd77d8a178a51388b4);all480 extracted/archive module hashes match original. New vendor-boot-observations.tsv records both container hashes/sizes; provider evidence unaffected. Cleanup subsequently executed only after this check.


## test-03 — deterministic metadata and full Image banner (2026-11-28)
- Approved scope: only KBUILD metadata and host ktool banner validation; no kernel config/hook/module policy changes, no adb/fastboot. Preserve UAG/ZRAM/BBR/debug, SUSFS manual5/5, rfkill15 removal/334 retained and module signature settings.
- Export build-user@build-host, build version1 and LC_ALL=C UTC timestamp derived from kernel HEAD commit %ct in workflow source checkout and before the first make in build_oneplus.sh; compiler identification unchanged.
- ktool prints literal full banner, labels unfinished proc banner, rejects runner@runnervm, conflicting/truncated/dirty UTS, missing full banner and wrong expected source timestamp. Exact release gate remains6.1.118-android14-11-o-gac2e718ebee6.
- Local gates: Rust fmt/clippy(-D warnings)/12 tests/release, bash/sh syntax, ShellCheck0.11.0, actionlint1.7.12, YAML, all10 shell fixture suites and ROM3081 preflight PASS. Initial trailing whitespace diff-check failure corrected; full suite rerun.
- Transaction: baseline runner banner accepted(exit0), modified rejected(exit2), rollback restored source SHA256 and accepted(exit0). Native roles in artifacts/test03-transaction/{MODIFIED_FILE,DIFF_FILE,VERIFICATION.txt,ROLLBACK.sh}.
- Release acceptance pending live CI/build/offline: stock15615 missing0/changed0; ROM3081 missing_provider0/missing_symbol0/changed_crc0; full SELinux5/5; rfkill15/334; exact raw ARM64 Image/banner. test-01/test-02 stay unchanged.

- [x] Implementation commit4da7a7959040423d9045c64a7766a3ce9798622d pushed. ci-validate46109528913 SUCCESS (Rust cache restored/up-to-date); production46109616545 SUCCESS, single6.1.118 target,BORE=false,bootstrap=false,resolver_source=cache.
- [x] Actual production gates: stock15615 missing_stock0/changed_crc0/added29; ROM3081 imports missing_provider0/missing_symbol0/changed_crc0; SELinux manual5/5/all4 surfaces; rfkill15 removed/334 retained. Full literal log: artifacts/test03-transaction/build.log.
- [x] Offline ZIP/unzip/root structure/executable permissions/anykernel equality PASS; raw ARM64 Image 37075456 bytes SHAb1c7e70a68c2a39cd5c23b3625e4ceaf5cb0580adbe719410265b43b4afe0fec; exact release and source-commit timestamp PASS. IKCONFIG byte-identical to test-02. Actual Image exports recovered and all3081 ROM imports independently rechecked PASS;730 kernel-requirement subset checked separately (not a substitute for stock15615 runner gate).
- [x] Literal full banner: Linux version 6.1.118-android14-11-o-gac2e718ebee6 (build-user@build-host) (Ubuntu clang version 18.1.3 (1ubuntu1), Ubuntu LLD 18.1.3) #1 SMP PREEMPT Fri Mar 27 03:01:48 UTC 2026
- [x] ktool package-local published local-builds/test-03/ace3v-ak3-test-03.zip SHA256829dd62fe0211a5c3cfbdca8fa995d2bba11d5d1c25334b6be58a979cc047ffb; checksum/CHANGELOG/INDEX reopened. test-01 and test-02 original ZIP hashes still match. Final local gates rerun PASS; evidence artifacts/test03-transaction/final-local-gates.log.
- [x] Cleanup completed: root .tmp/ is empty, including user-authorized boot_early/dmesg_early.log deletion; generated Rust test temp removed. No adb/fastboot; no ignored binary was staged. Release ledger committed separately from the build implementation.

## test-04 — cellular regression audit / candidate (2026-11-28)

- Preserved all eight `.tmp/sim_baseline` inputs (SHA256 ledger in local
  `artifacts/test04-transaction/baseline-inputs.json`) and test-01..03 ZIPs.
  No adb/fastboot. No SELinux/audit, rfkill export-policy, signature, UTS,
  UAG/ZRAM/debug, AnyKernel core or kernel struct patches changed.
- Mandatory skill discovery: `autoskills` and `findskills` commands absent
  (exit127); loaded project/find-skills/systematic-debugging/verification skills
  and ran `npx skills find 'linux kernel'` successfully; no skills installed.
- Full reference clones: huangdihd/OnePlus_BakaSU_SUSFS main
  `4cdf2311bc02555da0898a7de187cd63e239ff12`; Bouteillepleine/OnePlus-BakaSu_NMS
  master `b33a6ce4b0eda13301b2f5ee499810fff719af04`; WildKernels/OnePlus_KernelSU_SUSFS
  main `34eae44087999a2d5d1371b3fb1551fad711d32b`. These are complete build/patch
  orchestration repos; actual common source `65c3035422d899d95bfde4e30dc426712ffe52f2`
  and modules `ce7f91fa81af835ce1b70abbd8aca4b876c924a3` were also fetched and checked.
  All three Ace3V manifests agree on those pins and Clang r487747c + thin LTO.
- Proven build defect: previous TOOLCHAIN_ID claimed clang-r547379, while the
  actual Image/config identified Ubuntu Clang18.1.3/pahole1.25. Now fetch and
  verify actual Android Clang17.0.2 commit `28b975ada54f8610ed531a6b57253aed10e7c87d`
  and pahole1.23 build-tools commit `d153b7ab4a4956198957e258d4f370e875c53059`
  from the same Codelinaro manifests. Verify origin, commit, clean tracked tree,
  binary version and hashes; reject arbitrary identity labels, cache exact pins,
  export LLVM/PATH/PAHOLE before *any* kernel make. Keep deterministic build
  identity/timestamp and truthful compiler banner. New stock baseline required
  for the new toolchain identity; never reuse a differently labelled baseline.
- Proven config gaps: test03 disables ADDRTYPE, IPv6 MASQUERADE, BPF stream parser,
  several IPSET matches and logging targets present in the supplied working
  config and reference network setup. OnePlus fragment restores these additive
  capabilities; generic `ktool verify-kconfig` now checks EVERY declared fragment,
  not only the hardcoded Golden Stack subset. Dropped ADDRTYPE/MASQUERADE/BPF
  fixtures fail. Keep BBR/CAKE/PIE/security_dmesg_restrict and PHY/IPC/namespaces
  unchanged: no causal evidence warrants changing their struct-sensitive ABI.
  The reference IPv6_NAT_FIX only spoofs config_data, not runtime NAT: deliberately
  NOT imported. `__ANDROID_COMMON_KERNEL__` has no conditional uses in this pinned
  common tree (only build.config.common sets it); align compile flag but do not
  claim it fixes a layout defect. Droidspaces task_struct/pid ghost patches,
  BBG and module blacklists were inspected, not copied without a proven need.
- Actual ROM cellular coverage: extracted 2,309 imports /43 ipam, rmnet, qmi, qrtr,
  OPlus network/connectivity ELFs; recorded SHA256/vermagic and independent actual
  providers. test03 recovered Image exports ALREADY pass all 2,309 (0 missing,
  0 changed CRC). This rules out missing/versioned imports in this supplied set,
  NOT every struct-layout or userspace handshake issue. Keep original 3,081 WLAN
  imports intact; enforce BOTH sets on actual build Module.symvers and preflight.
- Hook evidence: pinned BakaSU `kernel/feature/sucompat.c:402-409` marks nicmd's
  vendor init descendant to skip sucompat, consistent with the working log;
  SUSFS ioprio/getpriority filter checks caller uid>=10000 and normalized app ID,
  so UID1001/radio is not directly selected. No speculative cred/socket/netlink,
  binder, sk_buff or SELinux hook modifications.
- Evidence limits: working log `dmesg_data.txt:179` proves IPA registration after
  nicmd starts; source `vendor/qcom/opensource/dataipa/.../rmnet_ipa.c:2915`
  logs that in ADD_MUX_CHANNEL just BEFORE the IPA registration call (the message
  alone does not prove successful registration). Supplied failing radio log
  contains no nicmd/DSI initialization syscall failure. Thus the exact cause of
  0x1004 is NOT proven; toolchain/network fidelity changes form a controlled
  test-04 candidate, not a claim of runtime cellular repair. No device test run.
- Local gates: fmt/clippy(-D warnings)/12 Rust tests, Bash/POSIX syntax,
  ShellCheck0.11.0/actionlint1.7.12, all 11 fixture suites, YAML, WLAN and cellular
  evidence, diff --check PASS. Local real olddefconfig initially failed without
  the modules-tree symlink target, then lacked shared IP_SET prerequisites when
  tested alone; corrected the reference layout/merged shared+OnePlus fragments.
  These are local experiment setup errors, not production-source defects.
- Transaction: saved pristine tracked baseline archive before edits; native roles
  under local `artifacts/test04-transaction/`; baseline/modified/rollback execute
  the same network contract probe. Final remote/offline evidence follows below.

- Build attempt `46125670654` reached vmlinux link, then failed exit2:
  `BTF: .tmp_vmlinux.btf: pahole (pahole) is not available`.
  Root cause of this *build failure* (not cellular): common `Makefile:534`
  assigns `PAHOLE=pahole`, overriding the absolute environment variable; only
  the Clang directory had been prepended to PATH. Added pinned build-tools/bin
  to PATH plus fail-fast verification of the unqualified pahole command and
  regression assertions. Do not disable CONFIG_DEBUG_INFO_BTF as the log suggests.
  The first Android17 stock cache was saved, but generated pahole capability
  values must not be trusted from the broken PATH. Superseded its identity with
  `android-clang-r487747c-pahole-1.23-v2`, requiring a fresh unpatched baseline.
  Added generated-config checks (Clang/assembler/LLD170002 and pahole123) before
  stock compilation and before production compilation, with negative fixtures.
  No readonly capability symbol is forced via a config fragment.

- Build attempt `46128727868`: Android17 full Image banner/Kconfig PASS, but
  strict CRC gate correctly rejected 42 changed CRCs /0 missing of15,615 stock
  symbols. Direct source evidence: include/linux/skmsg.h:88-90 conditionally
  inserts `struct strparser strp` into `struct sk_psock`; enabling the reference
  BPF_STREAM_PARSER option propagates different types through exported BPF/ESP
  functions (e.g. bpf_prog_create cb0e11aa->aa8469ee, sk_psock_init
  c72a86a6->28198a5f). Reverted ONLY this unsafe config candidate to explicit n,
  preserving stock layout; added negative regression for accidental reenable.
  This experiment demonstrates why reference config copying is not proof of KMI
  compatibility. Neither failed candidate was packaged or published as test-04.

### test-04 final offline release record

- Code commit: a05b47636c36391ce051f4a50c6ed03f155fd5d1 (includes toolchain
  corrections388c1c7/07c58a2 and initial networking/cellular contracts e369607).
- Green CI: https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46131609839
- Green production build: https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46131682044
  Single Ace3V target, BORE=false, verified Android17/pahole1.23 identity-v2;
  resolver_source=cache using the fresh matching baseline from attempt2.
- Exported via real ktool package-local:
  local-builds/test-04/ace3v-ak3-test-04.zip
  SHA256 c79fad41fff32045c85e892ab875cbc483fc6f2e8b9e30f681863a1ddf342d2c
  and .sha256, detailed CHANGELOG.md, appended local-builds/INDEX.md.
- Actual Image: raw ARM64 little-endian4K pages,38,013,440 bytes;
  SHA256 42ccaa4cf72078e25de010860231a69a22d579d88acf5458f8a133b99771e509.
  Full banner (verbatim):

```
Linux version 6.1.118-android14-11-o-gac2e718ebee6 (build-user@build-host) (Android (10087095, +pgo, +bolt, +lto, -mlgo, based on r487747c) clang version 17.0.2 (https://android.googlesource.com/toolchain/llvm-project d9f89f4d16663d5012e5c09495f3b30ece3d2362), LLD 17.0.2) #1 SMP PREEMPT Fri Mar 27 03:01:48 UTC 2026
```

- ktool inspect-image/full banner/release/source timestamp PASS; generated
  compiler capability check PASS; embedded IKCONFIG exactly equals runner.config;
  ktool verify-kconfig PASS. Kconfig diff vs test03 contains only compiler/pahole
  capabilities and the declared networking additions. BPF_STREAM_PARSER stays n;
  UAG/ZRAM/BBR, PHY/IPC/namespaces, debug/security/signature flags unchanged.
- Actual full stock gate:15,615 reference symbols,0 missing_stock,0 changed_crc,
 29 non-reference exports. Original WLAN3,081 plus cellular2,309 imports each have
  missing_provider=0 missing_symbol=0 changed_crc=0. All repeated offline from
  downloaded Module.symvers; actual Image recovered15,285 vmlinux exports equal
  ALL vmlinux entries in built Module.symvers (730 independent anchors,0 missing,
 0 changed). CRC equality is not a runtime data/call handshake test.
- Actual build log: SELinux manual5/5 /attr-current,context,access,status PASS;
  rfkill protected15 removed /334 retained. Frozen integration step, SELinux
  gate/source policy and both anykernel.sh files byte-identical to baseline.
- unzip-tq, root META-INF update-binary/updater-script, executable ak3-core,
  magiskboot,busybox, anykernel.sh,Image, no .git/traversal PASS. sha256sum-c PASS.
- Final local fmt/clippy(-D warnings)/12 Rust tests,all11 fixture suites,
  Bash/POSIX syntax,ShellCheck0.11.0,actionlint1.7.12,YAML,diff--check PASS.
- Watch CLI suffered one API TCP timeout (exit1), not a build failure; resumed
  watch on the SAME run, which completed success. No redundant rebuild dispatched.
- Removed .tmp/ref-kernels and task-owned lint/discovery caches. Preserved every
  sim_baseline input and test01..03 ZIP hash; retained supplied sim_debug inputs.
  No adb/fastboot; no binary/module/toolchain/ZIP tracked or force-added.
- Root-cause boundary: observed wrong toolchain identity/network capability gaps
  are corrected, but the exact nicmd/DSI0x1004 cause is NOT proven by supplied
  logs. test03 already passed all2,309 cellular imports. test04 is an offline-
  verified experimental candidate for a user runtime trial, not a certified fix
  for calls/data. No speculative SELinux,UID-filter,task/cred or sk_buff patches.
- Native transaction roles remain local under artifacts/test04-transaction/:
  MODIFIED_FILE (tar),DIFF_FILE,VERIFICATION.txt,ROLLBACK.sh. The same network
  contract probe observes baseline FAIL(exit1),modified PASS(exit0),rollback
  FAIL(exit1); restored source bytes/hashes match pristine baseline.


## test-05 cellular diagnosis (in progress)
Read-only ADB confirms test04 actual /proc/version; uname is SUSFS-spoofed.
Working baseline loads TIPC, test04 does not. NICM actually calls AF_TIPC=30; all
four TIPC exports are blocked by the rfkill-only protected-export policy despite
matching CRCs. All three reference workflows remove the entire protected list.
Candidate instead permits exactly four verified TIPC exports and keeps other330
protected rows plus signature/KMI checks. Cellular profile expanded2642/46, WLAN
3081/16 unchanged. See docs/test05-cellular-audit.md and exact config-difference TSV.
No claim of repaired on-device calls yet; no ADB writes. KPROBES baseline/test04
are y; user requirement n awaits explicit clarification, no config changed.
Local Rust12 tests, ShellCheck/actionlint/YAML and all11 shellfixtures PASS.

Code commit9372f43b1cb77b2a44c911e3858535ef4d55a35b pushed; ci-validate46136986381
PASS100% (https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46136986381).
Requested KPROBES=n on actual test04 config was tested through real ktool and
rejected exit2: protected flag disabled/missing: CONFIG_KPROBES. Both supplied
working and actual test04 use y. No gate/config weakened; explicit user decision
pending before dispatch/build/package test05. No test05 ZIP or runtime repair
claimed. Reference clones removed; sim_baseline and test01..04 hashes preserved.


## test-05 approved build and offline release completed (2026-11-28 UTC)
- User resolved KPROBES decision: keep CONFIG_KPROBES=y, matching supplied working
  baseline and test04. No config changes and no gate weakened.
- Built exact HEAD f26f3f41e252406cd450d091fb559b1206d78645 (TIPC4 policy9372f43).
- ci-validate: https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46137121691 PASS.
- build-oneplus: https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46146512176 PASS.
  One selected6.1.118 target; BORE=false; unrelated matrix target build steps skipped.
- Local fmt/clippy/12 Rust tests, Shell/YAML and11 fixture suites PASS; prior
  ShellCheck/actionlint on unchanged HEAD PASS (local-gates.log).
- Actual downloaded ZIP: SHA256 77c823cffaec54f47da3a18240ac2c7a2fc2376660122d204bf53679da62f0ef.
- Published local-builds/test-05/ace3v-ak3-test-05.zip + .sha256 + CHANGELOG.md;
  local-builds/INDEX.md appended through real ktool package-local. sha256sum-c PASS.
- file Image: Linux kernel ARM64 boot executable Image, little-endian,4K pages;
  raw38,013,440 bytes. Full banner:

```
Linux version 6.1.118-android14-11-o-gac2e718ebee6 (build-user@build-host) (Android (10087095, +pgo, +bolt, +lto, -mlgo, based on r487747c) clang version 17.0.2 (https://android.googlesource.com/toolchain/llvm-project d9f89f4d16663d5012e5c09495f3b30ece3d2362), LLD 17.0.2) #1 SMP PREEMPT Fri Mar 27 03:01:48 UTC 2026
```

- Embedded config equals runner kernel.config AND test04 config byte-for-byte;
  CONFIG_KPROBES=y and ktool verify-kconfig PASS.
- Stock15,615 missing_stock=0 changed_crc=0; WLAN3,081/16 and cellular2,642/46
  missing_provider=0 missing_symbol=0 changed_crc=0. Repeated against recovered
  actual Image exports, all15,285 vmlinux exports equal built Module.symvers.
- Actual build log: SUSFS manual SELinux5/5 PASS; rfkill15/TIPC4 protected
  exceptions applied;330 other protected exports retained. AK3 script unchanged.
- unzip-tq, required root entries, executable tools and SHA256 PASS. No ADB or
  fastboot during this build/package turn. Runtime4G/calls still await user trial.
- All preexisting test01..04/baseline hashes preserved; own temporary reference
  clones absent. .tmp/sim_baseline and .tmp/sim_debug retained as instructed.
- Four native transaction roles reopened under artifacts/test05-transaction.
  Same TIPC contract probe BASELINE exit1 / MODIFIED exit0 / ROLLBACK exit1;
  original hashes restored; diff reconstructs changed policy. git status clean.
## Overnight research completed on isolated branch
Research based f26f3f4 on research/stealth-overnight; see docs/overnight-research/FINAL_MORNING_REPORT.md and PROGRESS.md (Phase1..5 DONE; ALL_PHASES_COMPLETE). Pristine protected-export baseline gate + negative fixtures only; no kernel/config/AK3/source-pin changes. Rust12/12,ShellCheck/actionlint,YAML,11shellfixturesPASS. Rechecked real test05 stock15615/WLAN3081/consumer2642(46):0missing/CRCdrift; protected330 input byte-identical. Garuda6 mapping and PJF110 L1 restoration remain unproven, no bypass success claimed.18 clones cleaned; original30 local-build/baseline file hashes preserved; no device commands or production workflows. Main5d66260 unchanged; local research branch only.

## 2026-11-29 — Multi-GKI architecture (`feat/multi-gki-architecture`)

- Base `eeab3cdb1025b84ec7dce5270cf584ec14ea1b12`; test-05 ZIP SHA256
  `77c823cffaec54f47da3a18240ac2c7a2fc2376660122d204bf53679da62f0ef` unchanged.
- Added isolated JSON/YAML profiles: Ace3V reference + Google AOSP KMI12/5.10,
  13/5.15,14/6.1,15/6.6. Actual superproject/compiler/build-tool pins recorded;
  pahole binaries report1.19/1.23/1.23/1.25 respectively.
- Added shared profile/schema/config/ABI/evidence/release gates, immutable source
  setup, AOSP-only BakaSU/SUSFS integration, real QEMU-before-package CI jobs,
  static ARM64 initramfs and host boot-v3/v4 raw/gzip/lz4 inspection. Native AK3
  owns repacking/compression; neither anykernel.sh changed.
- OnePlus workflow original steps/order unchanged; only additive profile input
  validation and hash-bound release evidence. SELinux5/5, rfkill15, TIPC4,
  baseline_protected and330 retained; no kernel compile commands changed.
- Local: Rust fmt/clippy/test12/12, shell syntax/ShellCheck, actionlint, YAML,
  all12 shell suites including17 multi-GKI tests PASS. Header fixtures cover
  6 vendors ×2 headers ×4 compression encodings ×2 ramdisk states; separate
  packager fixtures use v3/v4 raw/gzip/lz4. Fixtures do not prove actual boot.
- Real test-05 recheck: full stock15,615 zero drift; WLAN3,081 and cellular2,642
  imports missing_provider=0/missing_symbol=0/changed_crc=0. Raw Image built-in
  stock subset15,256 also passes independently. Remaining359 stock exports are
  in-tree module exports, not missing built-in exports; full-table gate retained.
- Release fails closed without five real gates and enrolled baseline; Stable
  additionally requires pinned runtime evidence for exact Image. AOSP templates
  intentionally not build-ready: enroll matching Google symvers/config and
  qualify branch-specific patch pins first. No build/QEMU success is claimed.
- No device commands, workflow dispatch, push, force-push, Git history rewrite,
  or changes to local-builds/test-01..05/.tmp/sim_baseline/.tmp/sim_debug.
- Architecture/roadmap: `docs/multi-gki-architecture.md`; detailed command/exit
  evidence: `artifacts/multi-gki/`; four existing transaction roles extended
  under `artifacts/test05-transaction/` with previous roles snapshotted.
- Final evidence reopened: all28 modified/new source files match the archived
  transaction; diff reconstruction and executable rollback verified on a separate
  copy (probe BASELINE1 → MODIFIED0 → ROLLBACK1). No missing evidence promoted to
  Stable. Task-owned `.tmp/multi-gki/` and empty fixture dirs cleaned; supplied
  `.tmp/sim_baseline/` and `.tmp/sim_debug/` retained unchanged. Changes remain
  local on feature branch for review (no commit/push requested).
## Multi-GKI rollout Phase A
Merged research host baseline_protected gate while preserving both progress histories.
Owner now confirms test05 runtime 4G/voice/Wi-Fi. Stable release restricted to PJF110.
No C/Kconfig/AnyKernel changes; exact test05 ZIP SHA256 preserved.
Phase A local verification: Rust fmt/clippy/tests12 PASS, ShellCheck/actionlint/YAML,
11 shell suites PASS; exact ZIP/in-Image ABI+ROM imports rechecked PASS. Host-only
research diff inspected. Invocation error (Kconfig positional args) corrected to
--config/--branch; literal failure/success logs retained in artifacts/multi-gki-rollout.

## Multi-GKI rollout Phase B
Phase A stable main cd676aa/tag v1.0.0-ace3v-6.1.118 published; CI46216622147 PASS.
Feature synchronized by merge (progress-only conflict retained both histories).
Six profile schema/workflow choices; real Google6.12/6.18 source/toolchain pins.
6.18 blocked: no matching SUSFS branch, legacy pahole path absent. No fake SHA.
Google STG explicit CRC enrollment + pristine-config enrollment workflow added.
Stable restricted to unchanged owner-accepted Ace3V test05; AOSP never stable.
Enrollment dispatch discovered GitHub requires workflow identity on default branch
(HTTP404 for feature-only new workflow). Corrected by adding optional isolated
Google-config enrollment job to existing build-gki workflow on feature; no main
workflow edits or weakened candidate readiness. Failure log retained.
Phase C exact-source Google ABI references successfully enrolled: 5.10 XML7298,
5.15 XML8714,6.1 STG8912,6.6 STG9593,6.12 STG10719,6.18 STG10029 exports.
All five supported SUSFS patch dry-runs now PASS on complete exact-SHA target
files (HTTP429 partial input errors corrected; not misreported as patch rejects).
Pristine6.1 config Actions enrollment underway, with no candidate accepted yet.
Qualification optimization: exact config/hash/KMI checks now shared by the
precompile and final evidence gates. Fail immediately on dropped olddefconfig
flags or baseline mismatch instead of wasting compilation time; all existing
Rust Golden Stack and final release gates remain intact. Oplus builder unchanged.
Pristine make gki_defconfig is a source-generated reference recipe, not a claim
that it is a downloaded production Google .config. Conflicting LTO remains FAIL.
Real6.1 build46217722232 failed in fs/susfs.c:78,155 (undeclared SUSFS_LOGI_RL
with Golden Stack logging disabled). Checked pinned and latest6.1 SUSFS upstream:
both lack disabled _RL macro fallbacks. Added host-only pre-integration rejection
and negative fixture; no C rewrite or enabling logs, preserving strict contract.
No ABI/QEMU/AK3 success claimed for this failed candidate.

## Multi-GKI rollout qualification dispositions (Phase C complete)
Priority6.1->6.6->6.12->5.15->5.10->6.18 followed. Exact Google CRC references
7298/8714/8912/9593/10719/10029 enrolled with immutable provenance.
6.1 real build46217722232 failed fs/susfs.c missing SUSFS_LOGI_RL with logging off;
6.6 build46219032542 rejected same unsupported source before compilation.
6.12/5.15/5.10 exact upstream fs/susfs.c independently rejected same macro defect;
readiness runs46219595504/46219680910/46219740678 FAIL closed after BLOCKED records.
6.18 run46219795653 rejected missing matching SUSFS branch and legacy pahole path.
No AOSP CRC0/QEMU PASS/artifact invented; null means not measured. All six BLOCKED.
No C/config/AK3/rfkill/TIPC changes to Ace3V. Final local Rust12, multiGKI23,
12 shell suites, ShellCheck/actionlint/YAML/syntax/diff PASS. Direct preserved
ZIP/embedded Image config/stock15615/WLAN3081/cellular2642(46) rechecks PASS,
0 missing/CRCdrift,330 protected,SELinux5/5. Stable main/tag unchanged cd676aa.
Phase D final: source CI46219994134(eec4ca5) PASS. Main stable cd676aa and tag
unchanged; GitHub Release asset digest equals preserved ZIP77c823...f0ef.
No AOSP qualified, so conditional PR/merge not attempted. Six root-cause/CI
records published in docs/multi-gki-rollout/QUALIFICATION_RESULTS.json and report.
Temporary files removed except required sim_baseline/sim_debug; local-builds
hashes unchanged. Four-role copy/patch/rollback probe recorded and reopened.

## SUSFS no-log fallback retry (from 1056e4b)
- Audited all five pinned SUSFS fs/susfs.c: enabled LOGI/LOGE/LOGI_RL/LOGE_RL but only two empty disabled definitions; unguarded LOGI_RL calls at lines 78/155.
- AOSP integration now repairs only copied fs/susfs.c with signature-matched do {} while (0) fallbacks; upstream cache, enabled code and Oplus remain untouched. Unknown disabled behavior/signature rejects rather than replacing code.
- Regression: all four macros off/on, no evaluation of disabled arguments, statement/else safety, missing/signature/unknown-contract rejection, idempotence. Five actual pinned macro blocks compile with -Wall -Wextra -Wunused -Werror.
- No logs enabled, no KMI gate relaxed. Five profiles source-ready only; actual ABI/QEMU/AK3 evidence pending. 6.18 unchanged BLOCKED.

## SUSFS no-log retry — results
- Macro fallback fix95ec5d9 CI46221600274 PASS. Full local gate suite PASS.
- Independent pristine Google configs enrolled without candidate inputs; original Google CRC baselines unchanged.
- android14-6.1: BLOCKED run=46221628477; ABI/QEMU/package not passed; see docs/multi-gki-rollout/FINAL_RELEASE_REPORT.md for literal failure.
- android15-6.6: BLOCKED run=46221954617; ABI/QEMU/package not passed; see docs/multi-gki-rollout/FINAL_RELEASE_REPORT.md for literal failure.
- android16-6.12: BLOCKED run=46222578603; ABI/QEMU/package not passed; see docs/multi-gki-rollout/FINAL_RELEASE_REPORT.md for literal failure.
- android13-5.15: BLOCKED run=46223546882; ABI/QEMU/package not passed; see docs/multi-gki-rollout/FINAL_RELEASE_REPORT.md for literal failure.
- android12-5.10: BLOCKED run=46224064057; ABI/QEMU/package not passed; see docs/multi-gki-rollout/FINAL_RELEASE_REPORT.md for literal failure.
- Ace3V unchanged: stock15615/WLAN3081/radio2642 missing_provider=0 missing_symbol=0 changed_crc=0; SELinux5/5 protected330/rfkill15/TIPC4; ZIP77c823cf…f0ef. main/tag unchanged.

## AOSP LTO synchronization retry from ebd3b85 (2026-11-29)
- Scope: feature branch only; main/tag/Ace test01..05/sim baselines immutable.
- Root cause: flat gki_defconfig is not an explicit AOSP lto=thin build-mode recipe. Legacy 5.10 additionally needs LLVM_IAS=1 and CROSS_COMPILE=aarch64-linux-gnu- for ARM64 capability probes; without target, KASAN_HW_TAGS=n and HAS_LTO_CLANG=n. Forcing the LTO choice alone was experimentally insufficient.
- Shared AOSP-only normalizer applies thin to pristine enrollment and candidate, with post-olddefconfig checks. All LTO_* and struct/KMI baseline equality remain strict, including BPF_STREAM_PARSER.
- Exact-source pristine ThinLTO enrollment PASS: 6.1=46227799683;6.6=46227802471;6.12=46227804782;5.15=46227806978;5.10=46227504944. Google CRC baseline tables unchanged.
- Real candidate qualification order honored: 46228739098 ->46230427626 ->46232244117 ->46234878550 ->46236819169; all terminal failure, with new blockers rather than LTO errors.
- Observed Google ABI: 6.1 8912/0/0;6.6 9593/0/0;5.15 8714/0/0 (reference/missing/CRC). QEMU reaches init and powers off but SUSFS no-log init is not demonstrated, so release remains BLOCKED. 6.12 ABI:10719 refs,20 missing,10699 changed CRC; no QEMU. 5.10 post-olddefconfig ThinLTO PASS, precompile PAHOLE_VERSION field gate fails (legacy source has no field); ABI/QEMU not measured.
- Local Rust12, multi-GKI29,12 shell suites, ShellCheck0.11.0,actionlint1.7.12,YAML,syntax,diff check PASS (artifacts/lto-qualification-retry/local-gates.log).
- Ace actual offline regression rerun PASS: stock15615,WLAN3081,cellular2642/46 all0 missing/CRC; protected330/rfkill15/TIPC4/SELinux5/5;55 preserved hashes verified.
- Reports/final feature CI/four-role transaction: IN_PROGRESS. No AOSP ci-verified ZIP issued.
- Terminal LTO retry checkpoint: all5 LTO postconditions observed PASS; all5 candidate runs terminal with new gate blockers. FINAL_RELEASE_REPORT.md and QUALIFICATION_RESULTS.json now contain actual7-target matrix/full observed banners/counters; no ci-verified package produced.5.15 offline Image inspector additionally rejects a legacy `Linux version %s` placeholder, recorded without bypass.
- Final local gates rerun PASS (Rust12/multi-GKI29/12 shell suites,ShellCheck/actionlint/YAML/syntax/diff). Code CI1f45f96 run46237481512 PASS. Report-commit CI/cleanup/clean-status evidence is extended in artifacts/lto-qualification-retry/final-ci.json and VERIFICATION.txt.
- Native roles reused: BASELINE exit1 `LTO_REPLAY: FAIL (shared normalizer absent)`; MODIFIED exit0 `LTO_REPLAY: PASS (baseline=candidate=thin; LTO/BPF mutations rejected; LLVM_IAS=1; arm64 target)`; ROLLBACK exit1 matching pristine baseline, restored hashes/modes equal. Copies only; feature workspace stays changed. Prior roles preserved.
- Remote main cd676aa and annotated tag e02fe2a1 unchanged;55/55 protected-file hashes preserved; no OnePlus workflow/build/config/AnyKernel diff and all6 official CRC tables unchanged.
- LTO_FIX_COMPLETE; ORDERED_QUALIFICATION_ATTEMPTS_COMPLETE_WITH_BLOCKERS; AOSP_CI_VERIFIED_PENDING. Follow-ups: genuine no-log SUSFS runtime verifier, legacy5.15 banner fixture,6.12 pristine ABI isolation,5.10 host-pahole evidence schema. No gate lowered.

## Runtime qualification unlock — 3e952c9 baseline
- b481618: active read-only SUSFS reboot UAPI (3 queries, sentinel errors, exact v2.4.0/GKI/features), missing-SUSFS negative tests, exact legacy %s template handling.
- 4788081: native 5.10 Kconfig capability; actual pahole ELF SHA256/version captured precompile and hash-bound at release; modern PAHOLE_VERSION gates unchanged.
- Local gates PASS: 13 Rust + 32 multi-GKI + 12 shell suites, ShellCheck/actionlint/YAML/syntax/diff.
- 6.1 real run 46240052661 in progress; 6.6/5.15 dispatch only after prior run success.
- 6.12 diagnostic: scalar-only LZ4 replay reproduces Google dwarf CRC 7aa9b8bf and old candidate genksyms c7c1107a. Exact SHA native gki_defconfig requests GENDWARFKSYMS/RUST, incompatible with forced ThinLTO. Bounded native recipe prototype is isolated on a copy, not yet applied to branch.

- 6.1 run46240052661 PASS all five gates and offline replay; ZIP ba7c264374db8e21f3b702c4be6eb2d3034e740010057e961d68d2316117931f.
- 6.6 run46242211904 attempt1 failed before compile: APT EC2 HTTP mirrors returned503/connection failures (exit100). Attempt2 retry pending. Canonical Ubuntu HTTPS mirror lists/retries added only to AOSP host dependency provisioning; all signed packages and verification gates remain mandatory.

- 6.6 retry46242211904 attempt2 still failed signed Ubuntu HTTP downloads before compile. New139349e run46244231777 hung24min at HTTPS APT (EAGAIN/select plus per-package timeouts); canceled only the stalled infrastructure run to retain logs. Switch AOSP-only provisioning to Ubuntu Azure HTTPS mirror, IPv4, bounded signed index/install deadlines; fail on stale metadata/update errors. Kernel/toolchain/ABI gates unchanged.

- 6.6 run46246285921 actual kernel build/Google ABI9593 refs0/0 PASS. QEMU initramfs compile failed missing bits/wordsize.h because --no-install-recommends no longer pulled cross libc headers. Add explicit libc6-dev-arm64-cross to QEMU dependencies and fixture assertion; no Image/probe/gate bypass.

- 6.6 run46248758390 again built Image/Google9593refs0/0, compiled initramfs, then QEMU host exited1: missing efi-virtio.rom (no kernel boot occurred). Add explicit ipxe-qemu, retaining unchanged QEMU invocation/probe and no optional dependency assumptions under no-install-recommends.

- Wave1 complete:6.1 run46240052661 and6.6 run46250740850 build/ABI/QEMU-active-SUSFS/AK3 + offline replay PASS;5.15 run46252470668 terminalSUCCESS (offline replay executing). Wave2: reopen5.10 for a real build with mandatory pinned host-pahole capability evidence (not a synthetic PAHOLE_VERSION). No stable promotion.

- Wave2 complete:5.10 real run46254097910 terminalSUCCESS incl mandatory pinned host-pahole evidence, all gates/AK3; offline replay executing. Wave3: apply bounded android16-6.12 native lto=none/gendwarfksyms + exact-superproject Rust1.82.0.p2/bindgen, KBUILD_GENDWARFKSYMS_STABLE=1, __ANDROID_COMMON_KERNEL__. Independent pristine enrollment required before candidate. Scalar replay proved both native/old CRCs without kernel structs; no Google CRC bytes changed. Four older AOSP remain strict ThinLTO; Oplus/6.18 unchanged. Native mode has strict LTO/CRC/Rust/struct equality and negative fixtures, not a skip.

- Native6.12 pristine run46256341647 failed closed: RUST was dropped despite pinned Rust1.82.0-dev/LLVM19.0.1. Exact Makefile:524 assigns BINDGEN=bindgen (overrides environment BINDGEN), while clang-tools/bin was absent from PATH. Add pinned bindgen directory, a real GNU make regression reproducing environment override, native rustavailable precheck and bounded failed-pristine diagnostics. Also mirror upstream kernel_env.bzl:352 RUSTC_FORCE_RUSTC_VERSION=rustc-android for stable Rust symbol names. No synthetic Rust flag or CRC acceptance.

- Independent pristine enrollment46257523067 PASS on untouched source5a9b268f: native Rust available, RUST=y/RUSTC_VERSION108200/LLVM190001, GENDWARFKSYMS=y, LTO_NONE=y, Rust binder=m, ASHMEM/WRAPFD=y, stable upstream environment. Commit only new pristine stock.config485c4d05399b65e9ad24e183334bd37306542e4e3cbb7b99ee02dd5f74faa17f before pinning immutable config URL; Google stock.symvers unchanged. Not yet full ABI qualification.

- Native6.12 pristine config immutable URL pinned tobed6b62e4d17a9dfea4e1e37fd575f6ba71d3fc9; reopen qualification with strict native CRC/Rust equality. Candidate build still must prove10719 official Google CRC refs0/0, active SUSFS QEMU and AK3.

## Runtime unlock final outcomes
- Wave1 DONE:6.1/46240052661,6.6/46250740850,5.15/46252470668 all real ci-verified; Wave2 DONE:5.10/46254097910 ci-verified with native host pahole proof. Wave3 DONE:6.12/46258512776 ci-verified10719refs0/0 (formerly20/10699); exact native Rust/DWARF recipe, independent pristine enrollment46257523067.6.18 stays byte-identical BLOCKED.
- Every downloaded Image/ZIP re-audited offline: full truthful banner/exact release/timestamp, Kconfig/Google CRC, fresh QEMU init+active SUSFSv2.4.0/GKI/features/status0, clean poweroff, AK3 unzip/hash. No ENABLE_LOG workaround; no Google CRC edits.
- Final local gates:13Rust/34multi-GKI/12shell suites,fmt/clippy-Dwarnings/ShellCheck/actionlint/YAML/syntax/diff PASS. Ace full offline recheck ACE_REGRESSION_PASS:15615stock+3081WLAN+2642consumer/46,protected330,SELinux5/5,rfkill15/TIPC4. main/tag and64 preserved hashes PASS locally+remote.
- Updated FINAL_RELEASE_REPORT.md and QUALIFICATION_RESULTS.json. Native roles extended on the same4 absolute paths: baseline3e952c9; BASELINE1/MODIFIED0/ROLLBACK1 against identical passive+actual-UAPI inputs; restored hash/mode equality required. Bounded task scratch cleanup and final feature-docs CI evidence recorded in ignored checkpoint/verification ledger after execution.
- RUNTIME_UNLOCK_COMPLETE:5AOSP_CI_VERIFIED;6.18_BLOCKED_UNCHANGED;ACE_STABLE_PRESERVED.


## Transparent Ace 3V namespace isolation — 2026-11-30
- Separate userspace-only profile, fail-closed launcher, standard SELinux product
  fragment, close-fds helper and read-only namespace/smaps verifier implemented.
- Rust13 + Python69 + shell13 suites and all CI-equivalent lint gates LOCAL PASS;
  real host namespaces and CIL positive/negative compiler tests PASS. CI pending.
- Golden test05 rechecked: 15615/3081/2642 ABI 0/0; protected baseline replay
  330/rfkill15/TIPC4; manual SELinux5/5 fixtures + historical evidence preserved.
- Deployment BLOCKED: embedded PID_NS=n, full product policy/UID/tool enrollment
  and Android AVC/runtime unverified. No kernel/config changes or Android ELF
  execution claims. Original main/tag/feature refs and 67 file hashes unchanged.
- Verification logs: artifacts/namespace-isolation; four native transaction roles
  reused in artifacts/lane1-transaction; baseline0/modified1/rollback0 observed.

- CI 46349036038 recorded FAIL: sudo smoke with capless UID0 hit owner-only
  runner workspace EACCES. Corrected to explicit checkout owner UID/GID after
  sudo, with groups/capabilities dropped and actual UID assertion; gate unchanged.

- Namespace CI validation46349243251 PASS on 9cfbbe6714298eca83de5db307a9586a08351c23; actual sudo namespace smoke included. Userspace implementation verified on host/CI; Android deployment still BLOCKED by PID_NS=n and product/runtime prerequisites.

## PID_NS kernel experiment
- Separate namespace-enabled Oplus profile and isolated workflow added; only
  CONFIG_PID_NS n->y is allowed relative to pinned golden config. USER_NS=n.
- Golden main/tag/feature refs and 67-file ledger retained; no protected source,
  profile, installer or bundle edits. First fixture prerequisite omission was
  corrected; no ABI/config/guard gate weakened. Build and CI results pending.
- Local gates PASS after the prerequisite fixture correction: Rust13, Python75,
  shell13, syntax/ShellCheck/actionlint/YAML. Validation46350270577 PASS on999e496.
- Actual kernel run46350342509 dispatched through registered build-oneplus with
  namespace_experiment=true; default golden build not run or modified by routing.

- PID_NS kernel Build46350342509 PASS; sourcec96648a. Actual before/after olddef
  delta onlyPID_NS n->y, USER_NS=n; 15615/3081/2642 ABI0/0, protected330,
  rfkill15/TIPC4, SELinux5/5. ZIP 4424f87df5b2531b0631f20c19b034909fa39e484cef9c6dd9063217cc1b00cd.
- Independent offline replay PASS; actual Image export recovery checked against
  built table. Local Rust13/Python76/shell13 + lints PASS. Product/phone runtime
  remains UNVERIFIED; experiment evidence no longer labels boot_smoke PASS.
- Four native roles reused/archived: config BASELINE1/MODIFIED0/ROLLBACK1,
  restored hash/patch reconstruction PASS. Protected67 refs/files preserved.

- Validation [Run46353335347](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46353335347) PASS on `4c5a3cf2f559204b2119792b9c9b5c0d6b0e6da3` with full final source tests (Rust13/Python76/shell13 and all lint gates). Kernel payload remains the independently rechecked Run46350342509 binary. No release or phone runtime claim.

## Experimental installer KMI-prefix compatibility — 2026-11-30
- Base252840ef on exp/ace3v-tool-cloak-v1; experimental renderer only changes
  exact suffix matching to 6.1.118-android14-11-o-* and recognizes PJF110/OP5958L1.
  Latest explicit user request overrides skill exact-installer rule only here.
- Positive stock/custom/spoof suffix + model/codename aliases PASS; negative
  Samsung five properties, device/property failures, wrong KMI/sublevel/Android/
  Oplus generation and 16K/64K abort before mocked AK3 core/flash.
- Same native four roles reused with prior config transaction archived: spoof
  BASELINE exit1 / MODIFIED exit0 / ROLLBACK exit1; restored hash and diff PASS.
- Repacked qualified Run46350342509 Image, no kernel/config/source change.
  Only anykernel.sh differs; all 28 other ZIP members remain byte-identical.
- New ZIP SHA256: 5e854d4108baa6b4182e4370277af0008918cab263d3fe11f319d7effc217f65.
- Re-executed required offline gates PASS: exact Image UTS/ARM64/4K,
  stock15615/WLAN3081/cellular2642 ABI0/0, protected330, SELinux5/5, rfkill15/TIPC4.
  Runtime/phone boot UNVERIFIED; no release promotion. Full local/CI running.

- Installer update local gates PASS: Rust13/Python77/shell13, fmt/clippy/test --locked, ShellCheck/actionlint/YAML, namespace real smoke and all fixtures; generated installer syntax PASS; ShellCheck PASS with SC2034 excluded for five native AK3 variables consumed by sourced core (same warnings on baseline). Protected67 files/refs rechecked unchanged. CI validation pending.

- Installer qualification DONE: [Run46355123032](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46355123032) PASS on `d05fae6ee3e595de41f828bfd17eb666eee87880`; all validation steps including real sudo namespace smoke PASS. No kernel rebuild: exact Run46350342509 Image retained. Installer-only KMI compatibility update complete; phone runtime remains UNVERIFIED; CHƯA RELEASE.

## Deep research — transparent observability / namespace containment (2026-11-30)
- Base b5dc6d191bebc4603fc9d76f8192baeafa9a7516; docs-only on exp/ace3v-tool-cloak-v1.
- Wrote DEEP_RESEARCH_STEALTH_ARCHITECTURE.md with pinned OnePlus/AOSP/API
  evidence, comparisons for all four tools, three rollout groups and explicit
  boundaries: no stealth/key-extraction workflow, no smaps/audit manipulation.
- Loaded bakasu-gki-kernel, find-skills, deep-research, pi-web-search and
  verification-before-completion instructions. autoskills/findskills commands
  absent (exit127); Gemini backend lacks key and Pi search tools not exposed.
  Used direct primary-source fetches/GitHub API instead. Google redirects and
  DuckDuckGo captcha recorded, not counted as successful search results.
- Telegram MCP read-only: 14 requested keyword searches in Nord4/Ace3V group,
  four additional policy/lifecycle searches, Saved Messages PJF110 query.
  Relevant message IDs cited with minimal excerpts; raw personal data not committed.
- Key limits: ancestors see child PID namespaces; netns does not capture host
  traffic; memfd is observable; HWBP resource counts and ColorOS policy remain
  unmeasured. Existing sandbox intentionally denies ptrace/NET_RAW/NET_ADMIN.
- Boot stability reported by user in attachment, not independently observed;
  no new phone/radio/AVC proof, kernel build or CI claim in this research session.
- Fresh checks PASS: namespace/isolation suite (10+8 Python tests plus real host
  namespace smoke/CIL controls), report integrity/source provenance, protected68
  hashes and main/tag/feature refs. Existing four role files reopened; same mock
  installer BASELINE exit1 / MODIFIED exit0 / ROLLBACK exit1; restored hash matches.
- No code/profile/policy/installer/kernel ZIP edits; no push, release, new tag,
  main merge or device commands. Research evidence in artifacts/cloak-deep-research/.
