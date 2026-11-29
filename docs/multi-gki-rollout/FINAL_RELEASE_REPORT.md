# Runtime qualification unlock — 2026-11-29

## Kết luận

**5 nhánh AOSP đã đạt `ci-verified`: 6.1 → 6.6 → 5.15 → 5.10 → 6.12.** Mỗi nhánh đã build thật, Google ABI 0 missing/0 CRC drift, QEMU ARM64 lên init + active SUSFS UAPI PASS, AK3 PASS. Artifact đã tải xuống và chạy lại toàn bộ gate cùng một lượt QEMU mới trên Image CI. Không đổi thành `stable` khi chưa có thử máy vật lý. **6.18 giữ nguyên BLOCKED.**

Ace 3V/test-05/main/tag giữ nguyên; stock15.615 + WLAN3.081 + consumer2.642/46, SELinux5/5, rfkill15/TIPC4/protected330 đều kiểm lại PASS. Không dùng adb/fastboot, không merge main/force-push.

## Ma trận 7 target

| Target | Linux release từ Image | Google refs | missing/CRC | QEMU + active SUSFS | Trạng thái / Run | AK3 SHA256 |
|---|---|---:|---|---|---|---|
| Ace3V test-05 | 6.1.118-android14-11-o-gac2e718ebee6 | stock15.615 + WLAN3.081 + cellular2.642/46 | 0/0 | runtime vật lý đã nghiệm thu; offline PASS | stable / 46146512176 | `77c823cffaec54f47da3a18240ac2c7a2fc2376660122d204bf53679da62f0ef` |
| android14-6.1 | 6.1.182-android14-11-gdd2874e8da55 | 8912 | 0/0 | PASS init, 3 UAPI queries/status0, clean poweroff | ci-verified / [46240052661](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46240052661) | `ba7c264374db8e21f3b702c4be6eb2d3034e740010057e961d68d2316117931f` |
| android15-6.6 | 6.6.144-android15-8-g3cd1706664f3 | 9593 | 0/0 | PASS init, 3 UAPI queries/status0, clean poweroff | ci-verified / [46250740850](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46250740850) | `988eb007c68ecb8f3bfb22e1cbf0f650667ad7fb54ad58a774ec9a035d3a377d` |
| android13-5.15 | 5.15.223-android13-8-g7f10d301a299 | 8714 | 0/0 | PASS init, 3 UAPI queries/status0, clean poweroff | ci-verified / [46252470668](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46252470668) | `698bf1d9ecc2a43c20a133c57a112940dfb50a56f2b39744769153c281d09c9a` |
| android12-5.10 | 5.10.272-android12-9-g4c7c54d52825 | 7298 | 0/0 | PASS init, 3 UAPI queries/status0, clean poweroff | ci-verified / [46254097910](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46254097910) | `cc4dc4c7d76121012f6a6f5b12cb4c59ffc9ed9466adc7641db7465c166dd1a1` |
| android16-6.12 | 6.12.97-android16-7-g5a9b268fa91d | 10719 | 0/0 | PASS init, 3 UAPI queries/status0, clean poweroff | ci-verified / [46258512776](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46258512776) | `50ce8676d9661f9f5079b5cde980df7ef53a2f211deec53888d493c62b8e72e6` |
| android17-6.18 | N/A (chưa đo) | 10029 enrolled | N/A | NOT_RUN | BLOCKED / 46219795653 (giữ nguyên) | N/A |

## Bản vá và kiểm chứng gốc

