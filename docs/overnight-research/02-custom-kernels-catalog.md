# 02 — Catalog custom kernels và nguồn đối chiếu

Thu thập Internet (GitHub search/API + AOSP/Google docs) và Telegram MCP trực tiếp.
Mốc nguồn chính xác nằm trong sources.json và source-evidence.tsv (file/dòng/URL immutable).
18 shallow source checkouts thành công; Garuda metadata/readme-only. Không chạy bất cứ script
nào tải từ nguồn tham khảo, không copy binary phát hành hay private key. Nhánh nghiên cứu từ
f26f3f4; stable main không thay đổi. Giá trị latest-release là phản hồi API tại lúc khảo sát,
không đồng nhất release tag với HEAD main/dev.

| Nguồn / URL | SHA khảo sát / phiên bản | Kỹ thuật / khác biệt thực đọc | Rủi ro với test05 |
|---|---|---|---|
| [huangdihd](https://github.com/huangdihd/OnePlus_BakaSU_SUSFS) | `4cdf2311bc02555da0898a7de187cd63e239ff12` — Orchestrator OnePlus; SUSFS branch selected dynamically; BakaSU option | Ace3V source65c303/modulesce7f91, Clang17/thinLTO; removes whole protected list | Cao nếu chép patches; không có cam kết full15615 CRC |
| [bouteille](https://github.com/Bouteillepleine/OnePlus-BakaSu_NMS) | `b33a6ce4b0eda13301b2f5ee499810fff719af04` — Orchestrator OnePlus/BakaSU; dynamic SUSFS ref | SUSFS PRIORITY_UID_FILTER=n vì NoMount sở hữu getpriority; BPF_STREAM_PARSER=n; bỏ protected list | Cao; NoMount chủ đích vắng tại test05, không sao chép lý do tắt filter |
| [wild-oneplus](https://github.com/WildKernels/OnePlus_KernelSU_SUSFS) | `34eae44087999a2d5d1371b3fb1551fad711d32b` — Orchestrator OnePlus KSU/SUSFS | Priority filter y, BPF conditional, BBG/Droidspaces/blacklists optional; bỏ protected list | Cao: task/kernel/FS signatures và module loading cần nghiệm thu riêng |
| [kernelsu](https://github.com/tiann/KernelSU) | `339c2ac700e71ed2f33067dab137fc5a74b56725` — KernelSU latest release metadata v3.3.1 (khác main SHA) | Supercalls/IOCTL, kprobes và syscall hooks; không phải drop-in BakaSU | Cao: manager ABI khác, phải thay cả root stack |
| [kernelsu-next](https://github.com/KernelSU-Next/KernelSU-Next) | `448405a12cf4a9c555b6186a9a29bb74b0005c9a` — KernelSU-Next release metadata v3.4.2; dev inspected | Feature selinux_hide + SUSFS LKM-facing avc spoof/fprobe slow_avc_audit | Cao: mode khác, không thêm vào SUSFS manual5/5 |
| [bakasu](https://github.com/Baka-SU/BakaSU) | `99ff0a27ca5477180da6d70e7387b91b0a9aa5b7` — BakaSU main; no latest-release API object | Pin test05cac1e793 → head99ff0a27: six files changed, SELinux auto/legacy/policy-generation paths | Trung bình/cao; liên quan policy chung, không chỉ cosmetic, không tự nâng pin |
| [sukisu-ultra](https://github.com/SukiSU-Ultra/SukiSU-Ultra) | `1439545f12bffe0263690ba862139b70ee5f20cf` — URL redirects SukiSU-Nova; release metadata v3.0.0 | Kconfig KSU depends KPROBES&&EXT4_FS; optional KPM; root API/driver riêng | Cao: KPM và framework swap không giải quyết thiếu chứng cứ Garuda6 |
| [resukisu](https://github.com/ReSukiSU/ReSukiSU) | `99ff0a27ca5477180da6d70e7387b91b0a9aa5b7` — URL redirects Baka-SU/BakaSU | SHA giống hệt BakaSU; không phải một nguồn xác nhận độc lập | Không đếm trùng; áp cùng đánh giá BakaSU |
| [susfs](https://gitlab.com/simonpunk/susfs4ksu) | `a5baf90df53511ea60629f079e328fa05e1f2a38` — gki-android14-6.1 header v2.4.0 | Pin f76b81f2 → heada5baf90: đúng một dòng uid>=90000 true→false tại susfs.c:812 | Trung bình: đổi semantics UID isolated/multiuser, cần tests; không chứng minh fix Garuda6 |
| [anykernel](https://github.com/osm0sis/AnyKernel3) | `41f04bdb4ee30a44e429c2c1131d5e8bb32b15f1` — osm0sis master41f04bdb, đúng pin test05 | Core tiêu thụ biến UPPERCASE; split_boot/flash_boot; auto vbmeta theo ảnh | Giữ nguyên; script mẫu upstream cho thiết bị khác không copy nguyên |
| [garuda](https://github.com/kikyps/GarudaDefender) | `metadata-only` — GarudaDefenderv5.0.1 distribution/README | Repo chỉ APK+README+img+version; marketing anti-hook, không định nghĩa Hiding module6 | Không có mapping đã chứng minh; tránh vá kernel theo mã6 |
| [duck](https://github.com/eltavine/Duck-Detector-Refactoring) | `e246cb67c2b8dfb2dde0cbc514f6fde92067612c` — Duck Detector Refactoring, không đồng nhất mọi bản Duck APK | Open-source evidence/kernel/SELinux/HMA/seccomp/memory/attestation probes | Nguồn vector tốt; không suy probe của Garuda/Chunqiu từ tên gọi |
| [native-detector](https://github.com/reveny/Android-Native-Root-Detector) | `7eb21276bd5da4573b6fb2b1356b513bf1068ea7` — Android Native Root Detector public wrapper | Không thấy native implementation trong checkout; không xác minh logic lõi | Giới hạn nguồn rõ ràng |
| [trickystore](https://github.com/5ec1cff/TrickyStore) | `55d65f305e04110b87210d86cc12b64a1b7e151d` — Release branch55d65f30; implementation closed since1.1.0 | README mô tả leaf/cert generation; xử lý kết quả attestation | Userspace; không khôi phục TrustZone/OEMCrypto/L1 bằng kernel |
| [teesimulator](https://github.com/JingMatrix/TEESimulator) | `06f9f2ee11b86c5144a1f345f70f8fb23cae4493` — dev06f9f2ee; source inspected | Software KeyMint in keystore; real hardware khác; root-of-trust harvest; private key không kèm | Userspace security/keystore risk; không port vào kernel |
| [hma-uid](https://github.com/qq2070006042-create/hma-oss-uid) | `853aeac70f322d17bdcd6ff01d39a83c524dd109` — HMA OSS fork853aeac7, UID engine0.2.8 provenance | getpriority seccomp user notification; README và HIDE_PROCESS có khác biệt lịch sử | Không KMI trực tiếp; gây timing/seccomp/PM consistency artifacts |
| [rezygisk](https://github.com/PerformanC/ReZygisk) | `bfa54ef5bb55a3dfd43c6309db950ef1327a6553` — ReZygisk mainbfa54ef5 | Userspace Zygisk implementation | Không KMI trực tiếp; inject/memory footprint riêng |
| [zygisk](https://github.com/Dr-TSNG/ZygiskNext) | `a638ed1d6a60f8cd732b07223a95fcadf7ec09f2` — ZygiskNext maina638ed1d | Userspace loader/distribution; không chứng minh mọi native code mở | Giữ một loader; không stack đồng thời |
| [vector](https://github.com/JingMatrix/Vector) | `6f6b976e3315c158d501f743c3c609e80cae7ec8` — Vector master6f6b976e | Userspace ART hooking framework | Không vá kernel để che native trampolines |

## Đối chiếu mã nguồn có giá trị nhất

1. Ba orchestrator cùng source Ace3V65c303/modulesce7f91 và AndroidClang17/pahole1.23,
   nhưng cùng dùng cách xóa mọi abi_gki_protected_exports. Đây không phải cải tiến đáng port:
   mất bảo vệ349 symbol để sửa19 là quá rộng. Research chỉ gia cố việc giữ330 byte-for-byte.
2. HUANG action.yml:918, Bouteille:983, Wild:908 là lệnh xóa list; Bouteille
   .github/scripts/apply_susfs.sh:228–239 giải thích UID filter xung đột với NoMount của họ.
   test05 không có NoMount: không suy ra phải tắt PRIORITY_UID_FILTER.
3. SUSFS header vẫnv2.4.0. Diff chính xác so pin test05 chỉ một dòng:
   susfs_is_uid_allowed_for_sus_path(uid>=90000) trả false thay true. Comment nói true
   là UID bị chặn thấy path; tên hàm dễ hiểu ngược. Như vậy thay đổi này bỏ việc hide
   mặc định cho dải đó, không phải lời hứa che mọi isolated UID tốt hơn. Chưa port:
   cần test UID app/isolated/work-profile/multiuser cùng manager filter bitmap.
4. BakaSU upstream6 files96 additions/106 deletions; có sửa policy generation/context
   và legacy auto SELinux, không đơn thuần một tùy chọn UI. Test05 đang manual mode:
   selinux_hide.c chọn susfs implementation nếu có selector. Không trộn Next auto/fprobe
   vào manual5/5 chỉ vì API có tên giống nhau.
5. Native osm0sis41f04bdb đúng pin hiện tại. anykernel.sh test05 dùng BLOCK,
   IS_SLOT_DEVICE, RAMDISK_COMPRESSION, PATCH_VBMETA_FLAG, NO_BLOCK_DISPLAY chữ hoa,
   đúng core. `split_boot` bỏ unpack ramdisk, `flash_boot` xử lý ảnh; không copy mẫu
   maguro/dump_boot từ upstream vào Ace3V. PATCH_VBMETA_FLAG=auto không bảo đảm
   mọi máy Android16 cần cùng một hành vi: do định dạng ảnh và AVB mà core nhận diện.

## Quét toàn bộ export-provider evidence, không nới allowlist

`provider-protected-inventory.tsv`: 349 collisions thực tế trên25 module xuất symbol,
19 thuộc rfkill/TIPC đã có chứng cứ allowlist;330 còn lại giữ protected. Toàn bộ bảng
exports có294 module xuất symbol; inventory ROM có632 tên module (không phải module
nào cũng export). Không có provenance đầy đủ partition/signer cho mỗi basename trong
provider-inputs.tsv, vì vậy chưa kết luận tất cả330 đều bị deny hoặc tất cả trusted.
Một số GKI/system modules có trust/signature khác. Báo cáo coverage không được đổi
thành cổng blanket fail hay tự bỏ330. Vendor_dlkm full-runtime acceptance còn cần
module provenance/signature/load evidence ngoàiCRC và các46 consumers đã kiểm.

## Telegram và giới hạn nguồn

- [Garuda channel message17](https://t.me/garudadefender/17):15-10-2026, mô tả phát hiện
  LSPosed dù invalidate inline hooks; chỉ là claim/demo vendor, không mô tả mã6.
- [Public SUSFS module update](https://t.me/yuriiroot/5194):23-11-2026, công bố hỗ trợ
  2.4.0 và suy đoán2.5; kiểm source thật vẫn2.4.0.
- Telegram search "TEE environment untrusted", Vivo+Widevine không có kết quả hữu ích.
  Nhiều bài OnePlus L1 chỉ hỏi trợ giúp/dịch vụ quảng cáo, không đủ bằng chứng sửaL1.
- DDG trả HTTP202 trang challenge, XDA403. Chuyển sang GitHub search/API, primary
  AOSP/Google sources; không coi trang challenge hoặc snippet là tài liệu đã đọc.
- Không có source Garuda detector/mapping6, native implementation NativeDetector,
  hoặc source xác thực mọi bản Chunqiu/Momo/TBChecker. Các mục đó gắn UNKNOWN,
  không gán một syscall cụ thể mà không có bằng chứng.
