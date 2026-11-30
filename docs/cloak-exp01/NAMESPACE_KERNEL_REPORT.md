# Ace 3V PID namespace kernel — báo cáo staging

**CHƯA RELEASE.** Build thật [Run 46350342509](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46350342509)
PASS trên repository commit `c96648ab081fba505f97fe51b474ce98575129a0`.
Source kernel `65c3035422d899d95bfde4e30dc426712ffe52f2` và toàn bộ toolchain/patch stack
được giữ đúng test-05. Không sửa struct lõi hoặc thêm hook che giấu/UAPI/smaps/audit.

## Artifact

- `/home/yuukari_ne/My-Project/custom-phone/kernel-build/local-builds/cloak-exp01/ace3v-ak3-cloak-exp01.zip`
- SHA256: `5e854d4108baa6b4182e4370277af0008918cab263d3fe11f319d7effc217f65`
- Checksum: `/home/yuukari_ne/My-Project/custom-phone/kernel-build/local-builds/cloak-exp01/ace3v-ak3-cloak-exp01.zip.sha256`
- Image SHA256: `245506406af94a10596219625dc1f08e7e7c946e659bd9eec855aee67001e203`
- Config SHA256: `9f16d0ac2dda4d78ba9537f72cfc058e89dbaae71095445068fa25287ef8fe9e`
- Máy duy nhất được installer cho phép: **Ace 3V PJF110 / OP5958L1**; bản thử nghiệm namespace,
  không phải bộ cloak và không thừa kế trạng thái stable/runtime của test-05.

## Các kết quả đã quan sát

| Gate | Kết quả |
|---|---|
| olddefconfig thật trước/sau build | PASS; đúng một dòng PID_NS n->y |
| NAMESPACES / NET_NS | y, không đổi |
| USER_NS | n, không đổi |
| KPROBES / UPROBES / UPROBE_EVENTS | y, không đổi |
| Clang / LLD / pahole | r487747c 17.0.2 / 17.0.2 / 1.23 |
| Image | ARM64 little-endian, 4K pages; IKCONFIG khớp config build |
| Linux release | `6.1.118-android14-11-o-gac2e718ebee6`; không dirty/+ trong UTS release |
| Stock ABI | 15615 reference symbols; missing=0, CRC drift=0 |
| WLAN | 3081 imports /16 modules; missing provider/symbol=0, CRC drift=0 |
| Cellular | 2642 imports /46 modules; missing provider/symbol=0, CRC drift=0 |
| Protected exports | 330, exact golden SHA; baseline_protected bắt buộc |
| rfkill / TIPC | allowlist 15 /4; không xóa trắng protected exports |
| SELinux manual | source integration thực tế 5/5; không thêm vá audit |
| ZIP | unzip -tq PASS, hash PASS, pinned AK3 framework |
| Installer | Samsung 5 properties, KMI, 16K/64K, sai thiết bị/sai tiền tố KMI đều abort trước core; suffix stock/custom/spoof + PJF110/OP5958L1 + 4K PASS |
| Local gates | Rust13, Python77, shell13, fmt/clippy/test --locked/ShellCheck/actionlint/YAML/syntax/diff PASS |
| CI installer update | [Run46355123032](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46355123032) PASS trên d05fae6 (Rust13/Python77/shell13 + lint + real sudo namespace smoke); final docs-HEAD validation ghi trong bàn giao/ledger |

Offline verification được chạy lại trên Image/ZIP tải về từ run, không chỉ tin
nhãn workflow. Chỉ semantic delta PID_NS được chấp nhận; negative fixtures vẫn
chặn USER_NS, BPF_STREAM_PARSER, đổi probe/MODVERSIONS, duplicate và parent giả.
Tất cả raw logs/JSON nằm dưới
`/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/namespace-kernel/`.

## Giới hạn runtime / report honesty

**Chưa boot/flash/kiểm thử radio trên điện thoại**, không chạy adb/fastboot.
AK3 chỉ thay kernel; không tự cài system_ext toolkit/UID/policy. CIL phải compile
với đầy đủ ColorOS platform/vendor policy và neverallows, sau đó tích hợp qua
product image đã duyệt. Không live-load CIL vào selinuxfs, không permissive.
Bước kiểm tra root console/namespace/domain/audit và 4G/cuộc gọi/Wi-Fi được viết
trong NAMESPACE_ISOLATION.md; chưa có chứng cứ các bước đó đã chạy trên máy.

