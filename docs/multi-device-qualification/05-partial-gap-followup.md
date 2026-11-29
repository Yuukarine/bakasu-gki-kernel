# Tiếp nối af6be6a — CHƯA RELEASE

## 6.18: PARTIAL, không đổi nhãn pristine thành SUSFS-qualified

Tái sử dụng build native thật **46265263820**: 10.029 Google symbols 0 missing /
0 CRC drift, control init sạch, active SUSFS probe **từ chối** pristine.
Image pristine SHA256 `23577b87a418ba5df2146891b105f3da5620cbefbe82a8ef00c3218bcfbf8570`.
Không có ZIP KSU/SUSFS6.18 qualified; không có SHA256 ZIP để bàn giao.

Đã khôi phục đúng common `531718cea1e32dd7cc6c91731f0f6a07c8aae153`,
SUSFS `936738f95f99304812a1a6056ee89a30edefb247`, BakaSU
`cac1e79355ef451539f5c5ba9dc2bda1c64069de`. Chạy thực tế
`git apply --reject 50_add_susfs_in_gki-android16-6.12.patch` trên bản sao:
**exit1**, 8 đường dẫn có reject, lưu nguyên hunk trong
`evidence/partial-gaps/618-port-rejections.json`, log trong `618-apply-trial.json`.
Không đưa các hunk đã apply rời rạc vào pipeline production.

Các điểm phải port trước khi được build/ABI/QEMU qualification:

| Điểm mã | Xung đột quan sát | Điều kiện sửa đúng |
|---|---|---|
| `fs/namespace.c`, `fs/mount.h` | Native dùng XArray `mnt_id_xa`, counter `u64`; allocator SUSFS cũ còn gọi `ida_alloc_min(&mnt_id_ida,...)`, `atomic64_read(&mnt_id_ctr)` | Thiết kế ownership/free theo XArray, không tái dùng ID rồi xóa entry của mount khác; unique-ID không trùng trong statmount/listmount |
| `fs/namespace.c` | SUSFS sao chép `INIT_LIST_HEAD`/`mnt_umounting`; native đã dùng `hlist`, bỏ member cũ | Không chép nguyên allocator6.12; giữ lifetime/hash/list native |
| `fs/namei.c` | `lookup_one_qstr_excl`, `d_revalidate`, create/excl negative-dentry flow đổi | Port nhánh lookup normal/RCU với reference cleanup đúng, không drop hook |
| `fs/readdir.c` | Native `ctx.count`, `fd_empty`, `FILLDIR_FLAG_NOINTR`; callback/member cũ không còn tương ứng | Giữ semantics signal/user-write native và inode refs của SUSFS |
| `fs/open.c`, `fs/stat.c` | readlink/statx có flow mới; native `bdev_statx` override | Giữ cleanup cached-link, block-device statx; không thay bằng thân hàm cũ |
| `mm/memory.c` | Hunk cũ kiểm `vma` ngay khi còn NULL trước `get_user_page_vma_remote`; native ptshare/GUP flow đổi | Kiểm sau khi có VMA, unpin/release đúng; hook không được thành no-op |
| `fs/Makefile`, `security/selinux/hooks.c` | Hunk integration/declaration không khớp | Reconcile đủ khai báo/hook, không bỏ SELinux surface |

Các anchor **line trên cây pristine**, hash từng file và exact SHA được ghi trong
`evidence/partial-gaps/618-api-audit.json` (không dùng số dòng bản partial làm số dòng upstream).
`include/linux/mount.h` còn KABI reserve, nhưng có reserve **không chứng minh** CRC
sẽ sạch. Chưa có integrated compile nên không bịa symbol/CRC drift cụ thể, cũng
không khẳng định zero-drift port là bất khả thi. No-log fallback đã được sửa và
kiểm signature `do {} while (0)` trên bản sao; không bật log để lách lỗi.
Bước kế tiếp còn thực sự chưa làm xong: port các lifetime/API trên, build stack,
đối chiếu nguyên baseline10029, QEMU active/negative, rồi mới đóng gói.

## Pixel: baseline firmware thật, giới hạn biến thể rõ ràng

