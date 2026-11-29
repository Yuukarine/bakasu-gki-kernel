# Qualification retry — SUSFS no-log fallbacks (2026-11-29)

## Kết luận mới nhất

Macro fallback AOSP đã sửa tại `95ec5d917b4c97be63fa3f18def20fc9ee6378b2`.
**Chưa có AOSP ci-verified**: các kết quả BLOCKED bên dưới là kết quả gate thật,
không phải build/ABI/QEMU thành công. Không hạ gate, không bật SUSFS logging,
không chỉnh mã nguồn/kernel config/build input Ace3V. 6.18 giữ nguyên BLOCKED.

## Bản vá và kiểm thử

- Quét toàn bộ `kernel_patches` (.c/.h/.patch) của cả năm SUSFS SHA ghim: mỗi
  nhánh có 5 tệp; tất cả 131 dòng chứa macro nằm ở `fs/susfs.c`. Cả năm đều
  định nghĩa LOGI/LOGE/LOGI_RL/LOGE_RL ở nhánh bật log, nhưng chỉ LOGI/LOGE rỗng
  ở nhánh tắt log; gọi LOGI_RL không điều kiện ở dòng78/155.
- Chỉ bản sao AOSP `fs/susfs.c` được sửa sau strict patch apply. Nhánh `#else`
  nhận đủ bốn macro `(fmt, ...) do {} while (0)`; bật log/hook/phần còn lại và
  cache upstream giữ nguyên. Không thêm export, không thay cấu trúc/KMI.
- Parser kiểm tra đầy đủ tập macro/signature, từ chối body tắt log không nhận
  diện và caller không có định nghĩa. Áp dụng lại cho kết quả giống hệt.
- Host compile năm macro block thật với `-Wall -Wextra -Wunused -Werror`: PASS.
  Regression off/on, if/else, tham số bị loại bỏ không đánh giá, missing/signature,
  unknown contract và idempotence: PASS. 25 multi-GKI tests, 12 Rust tests,
  12 shell suites, ShellCheck, actionlint, YAML, shell syntax, diff check: PASS.
- CI bản vá [46221600274](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46221600274): PASS.
- Log local giữ ở `artifacts/susfs-nolog-retry/`; provenance đầu vào ABI nằm trong
  `configs/abi/gki/*/provenance.json`. Các số baseline là exports có CRC thật từ
  STG/XML Google, không phải candidate exports.

## Ma trận 7 target mới nhất

`N/A` = chưa đo. Không có Image mới thì không có full Linux banner hoặc SHA256 ZIP.
Enrollment .config chỉ là cấu hình Google pristine, không phải build qualification.

| Target | Common SHA | Google CRC reference | missing / CRC drift | QEMU ARM64 thật | Trạng thái / run | SHA256 AK3 |
|---|---|---:|---|---|---|---|
| Ace3V test-05 | `65c3035422d899d95bfde4e30dc426712ffe52f2` | stock15.615 + WLAN3.081 + cellular2.642/46 | 0 / 0 (offline kiểm lại) | N/A; runtime 4G/thoại/Wi-Fi do chủ máy nghiệm thu | stable; build46146512176; CI main46216622147 | `77c823cffaec54f47da3a18240ac2c7a2fc2376660122d204bf53679da62f0ef` |
| android14-6.1 | `dd2874e8da554a477f07d28d622ef621f6a3dc6c` | 8,912 | N/A / N/A | NOT_RUN; skipped | **BLOCKED**; [46221628477](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46221628477) | N/A |
| android15-6.6 | `3cd1706664f344d49a9e203497481f40873e7b92` | 9,593 | N/A / N/A | NOT_RUN; skipped | **BLOCKED**; [46221954617](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46221954617) | N/A |
| android16-6.12 | `5a9b268fa91d4a7dd6501b35be8cd969e4cff1fd` | 10,719 | N/A / N/A | NOT_RUN; skipped | **BLOCKED**; [46222578603](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46222578603) | N/A |
| android13-5.15 | `7f10d301a2991079a8f0cdae012be88fd43f939c` | 8,714 | N/A / N/A | NOT_RUN; skipped | **BLOCKED**; [46223546882](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46223546882) | N/A |
| android12-5.10 | `4c7c54d5282535632ad82a459d9a58e130a0452c` | 7,298 | N/A / N/A | NOT_RUN; skipped | **BLOCKED**; [46224064057](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46224064057) | N/A |
| android17-6.18 | `531718cea1e32dd7cc6c91731f0f6a07c8aae153` | 10,029 | N/A / N/A | NOT_RUN; skipped | **BLOCKED**; [46219795653](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46219795653) (giữ từ chiến dịch trước) | N/A |