Generic report trong artifact CI gốc dùng schema Oplus cũ (boot_smoke label PASS
với method ghi rõ runtime cần riêng). Đã gia cố verifier experiment để report
local/future ghi **boot_smoke=UNVERIFIED**, giữ release gate fail-closed. Đây là
đổi báo cáo/kiểm chứng, không đổi payload Image/ZIP/kernel config đã đo CRC.
Không gọi bản này hardware-verified/stable hoặc giả QEMU boot PASS.

## Bảo toàn và rollback

67 tệp theo ledger gốc, test05 ZIP, main/tag/feature refs không đổi. SHA256 test05:
`77c823cffaec54f47da3a18240ac2c7a2fc2376660122d204bf53679da62f0ef`.
Không tạo tag/release, không merge main, không force-push.

Bốn role cũ được giữ đường dẫn, snapshot cũ lưu history/:
- `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/lane1-transaction/MODIFIED_FILE`
- `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/lane1-transaction/DIFF_FILE`
- `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/lane1-transaction/VERIFICATION.txt`
- `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/lane1-transaction/ROLLBACK.sh`

Transaction installer mới dùng cùng input spoof `6.1.118-android14-11-o-g8c2b4f1a9d3e`,
PJF110 / OP5958L1 và 4096 bytes/page: BASELINE exit1 (`Exact Ace3V kernel release mismatch`),
MODIFIED exit0 (`CORE_TOUCHED`, `FLASH` trong mock), ROLLBACK exit1 như baseline.
Hash restored bằng baseline; patch tái tạo installer mới chính xác. `ROLLBACK.sh`
chỉ khôi phục **bản sao installer**, không flash điện thoại. Transaction config
trước đó nằm trong history/; kernel vàng và Image thử nghiệm không đổi byte.

## File triển khai chính

- profiles/oplus/ace3v-6.1.118-namespace-exp.yaml: profile build riêng, không kế thừa runtime proof.
- scripts/configure_ace3v_namespace.sh: real olddefconfig, pinned baseline, exact delta.
- scripts/verify_ace3v_namespace_config.py: cấu hình chỉ PID_NS thay đổi.
- scripts/render_ace3v_namespace_ak3.py: installer copy với pre-core guards.
- .github/workflows/build-ace3v-namespace.yml: reusable build qualification riêng.
- .github/workflows/build-oneplus.yml: routing input namespace_experiment mặc định false; golden steps giữ nguyên.
- scripts/verify_build_profile.py: exact experiment checks và không giả boot proof.
- tests/test_namespace_kernel.py: positive/negative config/installer/CI regression.
- profiles/isolation/ace3v-namespace.json: chỉ mục candidate đã đo; golden reference giữ nguyên.

## Installer compatibility update — 2026-11-30

Yêu cầu mới ghi đè quy tắc exact-uname trong skill **chỉ với installer thử nghiệm**.
Chấp nhận shell pattern `6.1.118-android14-11-o-*`; giữ nguyên cổng exact UTS của
Image và toàn bộ cổng ABI/protected/config. Nhận diện model PJF110 hoặc OP5958L1,
hoặc codename `ro.product.device=OP5958L1`; giá trị không khớp bị từ chối.
Samsung 5 properties, sai sublevel/Android/Oplus/KMI, 16K/64K và lỗi đọc định danh
đều abort trước core. Suffix commit không phải bằng chứng tương thích ROM khác.

Tái dùng Image Run46350342509, không build lại kernel. Đối chiếu ZIP cũ/mới:
chỉ `anykernel.sh` đổi, 28 mục khác nguyên byte. ZIP cũ SHA256:
`4424f87df5b2531b0631f20c19b034909fa39e484cef9c6dd9063217cc1b00cd`. ZIP mới đã chạy unzip/checksum và verify_build_profile thực tế,
boot/runtime vẫn UNVERIFIED. Bằng chứng bổ sung:
`/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/namespace-installer-update/`.

Kết quả local update: Rust13/Python77/shell13 và toàn bộ local gates PASS.
Generated installer ShellCheck dùng `-e SC2034` cho 5 biến cấu hình native AK3
được core sử dụng; baseline cũ có cùng 5 cảnh báo. Toàn bộ lint source trong
local/CI gates chạy nguyên lệnh, không nới gate.
