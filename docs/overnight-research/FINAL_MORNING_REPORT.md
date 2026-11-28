# Báo cáo tổng kết — Overnight GKI research

## Trạng thái

Cả5 pha hoàn tất. Nhánh riêng `research/stealth-overnight` từ đúng
`f26f3f41e252406cd450d091fb559b1206d78645`. Stable main giữ nguyên
`5d66260c652ddee1f3a10abc8d4c1f9212f5f1fd`; không merge/push lên main.
Đây là chiến dịch nghiên cứu và kiểm thử host/offline đã thực hiện, không phải lời
hứa sẽ tiếp tục chạy nền sau khi kết thúc phiên. Không có thao tác ADB/fastboot,
flash hay ghi lên thiết bị trong phiên.

## Top phát hiện đáng giá

1. **Bug cổng build có thí nghiệm đối chứng:** f26f3f4 check-only vẫn PASS nếu một
   protected export không thuộc allowlist bị xóa. Đã thêm baseline pristine lấy
   từ Git source, so toàn bộ các dòng còn lại; fail khi xóa/thay tên/whitespace/CRLF,
   không ghi khi phát hiện sai. Kernel input old/new byte-identical với dữ liệu
   thật: rfkill15 + TIPC4, giữ330. Không đổi một C hook hay Kconfig nào.
2. **CRC không bằng module-load success:** inventory full export evidence5442rows /
   294 exporting providers,632 module names;349 protected collisions trên25 module.
   Chỉ19 thuộc exception hiện tại.330 còn lại cần provenance/signing trust để kết
   luận load được hay không; không được xóa blanket như3 repo tham khảo.
3. **SUSFS mới không mặc định tốt hơn:** current gki-android14-6.1 vẫnv2.4.0,
   so pin test05 chỉ đổi một dòng UID>=90000 true→false. Comment hàm cho thấy
   semantics visibility đổi; chưa có UID/multiuser runtime test để port.
4. **Nguồn độc lập dễ đếm nhầm:** ReSukiSU URL redirects BakaSU cùng SHA;
   SukiSU-Ultra redirects Nova. BakaSU latest có thay shared policy/SELinux helpers;
   không tự nâng pin/mix auto-fprobe với manual5/5.
5. **Garuda Hiding module6 chưa có mapping công khai đã xác minh.**
   Garuda repo chỉ distribution, không có implementation; Telegram là vendor/demo
   hoặc community claim, không phải source mapping. Không vá kernel theo một số6.

## Garuda / detector: khuyến nghị cụ thể

- Ghi exact APK/version/signature và report đầy đủ trước khi thử.
- Nếu người dùng thực nghiệm tiếp: cùng kernel, một biến userspace mỗi lần;
  phân tách loader, HMA, UID/seccomp filter. Duck source chỉ rõ PM/raw UID/seccomp
  và callback/timing có thể bất nhất; chưa chứng minh đó chính là rule6 Garuda.
- Không chồng thêm nhiều hiding modules, không tắt security/debug, không clear
  taint hay chặn app_zygote toàn cục. Không sửa kernel khi chưa có phản chứng
  cho thấy kernel là nguyên nhân. Chưa có kết quả bypass app/ngân hàng/anti-cheat.

## TEE untrusted và L1 trên Ace3V

- Kernel metadata/cmdline spoof không đổi RootOfTrust mà KeyMint ký.
- TrickyStore leaf/cert-generation và software KeyMint TEESimulator không khôi
  phục TrustZone/OEMCrypto provisioning hay chứng minh WidevineL1.
- Trạng thái UNKNOWN cho khả năng restoreL1 của đúng PJF110 ColorOS16; không có
  case đã kiểm chứng độc lập đủ dữ liệu trong nguồn thu được. Không đụng persist,
  RPMB, security signatures hoặc smcinvoke. Fingerprint đã hỏng sẵn không xem là
  hồi quy mới. Không tự relock bootloader.
- Bước tiếp theo khi người dùng thức dậy: đọc báo cáo04, phân biệt local checker
  với raw Keystore result, signed attestation và DRM playback/licensing; chỉ thu
  thêm dữ liệu cần thiết sau khi quyết định thực nghiệm riêng.

## Bản vá được chọn và các lựa chọn bị loại