### Bằng chứng theo thứ tự qualification

#### android14-6.1

- Clang/LLD: clang-r487747c / 17.0.2; pahole v1.23.
- Release đích (chưa có Image/banner đo được): `6.1.182-android14-11-gdd2874e8da55`.
- Full banner thực tế: N/A; Image/ZIP chưa được tạo.
- Log nguyên văn:

```text
build	Build GKI	2026-11-29T03:47:06.1093697Z PRECOMPILE KCONFIG/KMI: FAIL: struct/KMI baseline change: CONFIG_LTO_CLANG_THIN
build	Build GKI	2026-11-29T03:47:06.1209765Z ##[error]Process completed with exit code 1.
```

#### android15-6.6

- Clang/LLD: clang-r510928 / 18.0.0; pahole v1.25.
- Release đích (chưa có Image/banner đo được): `6.6.144-android15-8-g3cd1706664f3`.
- Full banner thực tế: N/A; Image/ZIP chưa được tạo.
- Log nguyên văn:

```text
build	Build GKI	2026-11-29T03:53:09.5686008Z PRECOMPILE KCONFIG/KMI: FAIL: struct/KMI baseline change: CONFIG_LTO_CLANG_THIN
build	Build GKI	2026-11-29T03:53:09.5747328Z ##[error]Process completed with exit code 1.
```

#### android16-6.12

- Clang/LLD: clang-r536225 / 19.0.1; pahole v1.25.
- Release đích (chưa có Image/banner đo được): `6.12.97-android16-7-g5a9b268fa91d`.
- Pristine config enrollment: [46221960719](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46221960719).
- Full banner thực tế: N/A; Image/ZIP chưa được tạo.
- Log nguyên văn:

```text
build	Build GKI	2026-11-29T04:05:23.3950428Z PRECOMPILE KCONFIG/KMI: FAIL: struct/KMI baseline change: CONFIG_LTO_CLANG_THIN
build	Build GKI	2026-11-29T04:05:23.4033862Z ##[error]Process completed with exit code 1.
```

#### android13-5.15

- Clang/LLD: clang-r450784e / 14.0.7; pahole v1.23.
- Release đích (chưa có Image/banner đo được): `5.15.223-android13-8-g7f10d301a299`.
- Pristine config enrollment: [46223293198](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46223293198).
- Full banner thực tế: N/A; Image/ZIP chưa được tạo.
- Log nguyên văn:

```text
build	Build GKI	2026-11-29T04:12:01.9466790Z PRECOMPILE KCONFIG/KMI: FAIL: struct/KMI baseline change: CONFIG_LTO_CLANG_THIN
build	Build GKI	2026-11-29T04:12:01.9516981Z ##[error]Process completed with exit code 1.
```

#### android12-5.10

- Clang/LLD: clang-r416183b / 12.0.5; pahole v1.19.
- Release đích (chưa có Image/banner đo được): `5.10.272-android12-9-g4c7c54d52825`.
- Pristine config enrollment: [46223802605](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46223802605).
- Full banner thực tế: N/A; Image/ZIP chưa được tạo.
- Log nguyên văn:

```text
build	Build GKI	2026-11-29T04:19:34.5451166Z PRECOMPILE KCONFIG/KMI: FAIL: CONFIG_LTO_CLANG_THIN: expected=y actual=None
build	Build GKI	2026-11-29T04:19:34.5508566Z ##[error]Process completed with exit code 1.
```

### Blocker độc lập sau lỗi macro

