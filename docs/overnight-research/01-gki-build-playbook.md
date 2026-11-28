# 01 — Playbook GKI 6.1.118 / OnePlus Ace 3V

## Phạm vi và mức chứng minh

Baseline nghiên cứu: `f26f3f41e252406cd450d091fb559b1206d78645`, code TIPC
`9372f43b1cb77b2a44c911e3858535ef4d55a35b`; artifact test-05 thực tế từ
[run46146512176](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46146512176),
SHA256 `77c823cffaec54f47da3a18240ac2c7a2fc2376660122d204bf53679da62f0ef`.
PASS offline không đồng nghĩa đã thử 4G, gọi điện, DRM hoặc mọi app trên máy.
Đặc biệt TIPC là giả thuyết nguyên nhân mạnh có disassembly và loader policy,
chưa có kiểm thử gọi điện hậu flash để chứng minh hết chuỗi DSI0x1004.

## Bài học test-01 → test-05

| Giai đoạn | Bằng chứng / lỗi đã xác định | Bài học / cổng cần giữ |
|---|---|---|
| test-01 / nguồn AK3 | Logic tự unpack/KERNEL_FMT không tương đương API upstream; boot GKI v4 có thể không ramdisk | Dùng nguyên core osm0sis đã pin; `split_boot; flash_boot;`, không tự dd/repack. Kiểm tra ZIP thực tế, permissions tools, root entries, Image/SHA |
| Release và ABI trước test-02 | Chuỗi thiếu cuối `6`; kiểm toán baseline/cache và tập symbol cần phân biệt giao tập với toàn bộ stock | Đọc full banner từ Image thật; so exact UTS; stock15615 bắt buộc đủ, không bỏ missing_stock; provenance cache đúng source/toolchain |
| test-02 | Các provider first-stage trong vendor_boot không có trong bộ .ko rời; 181 rồi48 import thiếu bằng chứng | Phân tích VNDRBOOT/LZ4/newc trên host, trích export/CRC độc lập. Không điền CRC kỳ vọng thành bằng chứng provider; không MODULE_FORCE_LOAD |
| test-02 SELinux | Ghép manual một phần có thể báo manual nhưng rớt selinuxfs | Cổng strict SUSFS manual5/5, attr/current + context + access + status; fail từng dropped hunk |
| test-03 | Banner GitHub runner, timestamp không xác định | user=build-user/host=build-host/version1; timestamp UTC commit kernel; compiler trung thực; placeholder không thay full banner |
| test-04 | TOOLCHAIN_ID không chứng minh compiler: Image cũ UbuntuClang18.1.3/pahole1.25 | Pin AndroidClang17.0.2/r487747c + pahole1.23, kiểm origin/commit/binary version/hash trước make đầu; cache identity không dùng lại stock khác toolchain |
| test-04 BPF | Build thực đo42 stock CRC drift liên quan sk_psock sau bật BPF_STREAM_PARSER | Giữ cấu hình test-05 (n); không suy từ fragment tham khảo rằng bật là an toàn. Log build thất bại lưu ở artifacts/test04-transaction |
| test-05 | NICM library gọi socket AF_TIPC30; working có tipc/diag, test04 không; ROM TIPC4 export nằm trong protected list dù CRC khớp | KMI/CRC PASS chưa đủ module load: cần signature/protected-export/namespace/dependency/load-policy. Chỉ allow TIPC4 + rfkill15 có CRC thật, giữ330 còn lại |

Dẫn chứng chi tiết: `docs/test05-cellular-audit.md`,
`docs/test05-config-differences.tsv`, `docs/audits/test02.md`, PROGRESS lịch sử,
logs thật các transaction; không biến nhận định nguồn tham khảo thành bằng chứng
runtime trên PJF110.

## Chuỗi nguồn → artifact chuẩn

1. Pin OnePlus common `65c3035422d899d95bfde4e30dc426712ffe52f2`, modules
   `ce7f91fa81af835ce1b70abbd8aca4b876c924a3`; target exact
   `6.1.118-android14-11-o-gac2e718ebee6`.
2. Pin Clang/toolchain manifest và pahole; xác thực cache/source trước make.
   BORE=false; CONFIG_KPROBES=y, các cờ debug/security/signatures giữ nguyên.
3. Stock baseline15615 độc lập. ABI preflight dùng evidence Image đã có chỉ là
   coverage đầu vào; hậu build phải so full Module.symvers và Image thật.
4. Chụp pristine protected list trực tiếp `git show HEAD:android/abi_gki_protected_exports_aarch64`
   trước sửa. Chỉ bỏ15 rfkill+4 TIPC. So nội dung330 còn lại, không chỉ so số lượng.
5. Áp SUSFS/BakaSU đã pin; gate manual5/5. Kconfig olddefconfig không được drop
   fragment cốt lõi. Không chép cấu hình IKCONFIG đã bị upstream spoof để suy runtime.
6. Build kernel; lấy actual Image, embedded IKCONFIG, built/stock Module.symvers.
   ARM64 magic raw; full banner đủ release+compiler+timestamp; không dirty/+runner.
7. Ktool verify-kconfig PASS; stock15615 missing_stock=0 changed_crc=0;
   WLAN3081/16 + consumer2642/46: missing_provider=0 missing_symbol=0 changed_crc=0.
   Số46 không phải toàn bộ module của ROM. Bảng exports hiện có294 provider xuất
   symbol, không chứng minh mọi ROM module đều load được hay trusted-signature.
8. AK3 pinned core41f04bdb; root META-INF update-binary/updater-script,
   tools/ak3-core.sh,magiskboot,busybox có executable bit, anykernel.sh,Image;
   không .git/parent nesting. `unzip -tq`, SHA256, fixture bootv4 no ramdisk PASS.
9. Package-local chỉ sau kiểm chứng, ghi commit thực sự build và run ID, không
   đổi tên ZIP cũ rồi gắn tên build mới. Giữ nguyên mọi local-builds đã phát hành.

## Gia cố đã thực hiện trên nhánh research

Một cơ chế mới, không đổi bytes kernel: `--baseline-protected` cho
`scripts/prepare_rom_module_exports.py`. Cả apply và check-only đều fail nếu
phát hiện một dòng unrelated bị xóa, thay tên hoặc đổi whitespace. Baseline lấy
trực tiếp từ HEAD source; không so với tệp đã bị mutate. Workflow OnePlus bắt buộc
truyền baseline ở cả hai lần gọi. Test negative delete/substitute/whitespace,
không ghi khi lỗi, và idempotence đã chạy PASS.

Thí nghiệm cùng input real349+ROM exports: bản f26f3f4 chấp nhận xóa lén một
unrelated export; bản research từ chối trước ghi. Đây là regression có thể tái
hiện, khác với một patch ẩn root suy đoán.

## Các ranh giới không thể suy từ một cổng

- Export/CRC không chứng minh signature tin cậy, module layout không versioned,
  DSI handshake, QSEE, GPU, ngân hàng/anti-cheat hay DRM.
- Taint O/E/S/W không phải giấy phép xóa dấu trạng thái nhân; không đổi signature
  config hoặc struct module chỉ để làm detector yên.
- VFS/procfs/SELinux hook thay đổi layout/inlines cần full build+CRC+runtime;
  nhánh khác báo GKI-compatible không đủ bằng chứng cho OnePlus source này.
- Chỉ runtime trial có kiểm soát mới nghiệm thu cellular. Phiên này không flash,
  không reboot, không tác động persist, không đổi userspace/module trên máy.
