# Oplus / OnePlus — mở rộng discovery, không phát hành

Ace3V `test-05` và profile chuẩn giữ nguyên từng byte. Chỉ Ace3V có bằng chứng runtime đã được người dùng nghiệm thu. Không suy rộng sang Realme/OPPO cùng SoC.

| Nguồn OnePlusOSS | Exact SHA | Nhánh/sublevel quan sát | Toolchain trong nguồn | Qualification |
|---|---|---|---|---|
| [sm8475](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8475) | `a1171b1a497884528b73098e9dd578d2cad45572` | `oneplus/sm8475_v_15.0.0_oneplus_11r` / 5.10.226 | xem build.config.common / manifest; pahole chưa enroll | BLOCKED: thiếu stock/consumer ROM + protected baseline đã xác minh |
| [sm8550](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550) | `22b8ad7a37dedc4783a1f83a366ff6a53511d8cc` | `oneplus/sm8550_v_15.0.0_oneplus11` / 5.15.167 | r450784e; pahole chưa enroll | BLOCKED: thiếu stock/consumer ROM + protected baseline đã xác minh |
| [sm8650](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8650) | `d4ebeebda66f400ef47524375c42ac61b27e66ba` | `oneplus/sm8650_v_15.0.0_oneplus12` / 6.1.118 | r487747c; pahole chưa enroll | BLOCKED: thiếu stock/consumer ROM + protected baseline đã xác minh |
| [sm8750](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8750) | `e1b346b6b4f4096eb342ae3684838a942fd6f6c4` | `oneplus/sm8750_b_16.0.0_oneplus_13` / 6.6.118 | r510928; pahole chưa enroll | BLOCKED: thiếu stock/consumer ROM + protected baseline đã xác minh |

## Kết quả kiểm toán thực tế
Đã truy vấn Makefile, build.config.constants/common/gki.aarch64, protected exports và bảng ABI chính chủ ở exact commit. HTTP errors cũng được lưu, không thay bằng dữ liệu ứng viên. Nguồn common không đồng nghĩa exact firmware đang chạy; không ghép symvers của Ace3V vào SoC khác.

`profiles/oplus/discovery/*.json` là descriptor fail-closed, **không** phải build-ready profile. Validator kiểm tra source pin/schema và từ chối `--build-ready`. Không chạy build mù rồi gắn nhãn ci-verified khi chưa có đủ dữ liệu ABI độc lập.

SM8550 gồm OnePlus11/Ace3/12R; SM8650 gồm OnePlus12/Ace3Pro/Ace5; SM8750 gồm OnePlus13/Ace5Pro. Không đồng nhất Ace5 với Ace5Pro hoặc toàn bộ nhánh ColorOS. Danh sách SKU chỉ định hướng thu thập, không là lời hứa tương thích.

## Điều kiện mở khóa từng target
1. Chọn đúng SKU, ROM build, manifest/common + device/modules SHA; pin Clang/LLD/pahole từ nguồn đó.
2. Enroll stock symvers/IKCONFIG và toàn bộ provider/consumer CRC text có provenance; bảo vệ module signature/struct KMI.
3. Hash pristine protected_exports; `prepare(..., baseline_protected)` chỉ bỏ allowlist đã chứng minh (không mặc định sao chép rfkill15/TIPC4 Ace3V).
4. Build → native release/banner/config → stock + consumer ABI0/0 → protected/SELinux hygiene → AK3 → runtime thiết bị; chưa dữ liệu thì không cấp Stable.

Nguồn máy đọc: `artifacts/multi-device-qualification/oneplus-pins.json`, `oplus-source-evidence.json`, API org OnePlusOSS; URL+SHA256 đã ghi. Telegram là lead không phải runtime proof.
