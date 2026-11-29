# Android17 / 6.18 — điều tra native, không đánh tráo qualification

## Nguồn chính chủ đã xác minh trực tiếp

- common `531718cea1e32dd7cc6c91731f0f6a07c8aae153`, `android17-6.18`,
  release dự kiến `6.18.39-android17-6-g531718cea1e3`.
- superproject `1009aa2ce2068555e7992967998f3493686b869e`;
  build/kernel `33d9f2b0100570f159438df64ddc4f43aa696c5e`.
- Clang/LLD22.0.2 / r596125, prebuilt commit `4a7d0a5e443c27d8f68fbd46abfab464e1355a69`.
- Rust **1.91.1.p4**, repo mới `platform/prebuilts/rust-toolchain/linux-x86`,
  commit `844e1621bcf67c25ceae15bdd3ddd698cbe8df7c` (không dùng layout Rust6.12).
- clang-tools/bindgen `4155cb466dcd9b53c6f873829c53aa6f905449dd`.
- kernel-build-tools `78af2daf5d9d36fc6e1ddb28ee0d7b6516709eb4`.
- Google ABI `gki/aarch64/abi.stg`, 10.029 defined exports có CRC, đã enroll
  độc lập trong `configs/abi/gki/android17-6.18/`. **Không thiếu Google baseline**.

## Đã mở khóa lỗi toolchain cũ

`BUILD.bazel` nói rõ `linux-x86`/glibc không còn hỗ trợ. Bản native nằm ở
`linux_musl-x86/bin/pahole` + `linux_musl-x86/lib64`, không phải thiếu pahole.
Tải riêng binary gây `relinterp ... unable to find loader libc_musl.so`;
checkout đúng thư mục native và thư viện rồi chạy thực tế trả **`v1.27`**.
Không hạ phiên bản compiler hoặc bỏ gate. Bản gki_defconfig native bật Rust và
GENDWARFKSYMS; `kernel/module/Kconfig` vẫn bắt buộc `!LTO` cho DWARF CRC.

Workflow chẩn đoán riêng `research-gki-618.yml` ghim đúng nguồn/tools,
biên dịch pristine + QEMU-support config, kiểm CRC với Google và chủ động chứng minh
kernel chưa tích hợp **phải thất bại active SUSFS probe**. Job này không cấp
ci-verified, không đóng gói release. ID/kết quả thật được ghi trong báo cáo cuối.

## SUSFS / BakaSU — phát hiện và rủi ro port

Inventory GitLab chưa có `gki-android17-6.18`; không điền SHA giả.
SUSFS6.12 hiện tại: `936738f95f99304812a1a6056ee89a30edefb247`.
Thử `git apply --check` vào exact common6.18: **exit1**, 8 path không áp sạch:
`fs/Makefile`, `fs/namei.c`, `fs/namespace.c`, `fs/open.c`, `fs/readdir.c`,
`fs/stat.c`, `mm/memory.c`, `security/selinux/hooks.c`.

| API / lifetime delta thật | Hậu quả khi copy patch6.12 | Điều kiện port hợp lệ |
|---|---|---|
| mount IDs: `DEFINE_XARRAY_FLAGS(mnt_id_xa)` thay IDA; `mnt_id_ctr` thành u64 dưới xa_lock | dùng `mnt_id_ida`/atomic64_read sai; free có thể erase mount của người khác | thiết kế allocation/free/index ownership mới, test clone/unshare/listmount, không thêm struct field |
| mount slave lists chuyển list_head→hlist; `mnt_umounting` không còn | copy allocator cũ khởi tạo sai kiểu/list hoặc field không tồn tại | giữ allocator/lifetime6.18; kiểm reference/free/error paths |
| `lookup_one_qstr_excl` có found/negative/exclusive paths mới; `d_revalidate` nhận inode/qstr | thêm hook theo context cũ bỏ sót/đổi semantics LOOKUP_CREATE/EXCL | đối chiếu RCU/refcount và retry, không chỉ đổi tên hàm |
| filldir thêm `FILLDIR_FLAG_NOINTR` | hook theo signal condition cũ không áp sạch | giữ flags/ngữ nghĩa upstream, kiểm getdents/compat |
| `readlink_copy` thêm link length / cached i_link path | call signature và đường cached cần port riêng | cleanup delayed call và length đúng |
| getattr/statx có block-device override mới | thay thân hàm bằng bản cũ làm mất bdev_statx | giữ override/result masks/order upstream |
| remote GUP dùng `ptshare_get_user_page_vma_remote` | hook NULL-vma trước pin cũ không đúng lifetime | kiểm vma/page ownership sau GUP, release đúng |
| SELinux state/context đầu file đổi nhưng một số hunk vẫn match | patch partial không có nghĩa SELinux đầy đủ | mọi surface + declarations phải compile/test, không bỏ hunk |

