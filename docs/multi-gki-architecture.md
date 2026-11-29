# Kiến trúc multi-GKI — baseline `eeab3cd` / test-05

## 1. Ranh giới và profile

Nhánh triển khai: `feat/multi-gki-architecture`, tách từ `eeab3cd`.
Profile là JSON thuộc tập con YAML: parser stdlib đọc đúng cấu trúc, không cần
thực thi shell từ cấu hình. `scripts/gki_profiles.py` dùng chung cho build và release.

| Tuyến | Profile | Nguồn / compiler / pahole | Trạng thái |
|---|---|---|---|
| Oplus | `profiles/oplus/ace3v-6.1.118.yaml` | OnePlus common `65c3035`, Clang17 r487747c, pahole1.23 | Stable test-05; runtime do chủ máy xác nhận, hash pin |
| AOSP | `profiles/gki/android12-5.10.yaml` | Google common `4c7c54d`, Clang12 r416183b, pahole1.19 | BLOCKED: SUSFS no-log thiếu fallback macro |
| AOSP | `profiles/gki/android13-5.15.yaml` | Google common `7f10d30`, Clang14 r450784e, pahole1.23 | BLOCKED: SUSFS no-log thiếu fallback macro |
| AOSP | `profiles/gki/android14-6.1.yaml` | Google common `dd2874e`, Clang17 r487747c, pahole1.23 | BLOCKED: compile thật lỗi SUSFS_LOGI_RL |
| AOSP | `profiles/gki/android15-6.6.yaml` | Google common `3cd1706`, Clang18 r510928, pahole1.25 | BLOCKED: SUSFS no-log thiếu fallback macro |

| AOSP | `profiles/gki/android16-6.12.yaml` | Google common `5a9b268`, Clang19 r536225, pahole1.25 | BLOCKED: SUSFS no-log thiếu fallback macro |
| AOSP | `profiles/gki/android17-6.18.yaml` | Google common `531718c`, Clang22 r596125, pahole chưa qualified | BLOCKED: chưa có SUSFS branch, toolchain Bazel chưa qualified |

Các SHA đầy đủ nằm trong profile, cùng SHA `kernel/superproject` gốc. Đã đối
chiếu `build.config.common`, `build.config.constants`, `Makefile` tại các commit
Google và đọc `AndroidVersion.txt`; chạy **binary pahole host thật** từ đúng
build-tools để xác nhận phiên bản. Lỗi thiếu `libc++.so` khi tách riêng binary
được xử lý bằng thư viện đúng commit; không dùng pahole của distro thay thế.

Nguồn AOSP:
- https://android.googlesource.com/kernel/manifest/+/refs/heads/common-android14-6.1/default.xml
- https://android.googlesource.com/kernel/superproject/+/refs/heads/common-android14-6.1/
- https://android.googlesource.com/kernel/common/+/dd2874e8da554a477f07d28d622ef621f6a3dc6c/build.config.constants

Không lấy repo orchestration WildKernels làm kernel `common`. Không đưa patch
Oplus, Faster SDP, rfkill/TIPC exceptions hoặc consumer baseline Ace3V sang AOSP.
Không áp chéo SUSFS giữa KMI. Năm nhánh 5.10..6.12 đã có pin và dry-run patch sạch;
qualification vẫn BLOCKED vì thiếu macro khi tắt log. Host gate không sửa C hay
bật log để né lỗi. 6.18 chưa có SUSFS tương ứng, không bịa SHA.

## 2. Năm gate và đường chạy

1. **Toolchain/version**: sparse-fetch commit toolchain chính xác; kiểm tra
   clang/LLD/pahole runtime và số compiler trong IKCONFIG. Raw ARM64 magic,
   release bằng tuyệt đối, full banner thật, timestamp commit và build-user@build-host.
   Không chấp nhận `-dirty`, `+` hoặc banner runner.
2. **ABI/KMI**: `ktool verify-abi` kiểm tra toàn bộ baseline, không chỉ intersection.
   Google baseline CRC từ STG/XML ELF exports **và config hash** phải enroll URL/SHA/count trong
   profile; không tự lấy candidate làm baseline. Oplus chạy thêm hai bộ imports,
   kiểm tra byte-exact pristine protected list và danh sách 330 còn lại. Profile
   Oplus mới thiếu consumer/protected evidence không hợp lệ, không có Stable.