- Active probe dùng đúng reboot UAPI của BakaSU/SUSFS ghim: magic 0xDEADBEEF/0xFAFAFAFA, SHOW_VERSION/FEATURES/VARIANT=0x555e1/e2/e3. Sentinel status126 phải được kernel thay thành0; đòi v2.4.0, GKI, đủ feature và ENABLE_LOG không xuất hiện. Không xem syscall return0 hay printk bị giả là thành công. Hai negative tests: host không SUSFS; mock syscall0 nhưng không trả payload. Cùng probe thật đều FAIL như yêu cầu.
- Inspector chỉ loại format token `%s` chính xác của kernel legacy; release thật có -dirty, + hoặc xung đột vẫn FAIL. Banner đầy đủ kiểm compiler/user@host/timestamp nguồn.
- 5.10 init/Kconfig không có PAHOLE_VERSION: bắt buộc SHA256/version thực của pahole native trước make và giữ bằng chứng hash-bound vào bundle Release. Các nhánh hiện đại/Oplus vẫn bắt buộc PAHOLE_VERSION.
- 6.12: forced ThinLTO loại GENDWARFKSYMS/Rust; native gki_defconfig cần no-LTO + gendwarfksyms. Scalar replay tái tạo đúng CRC Google7aa9b8bf vs genksyms cũc7c1107a khi không có kernel structs/patches. Xem [chẩn đoán source/struct/symbol](CRC_RECIPE_DIAGNOSIS.md).
- Chỉ6.12 khôi phục native lto=none/Rust1.82.0.p2/bindgen ghim, stable dwarf flag/common KCFLAGS/RUSTC_FORCE_RUSTC_VERSION chính chủ. PATH chứa pinned bindgen vì Makefile ghi đè biến môi trường; GNU make regression kiểm tra thực điều này. Pristine46257523067 trên cây untouched exact-SHA đạt Rust=y/GENDWARFKSYMS=y/NONE=y; stock.config485c4d05399b65e9ad24e183334bd37306542e4e3cbb7b99ee02dd5f74faa17f được commit bed6b62 trước khi pin URL.
- Kết quả6.12 thật: **20 missing/10699 CRC drift → 0/0 trên10719 refs**. Không viết lại struct/KABI, không thay Google stock.symvers. Bốn nhánh cũ vẫn ThinLTO; mọi LTO*/struct/Rust equality và BPF_STREAM_PARSER negative gate vẫn chặt.

Profiles giữ nguyên byte đã hash trong bundle sau build; nhãn `ci-verified` được xác nhận bởi report/gate thật, không dựa vào trường readiness hay sửa status sau khi đã đóng bằng chứng.

## Chi tiết provenance, banner và artifact

### android14-6.1

- Common exact SHA: `dd2874e8da554a477f07d28d622ef621f6a3dc6c`; build orchestration `b481618cd6157bbcfc7635428b662a0d4610318b`; [run 46240052661](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46240052661).
- Clang `clang-r487747c` / LLD 17.0.2; pahole v1.23; LTO=thin, CRC=genksyms.
- Google stock.symvers SHA256 `b8390723c365e634f8d95ed30286cc6c0b4fd9e57d8b4ea27973715f19c4d18b`; 8912 refs, missing0/changed_crc0. Pristine config SHA `0e5b45440a32ac4e118f3e5ead8a5f31721694e5b6f2f238556777afd43c4c43`.

```text
Linux version 6.1.182-android14-11-gdd2874e8da55 (build-user@build-host) (Android (10087095, +pgo, +bolt, +lto, -mlgo, based on r487747c) clang version 17.0.2 (https://android.googlesource.com/toolchain/llvm-project d9f89f4d16663d5012e5c09495f3b30ece3d2362), LLD 17.0.2) #1 SMP PREEMPT Thu Nov 26 04:07:12 UTC 2026
```

- ZIP: `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/runtime-unlock/runs/android14-6.1/download/release-evidence/kernel.zip`
- ZIP SHA256: `ba7c264374db8e21f3b702c4be6eb2d3034e740010057e961d68d2316117931f`; unzip -tq PASS; Image ARM64 raw PASS.
- Literal commands/stdout/stderr/exit: `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/runtime-unlock/runs/android14-6.1/offline-commands.json`; fresh local QEMU: `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/runtime-unlock/runs/android14-6.1/qemu-local.log`.

### android15-6.6

- Common exact SHA: `3cd1706664f344d49a9e203497481f40873e7b92`; build orchestration `648ed4f8d119fc8db52aa54503985cf11fee671e`; [run 46250740850](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46250740850).
- Clang `clang-r510928` / LLD 18.0.0; pahole v1.25; LTO=thin, CRC=genksyms.
- Google stock.symvers SHA256 `99c16803f6de06c41f6b5997891f02d432ac12ebb566df9b65080ba4b2a96dbc`; 9593 refs, missing0/changed_crc0. Pristine config SHA `406525e0dccd67359a5dbae3adda0aba47f9d1c03008806cbfc74bee09f9e525`.

```text
Linux version 6.6.144-android15-8-g3cd1706664f3 (build-user@build-host) (Android (11368308, +pgo, +bolt, +lto, +mlgo, based on r510928) clang version 18.0.0 (https://android.googlesource.com/toolchain/llvm-project 477610d4d0d988e69dbc3fae4fe86bff3f07f2b5), LLD 18.0.0) #1 SMP PREEMPT Thu Nov 26 12:18:06 UTC 2026
```