Không đưa bản `git apply --reject` chưa hoàn chỉnh vào production; reject/hunk logs
được giữ làm bằng chứng. Không thêm C/struct workaround mù chỉ để vượt compile.
Giữ gate active UAPI và CRC nguyên vẹn. **Chưa có port được qualification**.

## Đối chứng hệ sinh thái / Telegram

- GitLab refs chính chủ + GitHub repo search `susfs 6.18`, `android17-6.18 susfs`.
- `coolzyd9107/GKI_BakaSU_SUSFS` tree `a1b8c57b016bb1d4253493f014f26d69a687c67b`:
  workflow **chủ động skip SUSFS cho6.18**; có pattern patch `|| true` / bật LOG=y
  ở các đời khác, không được nhập vào pipeline này.
- Telegram có thông báo KernelSU-Next3.4.2 LKM5.10–6.18; đó không chứng minh
  **BakaSU inline + SUSFS Golden Stack**, nên không tráo stack. Các truy vấn
  `BakaSU 6.18`, `gki-android17-6.18`, `SUSFS android17` không trả bài phù hợp.
- Không dùng channel quảng bá làm bằng chứng CRC/QEMU. Các fork SukiSU/ReSukiSU
  hoặc một LKM không mặc nhiên đủ toàn bộ hook/consumer ABI.

## 6.12 ThinLTO tái thẩm định

Exact6.12 `5a9b268fa91d4a7dd6501b35be8cd969e4cff1fd`: Rust+MODVERSIONS
phụ thuộc GENDWARFKSYMS, còn GENDWARFKSYMS phụ thuộc **!LTO**. ThinLTO trước đó
đã cho 20 missing /10.699 CRC drift; recipe native no-LTO cho 10.719 reference
symbols0/0 trên run46258512776. Chọn duy nhất **LTO=none**, không bypass Kconfig
hay đổi Rust binder để ép ThinLTO. Run mới46263547252 đã kiểm lại:10.719 refs,0 missing/0 CRC drift; QEMU init+ActiveSUSFS PASS.

## Kết luận hiện hành

6.18 có nguồn/KMI/toolchain thật, nhưng chưa đạt active SUSFS qualification.
Không gắn `6.18-experimental (QEMU+SUSFS PASS)` khi chưa có probe thành công.
Nguồn/hashes: `SOURCE_PROVENANCE.json`; full refs, bản tải, patch-check và tool logs
nằm ở evidence local `artifacts/multi-device-qualification/`.

## Kết quả native terminal đã quan sát

Retry `46265263820` **PASS** tại `1740957d6ee80fd3800a2c57c01a1c9d40f41c1d`:
pristine Image ARM64 thật, Google10.029ref `missing_stock=0 changed_crc=0`
(8.731 export ngoài reference, không dùng để thay reference). Image SHA256
`23577b87a418ba5df2146891b105f3da5620cbefbe82a8ef00c3218bcfbf8570`.
Release thật `6.18.39-android17-6-g531718cea1e3`, build-user@build-host,
timestamp `Fri Nov 27 14:49:58 UTC 2026`.

QEMU thật lên `/init`; active UAPI trả
`SUSFS_RUNTIME_FAIL: absent/uninitialized/invalid UAPI reply` đúng vì chưa
integrate SUSFS. PID1 exit1 gây panic dự kiến trong negative test, không được gọi
là clean qualification. Control init tách biệt boot/poweroff sạch tại host
(exit0; không panic/oops/warning), không có KSU/SUSFS. Native toolchain và pristine
CRC đã mở khóa; **port SUSFS native và full Golden Stack vẫn BLOCKED**.
Evidence literal: `artifacts/multi-device-qualification/618-native-terminal.json`,
`native618-control-exact.json`, `research618-retry-build.log`, QEMUnegative log.