- Pixel7 **panther**, `CP1A.260405.005`, OTA Google chính chủ.
- Pixel8 **shiba**, `CP1A.260505.005`, OTA Google chính chủ.
- Đều có stock `boot` v4 **ramdisk0**, **lz4-legacy**, KMI android14-6.1.
  Không suy KMI từ tên thế hệ thiết bị. Stock kernel6.1.145; candidate đã build
  tại46263541526 là6.1.182 cùng KMI android14-11.
- Đã trích boot,system_dlkm,vendor_dlkm,vendor_boot,vendor_kernel_boot; xác minh
  SHA256 từng operation và SHA256 partition theo full OTA manifest. Đã stream
  toàn bộ hai archive (2.916.461.483 và2.996.713.333 bytes) và khớp chính xác SHA256
  công bố Google; không lưu ZIP lớn sau khi hash.
- Inventory chứa hash/vermagic/path của **mọi** `.ko` trong các partition đã chọn.
  Pixel7:591 module/34555 imports. Pixel8:651 module toàn inventory, **331 module/
  20027 imports cho boot4K**; 315 module recovery16K và5 vendor module `16k-mode`
  được lưu nhưng không tính vào closure4K. Không xóa mismatch16K rồi gọi toàn bộ
  firmware PASS. Các biến thể16K cần build/qualification riêng.
- Resolver đối chiếu cả export của firmware modules đúng biến thể và **built.symvers
  thật** của candidate; mọi provider tồn tại phải cùng CRC kỳ vọng. Import vmlinux
  không được thỏa bằng module16K. Các fixture âm kiểm missing, drift, conflicting
  provider, alternate provider/consumer, duplicate và inventory bị cắt.
- Parent kernel build/GoogleABI/QEMU/AK3 đã qualification thật; workflow mới
  `qualify-pixel-consumers` tải **đúng artifact parent**, chạy lại đầy đủ5 gate,
  boot QEMU mới và consumer gate. Đây là **tái sử dụng build đã xanh**, không tuyên
  bố một build kernel mới hoặc thử modem/camera Tensor trên QEMU.
- Descriptor ở `profiles/pixel/qualified/`, metadata/TSV ở
  `configs/abi/pixel-public/`. Discovery Tensor/android-gs cũ vẫn BLOCKED cho
  phạm vi chưa được qualification; profile firmware4K mới không tuyên bố phần
  cứng Pixel đã chạy ổn định. AOSP consumer CRC closure0/0 không tự chứng minh
  đủ semantics Tensor, AVB/SPL hay khả năng boot thực trên máy.

## OnePlus12/12R: BLOCKED vì chưa có baseline OTA hợp lệ tải được

Đã chọn CPH2581EU/SM8650 và CPH2609EU/SM8550, có nguồn OnePlusOSS đã ghim.
Không lấy allowlist Ace3V, không bỏ `baseline_protected`, không build rồi gọi
consumer0/0 khi chưa có module OTA tương ứng.

- OxygenUpdater app open-source dùng API **v2.10**. `devices/all`200 xác nhận
  device128 (12EU),131 (12REU). `updateMethods/128`, `/131` sau retry403;
  `mostRecentUpdateData/{128,131}/{1,2}`403 body trống. Lần trước131 có522.
- API repair chính chủ `storeapi-na.oneplus.com/.../find-phone-models`:
  DNS `NameResolutionError`; trang service OnePlus timeout. Không biến lỗi truy
  cập này thành khẳng định OnePlus không có OTA công khai ở nơi khác.
- Telegram public post `https://t.me/ryu_discussion/641568` dẫn CPH2609
  `16.0.5.702(EX01)` tới CDN Oplus. Embed tải200; changelog CDN206. Link công khai
  `component-ota-sg.allawnos.com/downloadCheck` trả HTTP200 nhưng JSON
  **`responseCode:2306, body:null`** — không phải archive ZIP/payload để enroll.
  Không sửa/chế tham số link ký, không dùng firmware mirror không rõ provenance.
- Trạng thái hai target: **0 module đã enroll, ABI chưa chạy, không Image/ZIP
  mới và không run build giả**. Cần link full OTA chính chủ còn hiệu lực, xác minh
  payload/partition và mapping exact source/toolchain, trích stock+consumer rồi
  mới allowlist export có consumer và qualification thật.

Bằng chứng truy cập/port là dữ liệu chẩn đoán, không phải bằng chứng CI PASS.
