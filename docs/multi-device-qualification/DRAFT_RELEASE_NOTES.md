# DRAFT — multi-device staging, CHƯA RELEASE

Không có tag/release mới. Không có tuyên bố kiểm thử điện thoại ngoài Ace3V đã
được người dùng nghiệm thu. Samsung không được hỗ trợ.

## OnePlus Ace3V PJF110 / ColorOS16 — Hardware-Verified Stable (mốc cũ)

Giữ nguyên test05 / tag `v1.0.0-ace3v-6.1.118`; không tái đóng gói ZIP vàng.
SHA256 `77c823cffaec54f47da3a18240ac2c7a2fc2376660122d204bf53679da62f0ef`.
Stock15.615 + WLAN3.081 + cellular2.642 imports/46 module; zero missing/CRC drift.
Clang17r487747c/pahole1.23; KPROBES=y; SELinux manual5/5; rfkill15/TIPC4;
330 protected exports. Runtime4G/gọi thoại/Wi-Fi là nghiệm thu lịch sử đã ghi.

**ZIP vàng bất biến không chứa Samsung guard mới.** Guard thuộc các gói universal
AOSP sinh mới; không quảng cáo nhầm guard là thuộc artifact test05.

## Multi-Device AOSP — CI-Verified staging

Các target5.10 /5.15 /6.1 /6.6 /6.12 chỉ sẵn sàng khi manifest của chính target đó
đã có build thật + Google baseline0/0 + QEMU init/active SUSFS UAPI + guarded AK3.
Kết quả/run/hash chính xác nằm trong `FINAL_STAGING_REPORT.md` và manifest từng bundle.
Không coi tên Xiaomi/RedMagic/Lenovo/Nothing/Motorola/Sony/ASUS/Vivo/iQOO là bằng
chứng phần cứng; chỉ SKU GKI chuẩn khớp KMI, module và firmware mới có thể thử.
Không dùng cho nhân vendor fork hoặc Oplus `-o-` chỉ vì cùng major.minor.

Bundle mới chứa AnyKernel3.zip, Image, Image.gz, Image.lz4, SHA256SUMS và manifest.
Giữ init_boot/vendor_boot; native AK3 giữ compression gốc. Image* là payload kernel,
**không phải boot.img**. Guard chặn Samsung và sai KMI trước core setup/boot access.

## Pixel6–10 / TensorG1–G5

Chưa đủ Tensor consumer ABI/firmware evidence để gắn Pixel-specific readiness.
Google manifest/common pins đã ghi; Pixel10 community mirror chỉ là lead.
Không dùng QEMU virt để suy diễn Tensor modem/camera/sensors đã hoạt động.

## OnePlus / Realme / OPPO khác

SM8475/8550/8650/8750 có discovery source pins, nhưng chưa có ROM consumer/protected
baseline độc lập. Tất cả descriptor mới BLOCKED, không sao chép allowlist Ace3V
mù hoặc bỏ cổng consumer. Xem ma trận Oplus và điều kiện mở khóa từng SKU.

## Android17 /6.18

Có Google baseline10.029 exports, Clang22/LLD22, Rust1.91.1.p4, musl pahole1.27.
Port SUSFS chưa qualification; diagnostic pristine không phải SUSFS-ready kernel.
Không gắn nhãn `ci-verified` hoặc `QEMU+SUSFS PASS` khi active probe chưa thành công.

## Quy trình sau khi có lệnh phát hành riêng

1. Kiểm tra manifest/checksum của **từng** target và runtime eligibility, không dùng
   chung release label cho Pixel/Oplus chưa qualification.
2. Staging một lệnh (chỉ download/gate/package local, không publish):
   `python3 scripts/stage_qualified_runs.py --runs docs/multi-device-qualification/QUALIFIED_RUNS.json --output staging-next`
3. Chỉ sau phê duyệt phát hành mới, xác định APPROVED_TAG/commit và chạy lệnh publish
   tường minh; không chỉnh/sửa release Ace3V cũ. Không tự động ghi tag từ lệnh staging.

Tài liệu này là bản nháp, không phải thông báo phát hành.

Ví dụ lệnh **chỉ dùng sau GO phát hành riêng** (không chạy trong chiến dịch này):

```bash
# Chọn đúng commit đã nghiệm thu và tên tag mới được người dùng duyệt.
# Không dùng lại v1.0.0-ace3v-6.1.118 và không thay main.
for d in staging-release/android{12-5.10,13-5.15,14-6.1,15-6.6,16-6.12}; do
  (cd "$d" && sha256sum -c SHA256SUMS.txt) || exit 1
done
tar -C staging-release -czf approved-gki-ci-bundle.tar.gz \
  android12-5.10 android13-5.15 android14-6.1 android15-6.6 android16-6.12
# Chỉ sau khi duyệt notes, tag và commit:
gh release create "$APPROVED_TAG" approved-gki-ci-bundle.tar.gz \
  --target "$QUALIFIED_FEATURE_SHA" --prerelease --latest=false \
  --notes-file docs/multi-device-qualification/DRAFT_RELEASE_NOTES.md
```

Không đưa Pixel/Oplus discovery hay6.18 vào bundle được gắn nhãn ci-verified.
