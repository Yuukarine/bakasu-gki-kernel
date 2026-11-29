# BakaSU GKI 2.0 / OGKI

A two-branch build skeleton with one shared BakaSU stealth core:

```text
configs/                 shared and conditional Kconfig fragments
patches/sources/         patch manifests and optional local C patch files (no custom SELinux/DeviceTree C patches)
scripts/                 patch application, Kconfig, CRC, packaging and fixture gates
anykernel/{oneplus,gki}  POSIX sh packaging templates
.github/workflows/        OnePlus, GKI matrix and validation CI
```

## Build

Use **Actions → build-oneplus** for OnePlusOSS/OGKI. The Ace 3V preset is Android 16 (OOS16/COS16), KMI `android14-6.1`, with stock banners `6.1.118-android14-11-o-gac2e718ebee6` and `6.1.141-android14-11-o-gffc54a6d2287`. HMBIRD is only selected for SM8735/SM8750/MT6991. BORE is applied before build and is accepted only when the post-build CRC gate reports zero drift.

Use **build-gki** for the shared RedMagic/Xiaomi matrix: `android13-5.15`, `android14-6.1`, `android15-6.6`, and `android16-6.12`. The last family disables BBG, Droidspaces and NTSync. Stock `Module.symvers` resolves from explicit input, Actions cache, GKI prebuilt, then optional `bootstrap_stock_symvers`.

Every workflow records source SHA, KMI generation, page size, stock `uname -r`, resolver source and SHA256 artifacts. Cache metadata is checked against KMI/page size/stock banner/source/toolchain before reuse; a cache miss can bootstrap an unpatched stock baseline. CI never flashes a device.

### Optional BakaSU display name

Both workflows expose `custom_driver_name`. Leave it empty to retain the BakaSU default, or enter a name such as `v4.2.0-⚡Yuukari⚡@BakaSU` (maximum 64 characters). The helper changes only `KSU_VERSION_FULL` in BakaSU's `kernel/Kbuild`; it never changes `KSU_VERSION`, `CONFIG_LOCALVERSION`, `uname -r`, or exported kernel symbols.

## Flash rules

- **OnePlus:** use the matching exact `uname -r`/KMI banner; do not flash across sublevels. CI pins the 6.1.118/6.1.141 source commits per matrix, sets only the release suffix through `LOCALVERSION`, and rejects any `Image` whose ARM64 format or embedded `Linux version` differs byte-for-byte from `STOCK_UNAME`. Test with `fastboot boot` first where supported.
- **RedMagic/Xiaomi:** choose the matching KMI/sublevel and `4k`/`16k` page-size image; keep stock `init_boot`.

Both templates use the pinned osm0sis/AnyKernel3 `split_boot` → `flash_boot` flow. The upstream core resolves the boot partition/slot, unpacks/repackages the image and preserves its ramdisk; it also handles ramdisk-less GKI boot images. The templates do not inspect or write `init_boot` and no longer implement custom runtime KMI/page-size gates: select the correct ZIP before flashing. Core configuration uses uppercase names (`BLOCK`, `IS_SLOT_DEVICE`, `RAMDISK_COMPRESSION`, `PATCH_VBMETA_FLAG`, `NO_BLOCK_DISPLAY`), matching the pinned revision.

## Runtime roles

The kernel owns BakaSU + SUSFS v2.4.0 + TMPFS XATTR. Use Mountify as the single external metamodule; never configure duplicate `open_redirect` rules. HMA handles app hiding, TrickyStore handles key/TEE state, and ZN-AuditPatch/Zygisk/LSPosed handle userspace policy. Keep BakaSU Manager SELinux-hide and AVC-spoof options disabled (zero-trust).

## Local gates

```sh
bash scripts/verify_kconfig.sh --help
bash scripts/verify_abi_crc.sh --help
./scripts/verify_skill.sh
```

Run the fixture suite through `ci-validate.yml`; all temporary fixtures live under `.tmp/` and are removed after the run.

`scripts/apply_patch_sources.sh` keeps patch-only sources (Unicode Bypass, Faster SDP,
Ptrace Leak, BakaSU/SUSFS and AmneziaWG) separate from Kconfig fragments.
`scripts/package_anykernel.sh` emits the AnyKernel ZIP and a SHA256 sidecar only after
the configuration and CRC gates pass.

The image gate is `scripts/verify_image_release.sh`; it rejects `+`, `-dirty`, truncated, or mismatched releases before the ABI and AnyKernel packaging gates.

## Stable Ace 3V test-05 release

`v1.0.0-ace3v-6.1.118` is **only for OnePlus Ace 3V PJF110 / ColorOS 16**,
`6.1.118-android14-11-o`. The owner confirmed 4G, calls and Wi-Fi working.
Stock 15,615 symbols + WLAN 3,081 imports + cellular 2,642 imports / 46 modules:
zero missing / zero CRC drift. The unchanged `ace3v-ak3-test-05.zip` has SHA256
`77c823cffaec54f47da3a18240ac2c7a2fc2376660122d204bf53679da62f0ef`.
See [release notes](RELEASE_NOTES.md). No other device or AOSP profile inherits this stable status.
