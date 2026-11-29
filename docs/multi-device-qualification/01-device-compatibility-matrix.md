# Ma trận thiết bị / KMI — staging, chưa phát hành

## Quy tắc tương thích

Tên hãng không phải bằng chứng tương thích. Phải khớp major.minor, Android KMI,
KMI generation và consumer ABI của đúng firmware. GKI chứng minh ABI của Google
không tự chứng minh mọi module OEM. QEMU chứng minh init/UAPI, không chứng minh modem,
camera, fingerprint, cảm biến hay Wi-Fi trên điện thoại.

| Tuyến | Nền đã ghim | Phạm vi / điều kiện | Trạng thái |
|---|---|---|---|
| GKI Android12 | 5.10.272 / generation 9 | Xiaomi/Redmi/POCO, RedMagic/Nubia, Lenovo/Legion, Nothing, Motorola, Sony, ASUS, Vivo/iQOO **chỉ các SKU GKI cùng KMI** | qualification mới, không blanket hardware claim |
| GKI Android13 | 5.15.223 / generation 8 | cùng điều kiện; kernel vendor fork không được suy diễn tương thích | qualification mới |
| GKI Android14 | 6.1.182 / generation 11 | cùng điều kiện | qualification mới |
| GKI Android15 | 6.6.144 / generation 8 | cùng điều kiện | qualification mới |
| GKI Android16 | 6.12.97 / generation 7 | native Rust / gendwarfksyms / LTO=none | qualification mới |
| GKI Android17 | 6.18.39 / generation 6 | Google baseline đã tồn tại; SUSFS/native tooling cần qualification | nghiên cứu riêng |
| Oplus Ace3V | 6.1.118-android14-11-o-gac2e718ebee6 | đúng PJF110 ColorOS16; giữ nguyên test05 | hardware-verified lịch sử, ZIP bất biến |

Samsung bị loại trừ tuyệt đối: không profile/job/patch hỗ trợ; universal installer
mới chặn 5 property, không phân biệt hoa/thường, **trước khi source core**.

## Boot / nén / security patch

Android boot header v3/v4 có page size 4096. Android13 launch devices tách generic
ramdisk vào `init_boot`; kernel vẫn trong `boot`. `vendor_boot` chứa vendor ramdisk,
DTB/bootconfig, không được thay thế bằng kernel GKI. V4 có trường boot signature;
AVB/partition size/rollback index vẫn là trách nhiệm firmware/repacker, không thể
khẳng định từ tên hãng. Giữ os_version/SPL trên boot header bằng native AK3 repack;
không bịa timestamp/SPL để né cảnh báo HyperOS/RedMagic.

Universal installer chọn `BLOCK=boot`, không `auto` (có thể chọn init_boot),
không đóng gói DTB/DTBO vendor trong tuyến AOSP. Native pinned AK3/magiskboot giữ
compression kernel gốc (raw/gzip/lz4 frame/lz4 legacy) khi repack. Host parser/fixtures
không phải bằng chứng flash máy thật. Bộ Image* dành cho repack có kiểm soát, không
phải boot.img có thể flash trực tiếp.

## Pixel: phân biệt common Image và toàn bộ cây thiết bị

Nguồn chính chủ [Building Pixel kernels](https://source.android.com/docs/setup/build/building-pixel-kernels)
đang liệt kê Android16 device branches sau. Đây là nhánh **manifest/build thiết bị**,
không mặc định là một repo `kernel/gs` có cùng tên.

| Đời | Tensor / thiết bị | Nhánh thiết bị được tài liệu Google nêu | Quyết định staging |
|---|---|---|---|
| Pixel6/6Pro/6a | G1; oriole/raven/bluejay | raviole / bluejay, cần manifest exact firmware | không tự gán AOSP5.10 cho mọi ROM nâng cấp |
| Pixel7/7Pro/7a | G2; panther/cheetah/lynx | pantah / lynx Android16 6.1 | boot v4/init_boot không chứng minh module Tensor khớp |
| Pixel8/8Pro/8a | G3; shiba/husky/akita | android-gs-shusky-6.1-android16; android-gs-akita-6.1-android16 | cần ABI Tensor consumer baseline độc lập |
| Pixel9/Pro/XL/9a | G4; tokay/caiman/komodo/tegu | android-gs-caimito-6.1-android16; android-gs-tegu-6.1-android16 | cùng yêu cầu; Fold có comet riêng |
| Pixel10 series | G5 | không có hàng Pixel10 trong tài liệu đã tải | discovery-only; không tự đoán branch/SHA hay Tensor vendor ABI |

Không có bằng chứng thử máy hoặc consumer ABI Pixel trong kho hiện tại. Vì vậy **chưa
đời Pixel nào được tuyên bố release-ready hardware**, và chưa gán nhãn Pixel-specific
ci-verified từ bảng ABI Google chung. Các descriptor discovery lưu ở `profiles/pixel/`;
build-ready bị chặn cho đến khi pin manifest/common + vendor sources, toolchain,
stock symvers/consumer imports/protected policy và kiểm chứng runtime cần thiết.
`vendor_kernel_boot`/`vendor_dlkm` là ranh giới thiết bị, không thay bằng artifact GKI.

## Oplus

Máy dùng `-o-` cần profile riêng; không bỏ hậu tố hoặc xóa trắng protected exports.
SM8475/SM8550/SM8650/SM8750 có kho common/device/module riêng: exact common CRC
và module firmware mới là bằng chứng, không phải chỉ ghim tên SoC. Xem ma trận Oplus.

## Nguồn và kiểm chứng

- https://source.android.com/docs/core/architecture/bootloader/boot-image-header
- https://source.android.com/docs/core/architecture/partitions/generic-boot
- https://source.android.com/docs/core/architecture/kernel/gki-versioning
- https://source.android.com/docs/setup/build/building-pixel-kernels
- https://android.googlesource.com/kernel/common/+refs
- https://github.com/OnePlusOSS

Bản tải nguyên văn, SHA256, HTTP status lưu trong
`artifacts/multi-device-qualification/research/sources.json`; inventory Git refs,
GitHub API và Telegram lưu cùng thư mục evidence. Telegram chỉ là đầu mối tìm
nguồn, không phải bằng chứng ABI/build. Telegram không tìm thấy `Pixel BakaSU`.

### Pixel10/G5: kết quả tìm kiếm mở rộng

GitHub tìm được `azagramac/pixel10-kernel-aosp` (tree
`6f689be7fa23ce6c6a30a5895e290c3892706486`), mô tả mirror tarball `muzel`
cho frankel/blazer/mustang/rango; Makefile `aosp/` quan sát **6.6.82**.
Đây là lead mã nguồn cộng đồng, chưa có đối chứng tarball hash/manifest chính chủ
và firmware consumer ABI. Không gán SHA mirror thành SHA Google chính thức.
Builder Laguna khác đề xuất KSUN/BBRv3 và thậm chí đoạn patch5.15 dưới mục6.6;
không nhập recipe đó vào BakaSU Golden Stack. Descriptor G5 giữ BLOCKED và lưu lead.
