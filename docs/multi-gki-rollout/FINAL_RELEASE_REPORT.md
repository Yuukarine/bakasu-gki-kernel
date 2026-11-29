# Báo cáo phát hành và qualification multi-GKI — 2026-11-29

## Kết quả thực tế

**Ace 3V test-05 đã phát hành stable. Sáu nhánh AOSP đều BLOCKED; chưa có
artifact AOSP ci-verified và chưa có QEMU AOSP PASS.** Chiến dịch đã xử lý đủ
bốn pha và sáu nhánh theo thứ tự; trạng thái hoàn tất chiến dịch không có nghĩa
mọi nhánh đã build thành công. Không hạ gate để đổi kết quả này.

## Phase A — stable Ace 3V

- Main/tag commit: `cd676aa08150c627de84796104ed4baa6aed00b6`.
- Annotated tag: `v1.0.0-ace3v-6.1.118`.
- CI main [46216622147](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46216622147): PASS.
- [GitHub Release](https://github.com/Yuukarine/bakasu-gki-kernel/releases/tag/v1.0.0-ace3v-6.1.118)
  đã đính kèm ZIP nguyên bản và `.sha256`; digest trên GitHub khớp bản local.
- Artifact build gốc: [46146512176](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46146512176), source orchestration `f26f3f41e252406cd450d091fb559b1206d78645`.
- Runtime 4G + gọi thoại + Wi-Fi: **chủ máy xác nhận**, được pin vào đúng Image;
  không trình bày như một phép đo ADB mới. Chỉ PJF110 / ColorOS16 / `6.1.118-android14-11-o`.
- ZIP: `/home/yuukari_ne/My-Project/custom-phone/kernel-build/local-builds/test-05/ace3v-ak3-test-05.zip`
- SHA256: `77c823cffaec54f47da3a18240ac2c7a2fc2376660122d204bf53679da62f0ef`.

## Phase B/C — ma trận 7 target

Số baseline AOSP là số ELF exports có CRC thật trong ABI reference Google tại
exact source SHA (STG cho6.1+, XML cho5.10/5.15), không phải số candidate exports.
`N/A` nghĩa chưa đo được, tuyệt đối không thay bằng0. Toolchain AOSP trong bảng
là pin yêu cầu; chỉ6.1/6.6 đã vượt toolchain trên Actions; pahole6.12 đã chạy host.

| Target / upstream | Common SHA | Clang / pahole | ABI reference và kết quả | QEMU thật | Trạng thái / nguyên nhân | Run qualification | SHA256 AK3 |
|---|---|---|---|---|---|---|---|
| Ace3V 6.1.118 / OnePlus | `65c3035422d899d95bfde4e30dc426712ffe52f2` | r487747c17.0.2 /1.23 | stock15.615 + WLAN3.081 + cellular2.642/46: missing=0,CRC=0 | N/A; runtime chủ máy xác nhận | **stable**, bản gốc không đổi | build46146512176; CI46216622147 | `77c823cffaec54f47da3a18240ac2c7a2fc2376660122d204bf53679da62f0ef` |
| android12-5.10 | `4c7c54d5282535632ad82a459d9a58e130a0452c` | r416183b 12.0.5 / v1.19 | 7,298 enrolled; missing/CRC=N/A | NOT_RUN (job skipped) | **BLOCKED**: SUSFS no-log không tương thích; source/readiness chặn | [46219740678](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46219740678) | Không có artifact |
| android13-5.15 | `7f10d301a2991079a8f0cdae012be88fd43f939c` | r450784e 14.0.7 / v1.23 | 8,714 enrolled; missing/CRC=N/A | NOT_RUN (job skipped) | **BLOCKED**: SUSFS no-log không tương thích; source/readiness chặn | [46219680910](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46219680910) | Không có artifact |
| android14-6.1 | `dd2874e8da554a477f07d28d622ef621f6a3dc6c` | r487747c 17.0.2 / v1.23 | 8,912 enrolled; missing/CRC=N/A | NOT_RUN (job skipped) | **BLOCKED**: SUSFS_LOGI_RL: compile thất bại | [46217722232](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46217722232) | Không có artifact |
| android15-6.6 | `3cd1706664f344d49a9e203497481f40873e7b92` | r510928 18.0.0 / v1.25 | 9,593 enrolled; missing/CRC=N/A | NOT_RUN (job skipped) | **BLOCKED**: SUSFS no-log không tương thích; source/readiness chặn | [46219032542](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46219032542) | Không có artifact |
| android16-6.12 | `5a9b268fa91d4a7dd6501b35be8cd969e4cff1fd` | r536225 19.0.1 / v1.25 | 10,719 enrolled; missing/CRC=N/A | NOT_RUN (job skipped) | **BLOCKED**: SUSFS no-log không tương thích; source/readiness chặn | [46219595504](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46219595504) | Không có artifact |
| android17-6.18 | `531718cea1e32dd7cc6c91731f0f6a07c8aae153` | r596125 22.0.2 / chưa qualified | 10,029 enrolled; missing/CRC=N/A | NOT_RUN (job skipped) | **BLOCKED**: Chưa có SUSFS6.18; legacy pahole path404 | [46219795653](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46219795653) | Không có artifact |

### Bằng chứng nguồn và log

- 6.1: enrollment pristine config [46217367210](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46217367210) PASS.
  Build thật chạy compiler rồi dừng ở `fs/susfs.c:78:2` và `155:2`:
  `error: call to undeclared function 'SUSFS_LOGI_RL'; ISO C99 and later do not support implicit function declarations`.
- 6.6: enrollment [46218613412](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46218613412) PASS;
  cổng mới chặn trước compile:
  `AOSP STACK: FAIL: upstream SUSFS no-log build unsupported: missing disabled macro(s): SUSFS_LOGI_RL`.
- 6.12/5.15/5.10: tải trực tiếp `kernel_patches/fs/susfs.c` tại từng SUSFS SHA đã pin;
  cùng định nghĩa `_RL` chỉ có khi ENABLE_LOG bật, thiếu fallback khi tắt. Host guard
  trả exit1, không thay byte nguồn, sau đó workflow readiness từ chối profile BLOCKED.
  Đây **không** được ghi là đã build Image hoặc đo ABI/QEMU.
- 6.18: Google common/manifest/superproject thực sự có nhánh. Không tuyên bố nhánh
  chưa tồn tại hoặc KMI đã đóng băng. SUSFS API chưa có `gki-android17-6.18`;
  build-tools pin không có `linux-x86/bin/pahole`, constants đã chuyển sang Bazel.
- Pin và latest6.1 SUSFS đều được kiểm tra: cùng lỗi no-log. Không bật ENABLE_LOG,
  không chèn sửa C để né ràng buộc bảo toàn. Dry-run patch sạch không đồng nghĩa
  compile thành công; thêm guard sau lỗi thực tế thay vì tiếp tục tạo artifact giả.
- HTTP429 tải nguồn đã retry bằng nguồn dự phòng và query khác. Mọi target file
  trong năm dry-run đã tải đầy đủ trước khi ghi git-apply PASS; không gọi lỗi tải
  thiếu file là lỗi patch. Tên symbol đơn thuần không được dùng làm bằng chứng CRC.
- Cấu hình enroll6.1/6.6 là `make gki_defconfig` trên Google pristine với compiler
  đúng pin, **không phải .config production tải từ Google**. Recipe cho LTO_NONE
  khác Golden ThinLTO: gate đối chiếu giữ nguyên; cần qualify recipe Kleaf/config
  canonical, không sửa baseline theo candidate để ép PASS.

Chi tiết source URLs/SHA256, macro preflight, failed step, skipped QEMU, build head
và trích log: [QUALIFICATION_RESULTS.json](QUALIFICATION_RESULTS.json).
Provenance CRC độc lập: `configs/abi/gki/*/provenance.json`.

## Phase D — kiểm chứng và bảo toàn

- Rust fmt, clippy --all-targets --locked -D warnings,12 unit tests và release build: PASS.
-23 tests multi-GKI,12 shell suites; fixture bootv3/v4 x raw/gzip/lz4/legacy x6 OEM
  x6 KMI; sh/bash syntax, ShellCheck, actionlint, YAML, git diff --check: PASS.
- Reopen ZIP test05, `sha256sum -c`, `unzip -tq`, raw ARM64 Image, embedded IKCONFIG
  đúng tệp đối chiếu và release chính xác `6.1.118-android14-11-o-gac2e718ebee6`: PASS.
- Full stock table15.615: missing_stock=0 changed_crc=0. WLAN3.081/16 và cellular
  2.642/46: missing_provider=0 missing_symbol=0 changed_crc=0, chạy lại cả với
  exports phục hồi trực tiếp từ Image. Không nhầm359 exports module với symbol mất.
- Giữ349 pristine protected entries trừ đúng rfkill15/TIPC4, còn330 byte-exact;
  SELinux manual5/5 từ log thật của bản gốc. Không thay C/Kconfig/2 anykernel.sh,
  Clang17/pahole1.23/KPROBES=y, debug flags hay test01..05/baseline/debug.
- Stable policy chỉ chấp nhận đúng test05 ZIP + Image/runtime pin; AOSP bị từ chối
  Stable kể cả đưa runtime JSON vào. Fixture policy cùng input: BASELINE
  `AOSP stable accepted` exit0; MODIFIED `AOSP stable rejected: Stable is reserved for runtime-accepted Ace3V test-05` exit1;
  ROLLBACK `AOSP stable accepted` exit0. Hash/mode pristine khôi phục; patch dựng lại
  đúng source copy; MODIFIED_FILE vẫn chứa bản thay đổi.
- Code qualification commit `eec4ca54fb8c7fb39f260a2bd09570ab7e95a7a8`:
  [CI46219994134](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46219994134) PASS.
  Commit báo cáo sau đó chỉ cập nhật tài liệu; run validation cuối được ghi thêm ở checkpoint và đầu ra bàn giao.
- Không merge kiến trúc/không mở PR sẵn phát hành vì6.1 chưa qualify. Giữ
  `feat/multi-gki-architecture`, main/tag stable độc lập; không force push/xóa lịch sử.
- Đã dọn nguồn/tệp tạm, chỉ giữ `.tmp/sim_baseline/` và `.tmp/sim_debug/` theo yêu cầu;
  local-builds nguyên vẹn. Git status sạch sau commit báo cáo. Không adb/fastboot/flash.

## Bước tiếp theo, không nới gate

1.5.10/5.15/6.1/6.6/6.12: đợi/pin upstream SUSFS có fallback no-log đầy đủ hoặc
   một thay đổi phạm vi C được phê duyệt riêng; kiểm lại diff, compile và0 CRC thật.
2. Hoàn thiện provenance config Google canonical/Kleaf đúng exact revision và
   toolchain; hash enroll độc lập, review mâu thuẫn LTO với shared Golden Stack.
3.6.18: qualify tool resolver Bazel (bao gồm pahole/Rust nếu cần) và SUSFS6.18
   chính chủ; không dùng patch6.12 thay thế hoặc bịa pin.
4. Sau khi source thực sự compatible: chạy build→full Google KMI0 missing/CRC→
   QEMU init/KSU/SUSFS thật, không panic/warnings→AK3 ZIP; chỉ lúc ấy mới cấp
   beta/ci-verified và đăng kèm SHA256, profile/source/ABI provenance, QEMU log.
5. Cộng đồng Xiaomi/RedMagic/Lenovo xác nhận exact KMI/generation/page size và
   runtime riêng từng máy; không kế thừa nhãn stable của PJF110. Chưa có gói AOSP
   đủ gate để gửi test máy trong chiến dịch này.

## Tệp giao dịch đã xác minh

Cùng bộ4 role từ các lượt trước, bổ sung ledger và giữ bản ghi cũ tại artifacts/multi-gki-rollout/previous-roles/:
- `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/test05-transaction/MODIFIED_FILE` (tar source)
- `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/test05-transaction/DIFF_FILE` (git patch)
- `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/test05-transaction/VERIFICATION.txt` (JSON lệnh/stdout/stderr/exit/hash)
- `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/test05-transaction/ROLLBACK.sh` (executable, baseline nhúng, nhận thư mục copy)

`autoskills` và `findskills` đã gọi nhưng command-not-found127; đã nạp project
BakaSU GKI skill và thực thi các gate tương đương. Không coi tool thiếu là PASS.