3. **Kconfig safety**: gọi lại gate ktool hiện có (không bỏ fragment), cộng compiler
   capability/version và so khớp các cờ struct/KMI với baseline. BPF_STREAM_PARSER
   bị cấm trên Ace3V; ở AOSP phải giữ bằng baseline Google chứ không tắt mù.
   `CONFIG_MODULE_FORCE_LOAD` luôn cấm. IKCONFIG nhúng phải bằng config kiểm tra.
4. **Boot smoke**: job `qemu-arm64` phụ thuộc job build; package phụ thuộc cả hai.
   Static PID1 ARM64 + initramfs tối thiểu được cross-compile trên host. QEMU cần
   init hoàn tất, KSU/SUSFS khởi tạo, poweroff thành công, không panic/oops/warning.
   Banner đơn lẻ hoặc timeout không phải PASS. Log KSU/SUSFS bị tắt sẽ **chặn**,
   không giả lập thành công; cần bổ sung read-only verifier API đúng upstream khi
   qualify stack đó. Oplus không áp QEMU thay máy thật: report ghi rõ N/A và
   Stable vẫn đòi evidence runtime đúng hash Image.
5. **AK3**: giữ nguyên hai `anykernel.sh` đã nghiệm thu. Pinned upstream core
   dùng biến **UPPERCASE**, `split_boot`/`flash_boot`, magiskboot repack sở hữu
   compression/header của boot gốc. Không thêm dd/parser/repack tự chế trên máy.
   Host `--stock-boot` chỉ kiểm tra v3/v4, bounds, raw/gzip/lz4 (cả lz4 legacy),
   không sửa ảnh gốc. ZIP bắt buộc có busybox/magiskboot/core/update-binary/Image,
   executable modes, SHA256 và không `.git/`. Gate release pin SHA core thực tế.

`verify_build_profile.py` thực thi gate và xuất bundle `report.json`, file bằng
hash, lệnh/stdout/stderr/exit code. `recheck_release.py` xác minh hash rồi **chạy
lại** các gate trên bundle, không nhận boolean PASS do caller truyền vào.

## 3. Bảo toàn Ace3V

Workflow OnePlus giữ nguyên tất cả lệnh clone/tích hợp/make/clang, metadata,
SELinux manual5/5, rfkill15, TIPC4, 330 protected exports và hai lần
`baseline_protected`. Chỉ thêm kiểm tra profile khớp input hiệu lực trước build,
và gate/bundle sau bước đóng gói. Các kernel script và các artifact test-01..05
không đổi. Matrix legacy 6.1.141 chưa có profile/evidence sẽ không được workflow
release tự nâng lên Stable.

Thông số test-05: release `6.1.118-android14-11-o-gac2e718ebee6`,
KPROBES=y, BORE=false, toolchain r487747c + pahole1.23, stock15.615,
WLAN3.081/16 module, cellular2.642/46 module, missing/provider/CRC đều0.
Profile khóa hash config **reference test-05 đã qua ABI**; không gọi đó là
config stock chưa sửa. Bảo toàn KMI dựa trên cả baseline symvers thật lẫn
các consumer độc lập.

## 4. Chính sách Release

`release-profile.yml` chỉ nhận run `workflow_dispatch` thành công của build-gki
hoặc build-oneplus. Checkout đúng headSha, tải đúng artifact `release-evidence`,
rebuild verifier, hash-check và chạy lại gate trước publish. Chỉ job publish có
`contents:write`, dùng environment `production`; không force-push/đổi lịch sử.

- `beta` / `ci-verified`: đủ năm gate và baseline được enroll, chưa xác nhận máy thật.
- `stable`: chỉ Ace3V test-05 không đổi ZIP, kèm runtime do chủ máy xác nhận và
  pin đúng Image. AOSP bị từ chối Stable ngay cả khi có runtime JSON; không
  suy luận runtime từ QEMU/CRC. Bằng chứng ở docs/multi-gki-rollout/ace3v-test05-runtime.json.
- Report/hash không thay thế chữ ký độc lập. Ranh giới tin cậy là commit đã review
  và artifact cùng run GitHub Actions; không nhận bundle upload tùy ý để publish.

## 5. Lộ trình thử AOSP android14-6.1 trước Release

