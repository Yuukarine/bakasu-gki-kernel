# 04 — TEE untrusted và Widevine L1: ba lớp không thể đánh đồng

## Kết luận cho PJF110

Chưa có bằng chứng chứng minh TrustZone của Ace3V bị hỏng vật lý hay mất provisioning.
Một checker ghi “TEE environment untrusted” không đủ phân biệt bootloader unlocked,
root-of-trust không verified, userspace interceptor, API operation thất bại, cert không
trusted, hay secure-world service thật hỏng. Fingerprint máy đã hỏng sẵn theo người
sở hữu; không suy từ IFingerprint lỗi rằng phải vá smcinvoke hoặc viết persist.

**Không có kernel patch nào được chọn để biến một kết quả mô phỏng thành TEE thật,
Play Integrity STRONG thật hoặc Widevine L1 có provisioning thật.** Khảo sát này
không flash firmware, thay key, sửa persist/RPMB, cài module hay truy vấn tạo key
trên thiết bị. Không có kết quả L1 runtime mới để nghiệm thu.

## Nguồn chính đã đọc thành công

1. [AOSP boot flow](https://source.android.com/docs/security/features/verifiedboot/boot-flow):
   bootloader locked/unlocked, green/yellow/orange, bootconfig Android12+.
2. [Key/ID attestation](https://source.android.com/docs/security/features/keystore/attestation):
   `RootOfTrust` chứa verifiedBootKey, deviceLocked, verifiedBootState, verifiedBootHash;
   TEE/StrongBox/software security levels và cấu trúc signed certificate.
3. [Hardware-backed Keystore](https://source.android.com/docs/security/features/keystore):
   Linux/userspace HAL tách khỏi secure hardware key enforcement.
4. [Google Play Integrity verdicts](https://developer.android.com/google/play/integrity/verdicts):
   Android13+ STRONG yêu cầu DEVICE và security updates trong năm qua cho OS/vendor;
   verdict server-side, không phải chỉ một prop hay một checker local.
5. [Google Widevine overview](https://developers.google.com/widevine/drm/overview),
   [AOSP DRM](https://source.android.com/docs/core/media/drm),
   [Android MediaDrm](https://developer.android.com/reference/android/media/MediaDrm):
   DRM framework/vendor plugin, secure crypto/decode/output pipeline khác KeyMint.
6. TrickyStore release SHA55d65f30 README (implementation closed từ1.1.0);
   [TEESimulator source06f9f2ee](https://github.com/JingMatrix/TEESimulator/tree/06f9f2ee11b86c5144a1f345f70f8fb23cae4493).

HTTP source status/URL correction lưu ở sources.json và evidence web index. XDA guide
được Telegram dẫn nhưng HTTP403: chưa đọc nội dung, không dùng làm chứng cứ khôi phụcL1.

## Lớp 1 — Kernel / GKI / module security

- `androidboot.verifiedbootstate`/vbmeta/cmdline/bootconfig là thông tin bootloader
  đưa cho Android. SUSFS có thể thay **góc nhìn Linux**; điều đó không đổi secure
  boot measurements hoặc certificate do secure KeyMint ký. Thay text “orange”
  thành “green” dễ tạo bất nhất, không phải sửa EL3.
- TrustZone dùng secure-world execution (thường EL1 secure-world OS cùng monitor
  EL3), không nên gọi mọi thành phần TEE là EL3. Kernel Android non-secure EL1
  cung cấp transport/driver; không sở hữu private provisioning secrets của OEM.
- Bảo toàn QSEE/smcinvoke, DMA/ION/dma-buf, shared memory, IPC, RPMB interfaces
  cùng vendor firmware. Đừng đổi struct/signature/kprobe logic hoặc intercept
  security ioctl để đạt một nhãn checker. Đừng chặn security module vì tên trông
  “không stealth”.
- Inventory hiện có `hdcp_qseecom_dlkm.ko`, `smcinvoke_dlkm.ko`, `tz_log_dlkm.ko`;
  CRC gates hiện nghiệm thu stock15615 + WLAN3081 + consumer2642/46, **không phải**
  toàn bộ import của mọi security module. Không tuyên bố full security stack ABI
  mới nếu chưa có consumer import table riêng. Phiên này không thay kernel bytes.
- `MODULE_SIG_PROTECT`, signatures, taint và SELinux không được nới để giả báo
  trusted. Giữ manual5/5, KPROBES=y,330 protected còn lại. ABI0 không chứng minh
  hardware provisioning hoặc DRM session đã hoạt động.

## Lớp 2 — Userspace / Attestation

| Cơ chế | Tài liệu/source nói gì | Giới hạn và rủi ro |
|---|---|---|
| TrickyStore leaf hack | README: sửa leaf certificate trả từ TEE; cần lấy leaf thành công | Không sửa TEE; phần implementation release hiện đóng, README không đủ audit mọi version |
| Certificate generation | README: khi không lấy leaf tự fallback; `target.txt` dùng `!` ép generation, `?` ép leaf, không suffix là auto | Đây là syntax theo đúng source đã đọc, không phải đề nghị cài/sửa. Cert được trả không chứng minh key được secure world giữ |
| TEESimulator | Source hiện tại chạy software KeyMint reference implementation bên trong keystore, định tuyến target app và keys mô phỏng; caller khác qua real hardware | Không mô phỏng mọi TrustZone/OEMCrypto/DRM service. Interception có thể bị nhận diện bởi lifecycle, crypto, timing, identity inconsistency |
| Root-of-trust trong TEESimulator | README06f9f2ee nói harvest real values và không cho cấu hình trực tiếp root-of-trust | Không suy từ module tên “simulator” rằng mọi version tùy ý đổi boot state hay sửa hardware |
| Keybox/certificate chain | Chứa private keys và cert chain; verifier phải kiểm chain, issuer/root, revocation, challenge và security fields | Không thu thập/đính kèm/chia sẻ keybox hoặc key bị lộ; không coi keybox cộng đồng là nguồn tin cậy/provisioning của máy |
| Play Integrity DEVICE/STRONG | Dịch vụ đánh giá device/app/licensing/patch/security signals, phụ thuộc Android version | Local checker xanh không bảo đảm server verdict, Wallet, ngân hàng hay DRM. STRONG không tương đươngL1 |

Ví dụ source-backed phản chứng: [OnePlus10Pro issue98](https://github.com/beakthoven/TrickyStoreOSS/issues/98)
(28-09-2026) báo local attestation có locked/verified và DEVICE nhưng Wallet lỗi
Keymaster-28/INVALID_OPERATION_HANDLE. Đây là **user report** với giả thuyết generate
mode, không phải root cause đã được maintainer chứng minh, không được áp thành kết
luận máyPJF110. Telegram có các bản TrickyStore/TEESimulator báo tee_broken khác nhau:
đó là khác biệt phần mềm/tiêu chí checker, không là bằng chứng silicon được sửa.

## Lớp 3 — Widevine L1 / provisioning / OEM policy

Widevine L1 yêu cầu secure processing path phù hợp chứng nhận/provisioning; L3 là
software security tier. Khái niệm hardware secure crypto/decode/output do DRM HAL,
TEE/OEMCrypto và license/output policy quyết định. Một app báo securityLevel=L1
cũng chưa chứng minh Netflix thực sự cấp profile/resolution tương ứng; cần xét
license session, certification, HDCP và secure decoder. KeyMint attestation và
Widevine dùng subsystem/certification khác nhau.

| Hãng / ROM | Điều có thể kết luận từ nguồn đã đọc | Trạng thái khôi phụcL1 khi unlock |
|---|---|---|
| OnePlus Ace3V PJF110 ColorOS16 | Bootloader/kernel/TEE/DRM phải tách lớp; hiện không có DRM session/MediaDrm baseline mới | **UNKNOWN cho máy/firmware này**; không có method đã nghiệm thu trong nguồn thu được |
| OnePlus khác (10Pro/12) | Có report KeyMint/Wallet lỗi và bài hỏi L1; không cùng model/source firmware | Không ngoại suy sang Ace3V; lời quảng cáo dịch vụ không đủ bằng chứng |
| OPPO / Realme (Oplus) | Cùng họ vendor không chứng minh cùng policy/provisioning/bootloader; giữ firmware/HAL đồng bộ | Không có case có logs/cert chain/license đã kiểm độc lập trong kết quả tìm kiếm; chưa khuyến nghị module “fixL1” |
| Vivo / iQOO / OriginOS | Cơ chế unlock/provisioning phụ thuộc SoC/SKU/firmware, không mặc định giốngOplus | Search GitHub/Telegram không có bằng chứng đủ mạnh; không khẳng định cứ relock hay module sẽ khôi phục |

Một số firmware có thể giữ L1 sau unlock, số khác hạn chế theo policy/provisioning;
không có định luật “unlock luôn làmL3” cho mọi hãng, cũng không có module universal
đảm bảoL1. Nếu provisioning thật mất, Linux text/props/cert-generation không tái tạo
OEM secrets. Hướng sửa có căn cứ là xác minh firmware/phân vùng và quy trình OEM
hợp lệ cho đúng máy, không ghi persist của máy khác hoặc sửa RPMB thử vận may.
Relock với custom/mismatched images có rủi ro boot failure; **không thực hiện**.

## Lộ trình thực tế, không đánh tráo tầng

1. Đối chiếu phần mềm checker/version và các lớp lỗi: raw Keystore operation,
   hardware attestation chain/root-of-trust, DRM reported tier và real playback
   session. Lưu rõ “API unavailable/incomplete” thay vì gọi hardware broken.
2. Người dùng giữ backup chính chủ, tình trạng unlock/firmware/module inventory
   và báo cáo trước/sau. Không chia sẻ private keys, serial/IMEI hay credential.
3. Tách kiểm tra fingerprint hỏng sẵn khỏi KeyMint/DRM; chỉ nếu có timeout ở
   nhiều secure clients mới mở một cuộc điều tra smcinvoke có evidence riêng.
4. Nếu cần thay đổi userspace trong tương lai, thực nghiệm từng biến với khả năng
   khôi phục; phiên nghiên cứu này chỉ đọc source, không thực hiện những thay đổi.
5. Với kernel hiện tại: giữ nguyên QSEE/security modules/KMI, dùng gate stock+
   consumer đầy đủ và module load policy; không đưa TEE spoof patch vào test06.

## Quyết định nghiên cứu

- Không port “fixTEE/L1” không có mã/đo lường độc lập; không đồng nhất advert Telegram
  với kết quả kiểm chứng.
- Không dùng spoof verifiedbootstate/metadata/cert chain làm bằng chứng hardware
  trusted. Metadata deterministic chỉ là provenance build, không phải bypassTEE.
- Chọn gia cố cổng build: có regression tái hiện, không đổi kernel/config/secret,
  không tăng dấu hiệu hiding, không phát sinh KMI drift.