| Mục | Quyết định | Lý do |
|---|---|---|
| Pristine protected policy integrity | Áp trên research | Regression tái hiện; chỉ host gate, không đổi kernel input |
| SUSFS UID90000 / BakaSU latest | Chưa port | Semantic/policy thay đổi; thiếu runtime proof và full new build |
| Xóa toàn bộ protected list | Loại | Mất330 bảo vệ không liên quan |
| BPF_STREAM_PARSER, toolchain/compiler tuning | Giữ nguyên test05 | Đã có bài học42CRC drift; Clang17/pahole1.23 đã đúng |
| Thêm fprobe/auto SELinux vào manual | Loại | Xung đột5/5/lifetime, không có regression chứng minh |
| TEE/L1 spoof patch, clear taint | Loại | Sai tầng, không khôi phục hardware trust |
| Thêm kernel memory/UID hiding broad | Loại | Có thể tạo dấu mới/KMI/DSI, thiếu mapping detector |

## Kiểm thử thực chạy

- Rust fmt/clippy -Dwarnings/test--locked **12/12 PASS**, release--locked PASS.
- Bash/POSIX syntax, Python syntax, ShellCheck0.11.0, actionlint1.7.12, YAML,
  toàn bộ11tests/*.sh, git diff--check: **PASS**. Binary linters xác minh SHA256
  với digest release API; không cài toàn cục.
- Lần lint đầu bắt SC2016 ở literal workflow token (xargs exit123); sửa quoting
  để giữ literal `$baseline`, không suppress gate; chạy lại toàn bộ suitePASS.
- New protected-policy fixtures: delete/substitute/whitespace/CRLF/no-write/
  idempotence và CI phải truyền pristine baseline2 lần: **PASS**.
- Actual test05 artifact kiểm lại trực tiếp: raw ARM64, exact
  `6.1.118-android14-11-o-gac2e718ebee6`, Clang170002/LLD170002/pahole123,
  verify-kconfig PASS, CONFIG_KPROBES=y.
- Stock15615 missing_stock=0/changed_crc=0; WLAN3081/16 và consumer2642/46
  missing_provider=0 missing_symbol=0 changed_crc=0. Lặp lại trên exports hồi phục
  từ Image thực. AK3/unzip-tq/SHA256 và native-core fixture PASS.
- SELinux manual5/5 fixturesPASS; build log test05 đã có5/5 và policy15/4/330.
  Không tuyên bố đã chạy full kernel build mới ở nhánh research.

## Artifact và bảo toàn

Không tạo `test-06-research`: không có thay đổi kernel/source/config, chỉ gia cố
host verifier. Không đổi tên artifact cũ để giả làm kernel mới và không tốn runner
build không cần thiết. Test05 giữ nguyên SHA256
`77c823cffaec54f47da3a18240ac2c7a2fc2376660122d204bf53679da62f0ef`.

Bảo toàn SHA256 toàn bộ30 file trong local-builds/ và sim_baseline/, bao gồm
INDEX và test01..05; giữ sim_debug/. Dọn sạch .tmp/overnight-refs213MB cùng
overnight-tools và empty fixture dirs; .tmp chỉ còn dữ liệu người dùng được yêu cầu
giữ. Không commit .ko/ZIP/Image; không bật MODULE_FORCE_LOAD hoặc giảm gate.

## Đường dẫn bằng chứng và tái kiểm

- `sources.json`:19 nguồn metadata/18 shallow checkouts, SHA/ref/release/API giới hạn.
- `source-evidence.tsv`:285 trích dẫn file/dòng/immutable URL.
- `provider-protected-inventory.tsv`:349 protected collisions có symbol/CRC/provider.
- Bằng chứng local commands/stdout/stderr/exit lưu trong
  `artifacts/overnight-research/local-gates.log`, `offline-rechecks.json`,
  `real-policy-checks.json`, `local-gates-first-failure.log`.
- Tái chạy: `bash tests/test_rom_export_policy.sh`; cargo fmt/clippy/test theo
  playbook; khi build thật dùng workflow truyền --baseline-protected từ git show.
- Bộ bốn transaction được tái sử dụng tại artifacts/test05-transaction; lịch sử
  giao dịch trước được snapshot, baseline research là f26f3f4. Probe integrity
  quan sát BASELINEFAIL(exit1) → MODIFIEDPASS(exit0) → ROLLBACKFAIL(exit1),
  bytes/hash original khôi phục. Bảng chi tiết và lệnh nguyên văn trong VERIFICATION.txt.

ALL_PHASES_COMPLETE