- ZIP: `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/runtime-unlock/runs/android15-6.6/download/release-evidence/kernel.zip`
- ZIP SHA256: `988eb007c68ecb8f3bfb22e1cbf0f650667ad7fb54ad58a774ec9a035d3a377d`; unzip -tq PASS; Image ARM64 raw PASS.
- Literal commands/stdout/stderr/exit: `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/runtime-unlock/runs/android15-6.6/offline-commands.json`; fresh local QEMU: `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/runtime-unlock/runs/android15-6.6/qemu-local.log`.

### android13-5.15

- Common exact SHA: `7f10d301a2991079a8f0cdae012be88fd43f939c`; build orchestration `648ed4f8d119fc8db52aa54503985cf11fee671e`; [run 46252470668](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46252470668).
- Clang `clang-r450784e` / LLD 14.0.7; pahole v1.23; LTO=thin, CRC=genksyms.
- Google stock.symvers SHA256 `6e6e965f98b301371bbdf541b6537a2e3bd54c42efbb6d96225533ad59465f06`; 8714 refs, missing0/changed_crc0. Pristine config SHA `c89a49443feff6e5057fbc957c525009082d83c55430a0bf733a457124b0f513`.

```text
Linux version 5.15.223-android13-8-g7f10d301a299 (build-user@build-host) (Android (8508608, based on r450784e) clang version 14.0.7 (https://android.googlesource.com/toolchain/llvm-project 4c603efb0cca074e9238af8b4106c30add4418f6), LLD 14.0.7) #1 SMP PREEMPT Thu Nov 26 04:08:57 UTC 2026
```

- ZIP: `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/runtime-unlock/runs/android13-5.15/download/release-evidence/kernel.zip`
- ZIP SHA256: `698bf1d9ecc2a43c20a133c57a112940dfb50a56f2b39744769153c281d09c9a`; unzip -tq PASS; Image ARM64 raw PASS.
- Literal commands/stdout/stderr/exit: `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/runtime-unlock/runs/android13-5.15/offline-commands.json`; fresh local QEMU: `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/runtime-unlock/runs/android13-5.15/qemu-local.log`.

### android12-5.10

- Common exact SHA: `4c7c54d5282535632ad82a459d9a58e130a0452c`; build orchestration `e97f6d86843abd9992d7e2654a14789fc1237a63`; [run 46254097910](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46254097910).
- Clang `clang-r416183b` / LLD 12.0.5; pahole v1.19; LTO=thin, CRC=genksyms.
- Google stock.symvers SHA256 `340368dd2e6d0091f33727e097934d094c8b434c217188e7171f042193cbe3c0`; 7298 refs, missing0/changed_crc0. Pristine config SHA `c41d97c6ff2941ab6884632f11d3426e53ad2fadedea7de244ec566ce9941d59`.

```text
Linux version 5.10.272-android12-9-g4c7c54d52825 (build-user@build-host) (Android (7284624, based on r416183b) clang version 12.0.5 (https://android.googlesource.com/toolchain/llvm-project c935d99d7cf2016289302412d708641d52d2f7ee), LLD 12.0.5 (/buildbot/src/android/llvm-toolchain/out/llvm-project/lld c935d99d7cf2016289302412d708641d52d2f7ee)) #1 SMP PREEMPT Wed Nov 25 00:57:23 UTC 2026
```

- ZIP: `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/runtime-unlock/runs/android12-5.10/download/release-evidence/kernel.zip`
- ZIP SHA256: `cc4dc4c7d76121012f6a6f5b12cb4c59ffc9ed9466adc7641db7465c166dd1a1`; unzip -tq PASS; Image ARM64 raw PASS.
- Literal commands/stdout/stderr/exit: `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/runtime-unlock/runs/android12-5.10/offline-commands.json`; fresh local QEMU: `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/runtime-unlock/runs/android12-5.10/qemu-local.log`.

### android16-6.12

- Common exact SHA: `5a9b268fa91d4a7dd6501b35be8cd969e4cff1fd`; build orchestration `a831a83a743e3e7da1515e1ffe44d8ce58f45a9d`; [run 46258512776](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46258512776).
- Clang `clang-r536225` / LLD 19.0.1; pahole v1.25; LTO=none, CRC=gendwarfksyms.
- Google stock.symvers SHA256 `4c65c35b9e122a7280cda4872bfa8ec24139b2bb1ffcd7e0da7d44ba94e38b9b`; 10719 refs, missing0/changed_crc0. Pristine config SHA `485c4d05399b65e9ad24e183334bd37306542e4e3cbb7b99ee02dd5f74faa17f`.

