# android16-6.12: điều tra CRC ở đúng SHA

## Bằng chứng, không suy luận từ tên struct

- Google common `5a9b268fa91d4a7dd6501b35be8cd969e4cff1fd`; run cũ `46232244117`: 10.719 reference exports, 20 missing / 10.699 changed CRC.
- [gki_defconfig](https://android.googlesource.com/kernel/common/+/5a9b268fa91d4a7dd6501b35be8cd969e4cff1fd/arch/arm64/configs/gki_defconfig): RUST=y (59), GENDWARFKSYMS=y (120), ASHMEM=y (665), ANDROID_BINDER_IPC_RUST=m (705), ANDROID_WRAPFD=y (709).
- [kernel/module/Kconfig](https://android.googlesource.com/kernel/common/+/5a9b268fa91d4a7dd6501b35be8cd969e4cff1fd/kernel/module/Kconfig):188–194: GENDWARFKSYMS phụ thuộc !LTO. [init/Kconfig](https://android.googlesource.com/kernel/common/+/5a9b268fa91d4a7dd6501b35be8cd969e4cff1fd/init/Kconfig):2018–2026: Rust+MODVERSIONS cần GENDWARFKSYMS; Rust+BTF cần !LTO. Ép ThinLTO đã đổi cơ chế CRC sang GENKSYMS và làm mất Rust/ashmem/wrapfd exports.
- Kernel/build exact pin `8eaf234d68766e91ec331a09ef35eece009a3657`: [_setup_env.sh:127](https://android.googlesource.com/kernel/build/+/8eaf234d68766e91ec331a09ef35eece009a3657/_setup_env.sh) xuất KBUILD_GENDWARFKSYMS_STABLE=1; [kleaf/constants.bzl:53](https://android.googlesource.com/kernel/build/+/8eaf234d68766e91ec331a09ef35eece009a3657/kleaf/constants.bzl) đặt COMMON_KCFLAGS=-D__ANDROID_COMMON_KERNEL__.
- Pristine config cũ còn dùng Rust host1.100/LLVM23 thay vì Rust1.82.0.p2/LLVM19 đã ghim bởi superproject. Phải enroll lại pristine config độc lập; không thay một byte nào của bảng CRC Google.

## Phép thử scalar độc lập

`LZ4_decompress_safe(const char *, char *, int, int)` không dùng header kernel, struct lõi, BakaSU hay SUSFS. Cùng khai báo và source genksyms/gendwarfksyms exact-SHA:

| CRC generator | CRC đo được | Đối chiếu |
|---|---|---|
| genksyms native | 0xc7c1107a | đúng CRC candidate cũ |
| gendwarfksyms --stable, ARM64 DWARF | 0x7aa9b8bf | đúng CRC Google |

Clang host23 chỉ tạo DWARF trong phép chẩn đoán scalar, không phải toolchain qualification kernel. Lệnh/stdout/stderr/exit được giữ trong `artifacts/runtime-unlock/crc-recipe-diagnostic.json` và chương trình replay tương ứng. Phép thử tái tạo cả hai CRC ngay cả khi không có patch/struct kernel: chứng minh cơ chế CRC là sai lệch nền, không đủ cơ sở quy 10.699 drift cho một struct SUSFS cụ thể.

## Symbol/struct witness

| Symbol | Google CRC | Candidate CRC | Tệp định nghĩa kiểu ở common exact-SHA |
|---|---|---|---|
| iput | 0x2e123123 | 0x9bf042ab | include/linux/fs.h:634 (inode) |
| mntget | 0x069dafba | 0x99437bfe | include/linux/mount.h:69 (vfsmount) |
| wake_up_process | 0x41991173 | 0x75f6d063 | include/linux/sched.h:822 (task_struct) |
| __put_cred | 0xf274d932 | 0x7a1dc3e6 | include/linux/cred.h:111 (cred) |
| LZ4_decompress_safe | 0x7aa9b8bf | 0xc7c1107a | lib/lz4/lz4_decompress.c:460; EXPORT_SYMBOL:709 |

Full SUSFS patch ghim trong profile không sửa các tệp định nghĩa struct ở trên hoặc fs/mount.h. Không viết lại KABI dựa trên giả định. Sau sửa recipe vẫn phải chạy toàn bộ gate 0/0, không được coi scalar replay là PASS full ABI.

20 missing exports: RUST_BINDER_LAYOUT; __traceiter_android_vh_rust_binder_looper_entry; __traceiter_android_vh_rust_binder_restore_priority; __traceiter_android_vh_rust_binder_set_priority; __tracepoint_android_vh_rust_binder_looper_entry; __tracepoint_android_vh_rust_binder_restore_priority; __tracepoint_android_vh_rust_binder_set_priority; ashmem_area_name; ashmem_area_size; ashmem_area_vmfile; is_ashmem_file; is_wrapfd_file; wrapfd_acquire_ownership; wrapfd_add_listener; wrapfd_allow_guests; wrapfd_del_listener; wrapfd_get_mappable; wrapfd_prohibit_guests; wrapfd_put_mappable; wrapfd_release_ownership.

## Phương án có giới hạn

Chỉ android16-6.12 dùng native lto_mode=none + gendwarfksyms + pinned Rust1.82.0.p2/bindgen + stable dwarf flag/common KCFLAGS. Bốn nhánh trước vẫn ThinLTO; profile6.18 vẫn BLOCKED; Oplus nguyên vẹn. Kiểm tra equality mọi CONFIG_LTO*, GENKSYMS/GENDWARFKSYMS/Rust và mọi cờ struct/KMI giữ nguyên. Enroll pristine chưa vá trước khi build candidate. Không cấp ci-verified nếu bất kỳ build/Google ABI/QEMU active UAPI/package gate nào chưa PASS.

## Pristine retry phát hiện thêm

Run46256341647 dùng đúng Rust1.82.0-dev/LLVM19.0.1 nhưng RUST bị Kconfig loại. Makefile common:524 gán `BINDGEN = bindgen`, ghi đè biến môi trường BINDGEN tuyệt đối; PATH thiếu clang-tools/bin. Sửa PATH bằng đúng binary đã ghim, kiểm chứng bằng GNU make fixture (environment cố tình sai nhưng recipe phải tìm đúng pinned binary), thêm `rustavailable` trước cấu hình. Không ép Kconfig. Đồng thời tái hiện `kernel_env.bzl:352` của kernel/build exact pin: `RUSTC_FORCE_RUSTC_VERSION=rustc-android` bảo toàn tên symbol Rust qua respin compiler.
