# Qualification retry — đồng bộ AOSP ThinLTO (2026-11-29)

## Kết luận

**Lỗi LTO đã xử lý trên cả 5 nhánh; chưa có AOSP `ci-verified`.** Cả năm candidate đã chạy thật theo thứ tự yêu cầu. 6.1/6.6/5.15 build và Google CRC PASS, nhưng QEMU gate chưa chứng minh khởi tạo SUSFS. 6.12 bị ABI chặn, 5.10 bị gate phiên bản pahole legacy chặn. Không biến skipped/unmeasured thành PASS, không cấp ZIP Release khi thiếu gate. 6.18 giữ nguyên BLOCKED.

## Bản vá và nguyên nhân đã kiểm chứng

- Commit sửa đồng bộ: `6561293a9c1ea533475152d4a1628e462a45681a`; sửa target ARM64 thật cho5.10: `dddb8d19b06637133f3bbe15985e0b986a85e512`. Gia cố route/fixture: `1f45f9688e7ddd693093271c6cbf1f5df70059f5`. Các candidate qualification dùng HEAD `4df009d4b0c154ef1d68bc06d75dc42cfc94891f`; CI host gia cố [46237481512](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46237481512) PASS.
- `lto_mode: thin` là build-mode riêng AOSP. Cùng helper chuẩn hóa LTO_NONE=n/FULL=n/THIN=y được gọi sau defconfig/merge ở cả pristine enrollment và candidate, trước olddefconfig; kiểm lại lựa chọn sau olddefconfig. CLI lấy mode từ profile và từ chối Oplus/6.18; duplicate config bị từ chối.
- Giữ equality toàn bộ CONFIG_LTO* và safety.match_baseline; không bỏ LTO khỏi gate, không bỏ BPF_STREAM_PARSER, không dùng candidate symvers thay Google baseline. Các bảng CRC Google giữ nguyên từng byte.
- 6.1/6.6/6.12 gki_defconfig không yêu cầu LTO; choice mặc định None. Với5.15/5.10, defconfig thật yêu cầu FULL, không phải THIN; recipe cũ không đủ LLVM_IAS/target để giữ lựa chọn native. Vì thế không xem một defconfig thuần sinh None là production ThinLTO baseline.
- 5.10 arch/Kconfig: HAS_LTO_CLANG phụ thuộc CC_IS_CLANG/LD_IS_LLD, LLVM=1, LLVM_IAS=1, LLVM NM/AR và (!KASAN || KASAN_HW_TAGS). Makefile chỉ thêm Clang --target khi CROSS_COMPILE có giá trị; build.config.aarch64 chính chủ đặt LLVM_IAS=1,CROSS_COMPILE=aarch64-linux-gnu-,CROSS_COMPILE_COMPAT=arm-linux-gnueabi-. Thiếu target khiến probe MTE/KASAN HW không hoạt động. Log46226999188 ghi HAS_LTO_CLANG=n,KASAN_HW_TAGS=n; chỉ ép CONFIG choice (46226673118) vẫn FAIL. Thêm đúng cross target (46227504944) giữ ARM64_MTE=y,KASAN_HW_TAGS=y,LTO_CLANG_THIN=y sau olddefconfig. Không tắt KASAN/CFI để lách.
- Cả pristine/candidate dùng LLVM=1 LLVM_IAS=1 CC=clang LD=ld.lld và cùng cross target; host deps bổ sung cross GCC. Không sửa build_oneplus.sh, workflow OnePlus, Oplus profile, shared fragments, mã C/Kconfig kernel hay hai anykernel.sh.
- Source audit exact-SHA:30 tệp chính chủ (arch/Kconfig, build.config*, gki_defconfig); bản gốc URL/hash ở `artifacts/lto-qualification-retry/google/sources.json`. [5.10 Kconfig](https://android.googlesource.com/kernel/common/+/4c7c54d5282535632ad82a459d9a58e130a0452c/arch/Kconfig), [5.10 target recipe](https://android.googlesource.com/kernel/common/+/4c7c54d5282535632ad82a459d9a58e130a0452c/build.config.aarch64).

### Pristine Google enrollment độc lập (không candidate patch)

| KMI | Run PASS | SHA256 stock.config |
|---|---|---|
| android14-6.1 | [46227799683](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46227799683) | `0e5b45440a32ac4e118f3e5ead8a5f31721694e5b6f2f238556777afd43c4c43` |
| android15-6.6 | [46227802471](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46227802471) | `406525e0dccd67359a5dbae3adda0aba47f9d1c03008806cbfc74bee09f9e525` |
| android16-6.12 | [46227804782](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46227804782) | `3d0bcb997e8266996ce4b9ade858aa6eed1156dcca56f64ad1d4605c1f3ad91a` |
| android13-5.15 | [46227806978](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46227806978) | `c89a49443feff6e5057fbc957c525009082d83c55430a0bf733a457124b0f513` |
| android12-5.10 | [46227504944](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46227504944) | `c41d97c6ff2941ab6884632f11d3426e53ad2fadedea7de244ec566ce9941d59` |

Config blobs commit `465c7ba5b7e78e2f5dbc08f4d8cf0d774adc932f`, URL immutable được ghim trong profile. Không tải baseline từ candidate build. Đây là enrollment cấu hình; không phải ABI/boot qualification.

## Ma trận 7 target mới nhất

`N/A` = chưa đo; cột ABI là missing/changed_crc so với bảng Google, không phải số added exports. Mọi AOSP AK3 SHA256 đều N/A vì package job bị skipped. Image SHA256 riêng lưu trong JSON/evidence, không được gọi là ZIP SHA256.

| Target | Linux release thực tế | Google CRC refs | missing / CRC drift | QEMU ARM64 thật | Trạng thái / Run | AK3 SHA256 |
|---|---|---:|---|---|---|---|
| Ace3V test-05 | 6.1.118-android14-11-o-gac2e718ebee6 | stock15.615 + WLAN3.081 + cellular2.642/46 | 0 / 0 | runtime thiết bị đã nghiệm thu; không QEMU | stable; build46146512176; main CI46216622147 | `77c823cffaec54f47da3a18240ac2c7a2fc2376660122d204bf53679da62f0ef` |
| android14-6.1 | 6.1.182-android14-11-gdd2874e8da55 | 8,912 | 0 / 0 | init + poweroff; KSU init; SUSFS chưa chứng minh | **BLOCKED**; [46228739098](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46228739098) | N/A |
| android15-6.6 | 6.6.144-android15-8-g3cd1706664f3 | 9,593 | 0 / 0 | init + poweroff; KSU init; SUSFS chưa chứng minh | **BLOCKED**; [46230427626](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46230427626) | N/A |
| android16-6.12 | N/A (chưa trích Image) | 10,719 | 20 / 10699 | NOT_RUN | **BLOCKED**; [46232244117](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46232244117) | N/A |
| android13-5.15 | 5.15.223-android13-8-g7f10d301a299 | 8,714 | 0 / 0 | init + poweroff; KSU init; SUSFS chưa chứng minh | **BLOCKED**; [46234878550](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46234878550) | N/A |
| android12-5.10 | N/A (chưa trích Image) | 7,298 | N/A / N/A | NOT_RUN | **BLOCKED**; [46236819169](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46236819169) | N/A |
| android17-6.18 | N/A (chưa trích Image) | 10,029 | N/A / N/A | NOT_RUN | **BLOCKED**; [46219795653](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46219795653) | N/A |

### Bằng chứng theo từng nhánh

#### android14-6.1

- Common SHA: `dd2874e8da554a477f07d28d622ef621f6a3dc6c`; Clang `clang-r487747c`/17.0.2; LLD 17.0.2; pahole v1.23.
- Release đích: `6.1.182-android14-11-gdd2874e8da55`.
- Real QEMU reached /init and clean poweroff; KernelSU init observed, but no SUSFS initialization evidence with CONFIG_KSU_SUSFS_ENABLE_LOG=n. Strict runtime gate failed; no log enabling or acceptance bypass.

Banner nguyên văn từ Image/QEMU:

```text
Linux version 6.1.182-android14-11-gdd2874e8da55 (build-user@build-host) (Android (10087095, +pgo, +bolt, +lto, -mlgo, based on r487747c) clang version 17.0.2 (https://android.googlesource.com/toolchain/llvm-project d9f89f4d16663d5012e5c09495f3b30ece3d2362), LLD 17.0.2) #1 SMP PREEMPT Thu Nov 26 04:07:12 UTC 2026
```

Log gate nguyên văn:

```text
build	Build GKI	2026-11-29T05:25:22.2118899Z AOSP LTO: PASS (mode=thin, config=out/.config)
build	Build GKI	2026-11-29T05:25:23.2625706Z AOSP LTO: PASS (mode=thin, config=out/.config)
build	Build GKI	2026-11-29T05:25:23.2996705Z PRECOMPILE KCONFIG/KMI: PASS
build	Full stock ABI gate before QEMU	2026-11-29T05:38:17.8451892Z CRC CHECK: PASS (8912 reference symbols, zero CRC drift; missing_stock=0 changed_crc=0 added=7209 non-reference exports; bore=0)
qemu-arm64	Real ARM64 boot and KSU/SUSFS initialization (no timeout PASS)	2026-11-29T05:39:06.8763960Z QEMU ARM64 CHECK: FAIL: KSU/SUSFS initialization not demonstrated: susfs.*?(init|version|initialized)
```

#### android15-6.6

- Common SHA: `3cd1706664f344d49a9e203497481f40873e7b92`; Clang `clang-r510928`/18.0.0; LLD 18.0.0; pahole v1.25.
- Release đích: `6.6.144-android15-8-g3cd1706664f3`.
- Real QEMU reached /init and clean poweroff; KernelSU init observed, but no SUSFS initialization evidence with CONFIG_KSU_SUSFS_ENABLE_LOG=n. Strict runtime gate failed; no log enabling or acceptance bypass.

Banner nguyên văn từ Image/QEMU:

```text
Linux version 6.6.144-android15-8-g3cd1706664f3 (build-user@build-host) (Android (11368308, +pgo, +bolt, +lto, +mlgo, based on r510928) clang version 18.0.0 (https://android.googlesource.com/toolchain/llvm-project 477610d4d0d988e69dbc3fae4fe86bff3f07f2b5), LLD 18.0.0) #1 SMP PREEMPT Thu Nov 26 12:18:06 UTC 2026
```

Log gate nguyên văn:

```text
build	Build GKI	2026-11-29T05:50:20.5790429Z AOSP LTO: PASS (mode=thin, config=out/.config)
build	Build GKI	2026-11-29T05:50:21.9771668Z AOSP LTO: PASS (mode=thin, config=out/.config)
build	Build GKI	2026-11-29T05:50:22.0187572Z PRECOMPILE KCONFIG/KMI: PASS
build	Full stock ABI gate before QEMU	2026-11-29T06:06:41.0042003Z CRC CHECK: PASS (9593 reference symbols, zero CRC drift; missing_stock=0 changed_crc=0 added=7709 non-reference exports; bore=0)
qemu-arm64	Real ARM64 boot and KSU/SUSFS initialization (no timeout PASS)	2026-11-29T06:07:49.8997879Z QEMU ARM64 CHECK: FAIL: KSU/SUSFS initialization not demonstrated: susfs.*?(init|version|initialized)
```

#### android16-6.12

- Common SHA: `5a9b268fa91d4a7dd6501b35be8cd969e4cff1fd`; Clang `clang-r536225`/19.0.1; LLD 19.0.1; pahole v1.25.
- Release đích: `6.12.97-android16-7-g5a9b268fa91d`.
- Actual Google ABI gate: reference=10719 missing_stock=20 changed_crc=10699 added=7446. QEMU/package skipped. CRC baseline unchanged; underlying ABI-generation/source/patch cause remains unisolated.
- Full banner thực tế: N/A; không thay bằng chuỗi đích.

Log gate nguyên văn:

```text
build	Build GKI	2026-11-29T06:19:17.5994304Z AOSP LTO: PASS (mode=thin, config=out/.config)
build	Build GKI	2026-11-29T06:19:19.2551021Z AOSP LTO: PASS (mode=thin, config=out/.config)
build	Build GKI	2026-11-29T06:19:19.2969442Z PRECOMPILE KCONFIG/KMI: PASS
build	Full stock ABI gate before QEMU	2026-11-29T06:38:59.7801716Z CRC CHECK: FAIL (10719 drift; changed_crc=10699 missing_stock=20 added=7446; reference_symbols=10719; bore=0)
```

#### android13-5.15

- Common SHA: `7f10d301a2991079a8f0cdae012be88fd43f939c`; Clang `clang-r450784e`/14.0.7; LLD 14.0.7; pahole v1.23.
- Release đích: `5.15.223-android13-8-g7f10d301a299`.
- Real QEMU reached /init and clean poweroff; KernelSU init observed, but no SUSFS initialization evidence with CONFIG_KSU_SUSFS_ENABLE_LOG=n. Strict runtime gate failed; no log enabling or acceptance bypass. Offline inspect-image also fails on legacy Linux version %s placeholder; actual complete banner independently read from Image and matched to QEMU log, not accepted by ktool.

Banner nguyên văn từ Image/QEMU:

```text
Linux version 5.15.223-android13-8-g7f10d301a299 (build-user@build-host) (Android (8508608, based on r450784e) clang version 14.0.7 (https://android.googlesource.com/toolchain/llvm-project 4c603efb0cca074e9238af8b4106c30add4418f6), LLD 14.0.7) #1 SMP PREEMPT Thu Nov 26 04:08:57 UTC 2026
```

Log gate nguyên văn:

```text
build	Build GKI	2026-11-29T06:52:54.6209740Z AOSP LTO: PASS (mode=thin, config=out/.config)
build	Build GKI	2026-11-29T06:52:55.3607127Z AOSP LTO: PASS (mode=thin, config=out/.config)
build	Build GKI	2026-11-29T06:52:55.3975865Z PRECOMPILE KCONFIG/KMI: PASS
build	Full stock ABI gate before QEMU	2026-11-29T07:04:48.2611589Z CRC CHECK: PASS (8714 reference symbols, zero CRC drift; missing_stock=0 changed_crc=0 added=6913 non-reference exports; bore=0)
qemu-arm64	Real ARM64 boot and KSU/SUSFS initialization (no timeout PASS)	2026-11-29T07:06:00.6855546Z QEMU ARM64 CHECK: FAIL: KSU/SUSFS initialization not demonstrated: susfs.*?(init|version|initialized)
```

#### android12-5.10

- Common SHA: `4c7c54d5282535632ad82a459d9a58e130a0452c`; Clang `clang-r416183b`/12.0.5; LLD 12.0.5; pahole v1.19.
- Release đích: `5.10.272-android12-9-g4c7c54d52825`.
- ThinLTO survived real olddefconfig. Precompile gate failed: toolchain mismatch: CONFIG_PAHOLE_VERSION expected 119. Native 5.10 Kconfig lacks this field, despite actual pinned pahole v1.19 host check. No synthetic field or bypass; build/ABI/QEMU not reached.
- Full banner thực tế: N/A; không thay bằng chuỗi đích.

Log gate nguyên văn:

```text
build	Build GKI	2026-11-29T07:14:52.0884038Z AOSP LTO: PASS (mode=thin, config=out/.config)
build	Build GKI	2026-11-29T07:14:52.7683925Z AOSP LTO: PASS (mode=thin, config=out/.config)
build	Build GKI	2026-11-29T07:14:52.7992742Z PRECOMPILE KCONFIG/KMI: FAIL: toolchain mismatch: CONFIG_PAHOLE_VERSION expected 119
```

#### android17-6.18

- Common SHA: `531718cea1e32dd7cc6c91731f0f6a07c8aae153`; Clang `clang-r596125`/22.0.2; LLD 22.0.2; pahole None.
- Release đích: `6.18.39-android17-6-g531718cea1e3`.
- ['Upstream SUSFS branch gki-android17-6.18 absent in API branch inventory (2026-11-29)', 'Pinned kernel-build-tools uses Bazel prebuilts: linux-x86/bin/pahole returns HTTP 404; legacy make toolchain not qualified']
- Full banner thực tế: N/A; không thay bằng chuỗi đích.

Log gate nguyên văn:

```text
build	Profile readiness (before network/build)	2026-11-29T03:19:05.5606297Z PROFILE CHECK: FAIL: BLOCKED: Upstream SUSFS branch gki-android17-6.18 absent in API branch inventory (2026-11-29); Pinned kernel-build-tools uses Bazel prebuilts: linux-x86/bin/pahole returns HTTP 404; legacy make toolchain not qualified
```

## Blocker và hành động tiếp theo

- **6.1/6.6/5.15:** log thật có KTOOL_INIT_OK, KTOOL_POWEROFF, reboot: Power down và KernelSU Initialized; không panic/Oops/BUG/WARNING/Call trace. Tuy nhiên SUSFS logging=n làm mất marker, nên chưa đủ chứng cứ init. Giữ nguyên validator, không thêm marker giả và không bật log. Bước tiếp: triển khai verifier runtime chỉ đọc qua UAPI upstream đã ghim, chứng minh init bằng dữ liệu thực thay vì IKCONFIG/printk, kiểm negative không có SUSFS; sau đó rerun qualification. Chưa triển khai verifier này trong bản vá LTO.
- **5.15 bổ sung:** offline inspect-image trả exit1: `expected one Linux version, found 2: %s 5.15.223-android13-8-g7f10d301a299`. Full banner thật ở trên lấy trực tiếp từ Image và đối chiếu QEMU; không gọi đây là ktool PASS. Cần fixture và xử lý chính xác format placeholder legacy, giữ kiểm tra exact release và banner thật.
- **6.12:** actual CRC gate ghi20 missing/10699 changed; không kết luận do một hook cụ thể khi chưa có pristine build đối chứng. Cần isolate recipe/toolchain/ABI-generation của Google đúng SHA trước, so sánh pristine và patched CRC, rồi tìm thay đổi cấu trúc/export. Tuyệt đối không thay bảng Google bằng candidate hoặc hạ ngưỡng.
- **5.10:** native source không có CONFIG_PAHOLE_VERSION (host pahole --version đã PASS v1.19), nhưng verifier generic vẫn yêu cầu field. Cần bổ sung chứng cứ host-toolchain hash/version gắn artifact và gate release tương ứng thay cho field không tồn tại; không bịa CONFIG field hoặc bỏ kiểm phiên bản. Chưa sửa gate này để ép build.
- **6.18:** nguyên trạng upstream SUSFS absent / host pahole unqualified; không rerun/port/hạ gate.

## Local gates và Ace3V không hồi quy

- Local PASS: Rust fmt/clippy -D warnings/test --locked (12 tests), multi-GKI29,12 shell suites, ShellCheck0.11.0, actionlint1.7.12, YAML, bash/sh syntax, git diff --check. Positive đồng bộ ThinLTO, idempotence, duplicate configs, route isolation; negative đổi NONE/FULL/THIN/unknown LTO hoặc BPF_STREAM_PARSER đều bị gate từ chối. Replay fixture chỉ là host test, không gọi là kernel boot hay ABI qualification.
- Offline kiểm lại Ace3V: ARM64 Image, exact release, Kconfig PASS; full stock15.615, WLAN3.081, cellular2.642/46 đều0 missing/CRC. Protected330 đúng hash, rfkill15/TIPC4, SELinux manual5/5 không drop. Toàn bộ55 tệp bảo toàn khớp hash, gồm test01..05, sim_baseline/sim_debug, Oplus profile và anykernel.sh. Các bảng CRC Google và workflow OnePlus không đổi từ ebd3b85.
- main=`cd676aa08150c627de84796104ed4baa6aed00b6`; annotated tag object=`e02fe2a1eeb50d9a74523a4f60e630d4c8b7c78f`, peeled cùng main. Không merge vào main/force-push; không adb/fastboot.
- Lịch sử chiến dịch trước giữ trong `artifacts/lto-qualification-retry/previous-final-report.md` và `previous-roles/`. Các log literal/exit/hash của đợt này ở `artifacts/lto-qualification-retry/`; không commit nhị phân.

## Bốn vai trò transaction (tái sử dụng)

- [MODIFIED_FILE](/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/test05-transaction/MODIFIED_FILE)
- [DIFF_FILE](/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/test05-transaction/DIFF_FILE)
- [VERIFICATION.txt](/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/test05-transaction/VERIFICATION.txt)
- [ROLLBACK.sh](/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/test05-transaction/ROLLBACK.sh)

Replay cùng đầu vào: BASELINE ebd3b85 exit1 `LTO_REPLAY: FAIL (shared normalizer absent)`; MODIFIED exit0 `LTO_REPLAY: PASS (baseline=candidate=thin; LTO/BPF mutations rejected; LLVM_IAS=1; arm64 target)`; ROLLBACK exit1 lặp nguyên văn BASELINE. Diff tái tạo copy thay đổi; rollback phục hồi hash/mode pristine trên copy riêng. Không rollback workspace feature hoặc Ace artifact.

**Disposition:** LTO fix DONE; five real qualification retries DONE WITH BLOCKERS; AOSP ci-verified objective pending. Không ghi ALL_TASKS_COMPLETE cho mục tiêu chưa đạt.