```text
Linux version 6.12.97-android16-7-g5a9b268fa91d (build-user@build-host) (Android (14043575, +pgo, +bolt, +lto, +mlgo, based on r536225) clang version 19.0.1 (https://android.googlesource.com/toolchain/llvm-project b3a530ec6537146650e42be89f1089e9a3588460), LLD 19.0.1) #1 SMP PREEMPT Fri Nov 27 11:34:37 UTC 2026
```

- ZIP: `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/runtime-unlock/runs/android16-6.12/download/release-evidence/kernel.zip`
- ZIP SHA256: `50ce8676d9661f9f5079b5cde980df7ef53a2f211deec53888d493c62b8e72e6`; unzip -tq PASS; Image ARM64 raw PASS.
- Literal commands/stdout/stderr/exit: `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/runtime-unlock/runs/android16-6.12/offline-commands.json`; fresh local QEMU: `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/runtime-unlock/runs/android16-6.12/qemu-local.log`.

## Hạ tầng và các lỗi đã giữ bằng chứng

- 6.6 run46242211904 attempts1/2: APT HTTP503/connection, exit100 trước compile. Run46244231777: canonical HTTPS APT EAGAIN/select và timeout kéo dài, hủy riêng lượt hạ tầng sau24min; không gọi đây là lỗi kernel. Chuyển AOSP runner sang signed Ubuntu Azure HTTPS/IPv4, deadline, fail khi update lỗi; không dùng stale metadata hay unsigned packages.
- Run46246285921: build/ABI0/0 PASS; initramfs compile thiếu libc headers ARM64. Run46248758390: build/ABI0/0 PASS; QEMU host thiếu efi-virtio.rom, chưa boot kernel. Bổ sung dependency explicit libc6-dev-arm64-cross/ipxe-qemu và regression workflow fixture. Lượt cuối46250740850 PASS toàn tuyến.
- Pristine6.12 run46256341647 fail RUST=n; sửa pinned bindgen PATH + rustavailable; retry46257523067 PASS. Commit bed6b62 publish config trước immutable URL update tạo CI staging46258454500 FAIL checksum cũ; profile pin ở a831a83 khắc phục, ci-validate46258496798 PASS. Không bỏ test checksum.
- Lỗi bookkeeping helper và đường dẫn scratch đã sửa/lưu nguyên lỗi; không dùng helper lỗi làm chứng cứ PASS.

## 6.18 vẫn BLOCKED

- SUSFS upstream gki-android17-6.18 chưa có trong inventory đã ghi nhận; pahole legacy path của pin tools trả404. Không tạo patch/toolchain giả, không chạy lại hay đổi profile6.18.

## Local gates, bảo toàn và rollback

- PASS: Rust fmt/clippy -D warnings/13 tests --locked;34 multi-GKI;12 shell suites; ShellCheck/actionlint/YAML/bash/sh syntax/git diff --check. Test fixtures không thay thế qualification thật.
- Ace offline recheck: stock15615, WLAN3081, cellular2642/46 đều 0 missing/provider/drift; SELinux5/5, rfkill15/TIPC4, remaining330, raw Image/release/Kconfig/AK3 checksum/unzip PASS.
- Main local+remote `cd676aa08150c627de84796104ed4baa6aed00b6`; tag object `e02fe2a1eeb50d9a74523a4f60e630d4c8b7c78f` nguyên vẹn; [stable Release](https://github.com/Yuukarine/bakasu-gki-kernel/releases/tag/v1.0.0-ace3v-6.1.118).64 tệp bảo vệ và toàn bộ6 bảng CRC Google giữ nguyên SHA.
- Literal local gate record: `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/runtime-unlock/final-gates-exact.json`; Ace: `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/runtime-unlock/ace-final-recheck.json`; preservation: `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/runtime-unlock/preserved-final.json`.
- Cùng input replay: BASELINE exit1 (passive printk bị gate cũ chấp nhận), MODIFIED exit0 (từ chối passive, chấp nhận UAPI thật), ROLLBACK exit1; hash/mode khôi phục đúng baseline3e952c9. Đây là test hồi quy host gate, không phải thay thế QEMU thật.
- `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/test05-transaction/MODIFIED_FILE`
- `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/test05-transaction/DIFF_FILE`
- `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/test05-transaction/VERIFICATION.txt`
- `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/test05-transaction/ROLLBACK.sh`

## Bước tiếp theo

Phân phối năm bundle `ci-verified` cho thử máy thật theo đúng KMI; không gắn stable/flash tự động. 6.18 chỉ mở khi có SUSFS/toolchain native kiểm chứng được. Main stable Ace3V không bị thay thế.