1. Chọn **đúng revision Google/vendor cần cho máy thử**, không tự cho rằng latest
   6.1.182 dùng được trên mọi máy 6.1.118. Profile hiện ghim đầu nhánh khi khảo sát;
   muốn target 6.1.118 phải thêm profile/tag Google cùng baseline tương ứng.
2. Enroll `baseline_url`, `baseline_sha256`, `config_url`, `config_sha256`,
   `stock_symbols` từ Google GKI matching KMI/generation/toolchain; review cả
   symbol list/trim. Không dùng bảng Oplus hoặc build candidate làm baseline.
3. Review BakaSU/SUSFS đúng commit/nhánh, thử patch sạch và đặt `qualified=true`
   sau khi xác minh nguồn; 5.10/5.15/6.6 cần pin riêng, không tái dùng patch6.1.
4. Dispatch `build-gki.yml` với profile `android14-6.1`: build → zero ABI drift →
   **QEMU thật** → package → năm gate. Overlay QEMU cũng phải giữ tương thích
   config/ABI baseline; nếu thêm driver làm drift thì dừng, không nới CRC.
5. Phát hành thử `ci-verified`/`beta`, xác nhận runtime riêng trên từng máy,
   ghi báo cáo runtime đúng Image hash để review tương thích; AOSP vẫn không
   được nâng Stable trong chính sách rollout này.

Đã dispatch enrollment và qualification thật: 6.1 compile thất bại, 6.6 source
gate thất bại; các nhánh còn lại bị readiness chặn với nguồn chứng minh. Chưa có
QEMU AOSP PASS hay artifact ci-verified. Xem multi-gki-rollout/FINAL_RELEASE_REPORT.md.
Fixture boot/header/package không phải chứng cứ QEMU hoặc runtime máy thật.

## 6. Tệp thay đổi và kết quả nghiệm thu cục bộ

- `profiles/oplus/ace3v-6.1.118.yaml`, `profiles/gki/android{12-5.10,13-5.15,14-6.1,15-6.6,16-6.12,17-6.18}.yaml`:
  profile/pins/contract; không có binary.
- `scripts/gki_profiles.py`, `verify_profile.py`, `verify_build_profile.py`,
  `recheck_release.py`: schema, năm gate, hash binding, phân loại Release.
- `scripts/prepare_profile_sources.py`, `integrate_gki_stack.py`, `build_gki.sh`:
  tuyến AOSP, khóa nguồn/toolchain, cấm patch Oplus.
- `scripts/inspect_boot_payload.py`, `package_anykernel.sh`: preflight boot và AK3.
- `scripts/make_qemu_initramfs.sh`, `qemu_arm64_smoke.sh`, `verify_qemu_log.py`,
  `configs/qemu_arm64.fragment`, `tests/fixtures/qemu_init.c`: job ARM64 QEMU.
- `.github/workflows/{build-gki,build-oneplus,ci-validate,release-profile}.yml`:
  điều phối build → QEMU → package → release; OnePlus chỉ thêm gate.
- `tests/test_multi_gki.{py,sh}`, `tests/test_anykernel.sh`: 23 test multi-GKI,
  thêm busybox bắt buộc trong fixture ZIP; giữ nguyên regression cũ.
- Tài liệu này và `PROGRESS.md`: kiến trúc, tiến độ, lộ trình qualification.

**PASS cục bộ:** Rust fmt/clippy/12 unit tests; sh/bash syntax; ShellCheck;
actionlint; YAML; toàn bộ12 shell suites, gồm23 test multi-GKI; diff --check.
Artifact test-05: stock15.615, WLAN3.081, cellular2.642 đều missing/drift0;
330 protected giữ nguyên. Mọi tệp test-01..05/baseline/debug và kernel/AK3 script
được đối chiếu hash. Mọi step OnePlus cũ giữ nguyên giá trị YAML và thứ tự.
CI source eec4ca5: 46219994134 PASS; main stable:46216622147 PASS.
Pristine make gki_defconfig đã enroll thật cho6.1/6.6; không gọi đó là config
production Google. Recipe LTO_NONE khác Golden ThinLTO vẫn bị gate chặn, không
chỉnh baseline theo candidate để tạo PASS. Bảng kết quả thật gồm mọi run lỗi nằm
trong multi-gki-rollout/QUALIFICATION_RESULTS.json.