Cả năm nhánh đã xác nhận trong log integration:
`AOSP SUSFS: complete signature-matched no-log fallbacks; CONFIG_KSU_SUSFS_ENABLE_LOG unchanged`.
Nhưng pristine `make gki_defconfig` enrollment đặt `CONFIG_LTO_NONE=y` và tắt ThinLTO;
fragment dùng chung/cổng Rust/profile lại yêu cầu `CONFIG_LTO_CLANG_THIN=y`.
6.1/6.6/6.12/5.15 bị `match_baseline` chặn trước compile. Riêng5.10 chặn sớm hơn:
`CONFIG_LTO_CLANG_THIN: expected=y actual=None` sau olddefconfig (cờ yêu cầu không được giữ);
pristine config5.10 cũng có `CONFIG_LTO_NONE=y`. Không giả định alias Kconfig khi chưa qualify.
Không sửa stock.config hoặc digest để
khớp candidate, không bỏ so sánh và không tắt ThinLTO trong cấu hình Ace3V.

Đã kiểm tra độc lập exact Google kernel/build
`ccc31488bfbfe383b42a5538de70cebfddad693e` (gitlink trong superproject
`a0237402f461e7007e74b7222a11a0788da14ea2`): Kleaf `lto=default` dùng defconfig;
`lto=thin` là lựa chọn build riêng, không phải bằng chứng cho cấu hình production
đang dùng. Nguồn:
[BUILD.bazel](https://android.googlesource.com/kernel/build/+/ccc31488bfbfe383b42a5538de70cebfddad693e/kleaf/BUILD.bazel),
[kernel_config.bzl](https://android.googlesource.com/kernel/build/+/ccc31488bfbfe383b42a5538de70cebfddad693e/kleaf/impl/kernel_config.bzl).
Bước cần làm tiếp: qualify recipe/config Google đúng biến thể phát hành cho từng
SHA/KMI độc lập với candidate, sau đó điều chỉnh chính sách cấu hình **riêng AOSP**
và chạy lại đủ ABI/QEMU. Đổi recipe để che mismatch hoặc sửa cổng chung Ace3V không
thuộc bản vá macro bảo thủ này. Không có kết luận CRC=0 cho AOSP khi chưa đo.

6.18: vẫn thiếu SUSFS upstream tương ứng và host pahole chưa qualified. Không rerun,
không tự port SUSFS, không hạ toolchain gate.

### Lỗi công cụ đã sửa trong chiến dịch

Lệnh `gh run watch 46221954617` ngay sau dispatch trả HTTP404 tạm thời (exit1),
không phải verdict kernel. Đã chạy lại watch/view sau khi endpoint nhất quán và
lưu log terminal thực tế: run failure ở Kconfig gate. Bản ghi kết luận6.6 sớm trong
nhật ký append-only bị thay thế bởi `runs/android15-6.6/result.json` đã xác minh.
Enrollment6.12 bắt đầu trong khi6.6 còn chạy; candidate qualification6.12 chỉ dispatch
sau khi6.6 đã terminal. Candidate order vẫn6.1→6.6→6.12→5.15→5.10.

## Ace3V: bằng chứng giữ nguyên

- `main`: `cd676aa08150c627de84796104ed4baa6aed00b6`.
- Annotated tag object: `e02fe2a1eeb50d9a74523a4f60e630d4c8b7c78f`, trỏ về main trên.
- [Stable release](https://github.com/Yuukarine/bakasu-gki-kernel/releases/tag/v1.0.0-ace3v-6.1.118) không thay đổi.
- ZIP test05 SHA256 không đổi; ARM64 Image, đúng release, Kconfig, full stock15.615,
  WLAN3.081 và cellular2.642/46 kiểm lại offline: missing=0/CRC=0; protected330,
  rfkill15/TIPC4 và SELinux manual5/5 PASS. Không dùng ADB/fastboot.
- Hash ledger bảo toàn toàn bộ test01..05, profile Oplus, AnyKernel, cấu hình/provider
  Oplus, script build OnePlus và hai thư mục sim baseline/debug.
- Đã dọn thư mục tạm của chiến dịch; giữ nguyên `.tmp/sim_baseline/` và `.tmp/sim_debug/`.

## Kiểm thử thay đổi và rollback

Bốn vai trò native tiếp tục ở `artifacts/test05-transaction/`; lịch sử trước được lưu
trong `artifacts/susfs-nolog-retry/previous-roles/`.
Cùng nguồn SUSFS6.1 ghim và probe tắt log: BASELINE exit1 thiếu LOGI_RL;
MODIFIED exit0 đủ4/4 macro/compile -Werror; ROLLBACK exit1 tái lập lỗi cũ.
Hash/mode rollback khớp bản1056e4b; MODIFIED_FILE vẫn là bản đã sửa.
