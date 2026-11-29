# Báo cáo staging đa thiết bị — CHƯA RELEASE

## Kết quả đã quan sát
Đã qualification thật 5/5 nhánh AOSP. Tiếp nối từ af6be6a: **Pixel7/panther và Pixel8/shiba firmware4K đạt ci-verified**, tái sử dụng đúng parent Image đã build; không có chứng nhận runtime Tensor. **6.18 BakaSU+SUSFS vẫn PARTIAL; OnePlus12/12R mới vẫn BLOCKED**, đã ghi bằng chứng cụ thể, không coi là hoàn tất triển khai. Xem mục tiếp nối ở cuối và 05-partial-gap-followup.md.

Nhánh công việc: `feat/multi-gki-architecture`; nền `9b7ddedb696480f6a8c7dde55426946f4fb53bc1`. Năm build qualification chạy tại `ca13629e50898d78dbc246eb5b8f3caea57fb10d`; các commit sau bổ sung discovery, diagnostic và kiểm thử host. Không coi kiểm thử host là build lại Image.

## Ma trận build thật
| Target | Linux release | Clang / LLD / pahole | Google symbols | missing / CRC | Build CI | QEMU + Active SUSFS | Staging |
|---|---|---|---:|---|---|---|---|
| android14-6.1 | `6.1.182-android14-11-gdd2874e8da55` | 17.0.2 / 17.0.2 / v1.23 | 8912 | 0 / 0 | [46263541526](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46263541526) PASS | init + UAPI PASS | release-ready (ci-verified) |
| android15-6.6 | `6.6.144-android15-8-g3cd1706664f3` | 18.0.0 / 18.0.0 / v1.25 | 9593 | 0 / 0 | [46263544142](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46263544142) PASS | init + UAPI PASS | release-ready (ci-verified) |
| android16-6.12 | `6.12.97-android16-7-g5a9b268fa91d` | 19.0.1 / 19.0.1 / v1.25 | 10719 | 0 / 0 | [46263547252](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46263547252) PASS | init + UAPI PASS | release-ready (ci-verified) |
| android13-5.15 | `5.15.223-android13-8-g7f10d301a299` | 14.0.7 / 14.0.7 / v1.23 | 8714 | 0 / 0 | [46263550127](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46263550127) PASS | init + UAPI PASS | release-ready (ci-verified) |
| android12-5.10 | `5.10.272-android12-9-g4c7c54d52825` | 12.0.5 / 12.0.5 / v1.19 | 7298 | 0 / 0 | [46263553581](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46263553581) PASS | init + UAPI PASS | release-ready (ci-verified) |

Mỗi Image được boot lại bằng QEMU ARM64 tại host; literal logs/exit nằm trong `artifacts/multi-device-qualification/qemu-local-exact.json`. UAPI probe yêu cầu phản hồi thật cho 3 query (`SUSFS_RUNTIME_PASS status=0 queries=3`); banner/printk không đủ. Negative test với kernel không SUSFS được giữ.

### Artifact / SHA256
Tất cả đường dẫn dưới đây là bundle local thật, không phải boot.img. Mỗi target có `SHA256SUMS.txt` và manifest chứa nguồn, toolchain, CI, ABI, QEMU và guard.

#### android16-6.12
Nguồn `5a9b268fa91d4a7dd6501b35be8cd969e4cff1fd`; Google baseline SHA256 `4c65c35b9e122a7280cda4872bfa8ec24139b2bb1ffcd7e0da7d44ba94e38b9b`.
| File tuyệt đối | SHA256 |
|---|---|
| `/home/yuukari_ne/My-Project/custom-phone/kernel-build/staging-release/android16-6.12/Image` | `59708062978aea4ae69f3c9dad099d784cd43265d51eca7b8ca1421d74a9d2e2` |
| `/home/yuukari_ne/My-Project/custom-phone/kernel-build/staging-release/android16-6.12/Image.gz` | `a0b6645305d9f864c0f8cf4baf6eb1fdb5d56c1d1413737f472f7442ff8c159e` |
| `/home/yuukari_ne/My-Project/custom-phone/kernel-build/staging-release/android16-6.12/Image.lz4` | `e1dc874a05152863b530de745554a98211d4c1f086fd7d772d56c036d4b2f43e` |
| `/home/yuukari_ne/My-Project/custom-phone/kernel-build/staging-release/android16-6.12/android16-6.12-AnyKernel3.zip` | `5e74ecb7123d57f449aef49f1adf515a13c29fc9493a391b0487ed743927f511` |

#### android13-5.15
Nguồn `7f10d301a2991079a8f0cdae012be88fd43f939c`; Google baseline SHA256 `6e6e965f98b301371bbdf541b6537a2e3bd54c42efbb6d96225533ad59465f06`.
| File tuyệt đối | SHA256 |
|---|---|
| `/home/yuukari_ne/My-Project/custom-phone/kernel-build/staging-release/android13-5.15/Image` | `ac68e22adcb3bba42146548137e70692215e030ae3e4c0a5a34a22a80b9d3b1c` |
| `/home/yuukari_ne/My-Project/custom-phone/kernel-build/staging-release/android13-5.15/Image.gz` | `7226e77fd7eb7510d8d63ad5f73eaec9d7ab2b88df73c28c91c75379f586acf9` |
| `/home/yuukari_ne/My-Project/custom-phone/kernel-build/staging-release/android13-5.15/Image.lz4` | `1728258a1989022bd4bd9a4e92e93b284dc7692f4940b6ff85c4ee1ed0364e45` |
| `/home/yuukari_ne/My-Project/custom-phone/kernel-build/staging-release/android13-5.15/android13-5.15-AnyKernel3.zip` | `00b273fa699414093ae430a67c99628b32e10ada95caef2299e7ad0454933375` |

#### android12-5.10
Nguồn `4c7c54d5282535632ad82a459d9a58e130a0452c`; Google baseline SHA256 `340368dd2e6d0091f33727e097934d094c8b434c217188e7171f042193cbe3c0`.
| File tuyệt đối | SHA256 |
|---|---|
| `/home/yuukari_ne/My-Project/custom-phone/kernel-build/staging-release/android12-5.10/Image` | `a67ccfa8c55075bf9d97a1cad88a155aca887a491bf747696e90480e0f381e65` |
| `/home/yuukari_ne/My-Project/custom-phone/kernel-build/staging-release/android12-5.10/Image.gz` | `319d1fcb88db03c049930e77a84571d04cd30aabb34122b0f49a529ff105fef4` |
| `/home/yuukari_ne/My-Project/custom-phone/kernel-build/staging-release/android12-5.10/Image.lz4` | `022e3fe5c5a0cce9b0e0d292e7ae8c4738c0fe294e1370fbd66d9f31fc8b6768` |
| `/home/yuukari_ne/My-Project/custom-phone/kernel-build/staging-release/android12-5.10/android12-5.10-AnyKernel3.zip` | `dafb075d582dadcebbb46c0e2e3f3db6b58d94151494ba1149af1ffa03af6653` |

#### android14-6.1
Nguồn `dd2874e8da554a477f07d28d622ef621f6a3dc6c`; Google baseline SHA256 `b8390723c365e634f8d95ed30286cc6c0b4fd9e57d8b4ea27973715f19c4d18b`.
| File tuyệt đối | SHA256 |
|---|---|
| `/home/yuukari_ne/My-Project/custom-phone/kernel-build/staging-release/android14-6.1/Image` | `bf30027212b46ac3dada917c06e4f52aeb927af937dbecc4d422b8e33ce0f2e7` |
| `/home/yuukari_ne/My-Project/custom-phone/kernel-build/staging-release/android14-6.1/Image.gz` | `b0b6175ca6de67210af99c27f9d9f55e81a6588bf884d00ac1267063f2de3979` |
| `/home/yuukari_ne/My-Project/custom-phone/kernel-build/staging-release/android14-6.1/Image.lz4` | `61cf9310d0a9e1a2ce73307b37f166c5d3dc9601cac18ab91fe5c8c5649220e8` |
| `/home/yuukari_ne/My-Project/custom-phone/kernel-build/staging-release/android14-6.1/android14-6.1-AnyKernel3.zip` | `22939401653be42786b49e6d81229854e2354c1ca22ea2aaacb080e40eb43911` |

#### android15-6.6
Nguồn `3cd1706664f344d49a9e203497481f40873e7b92`; Google baseline SHA256 `99c16803f6de06c41f6b5997891f02d432ac12ebb566df9b65080ba4b2a96dbc`.
| File tuyệt đối | SHA256 |
|---|---|
| `/home/yuukari_ne/My-Project/custom-phone/kernel-build/staging-release/android15-6.6/Image` | `7e718eaf9e3891af19d27e57b8a35557f55b19c1aff1817e236af9ebb3616348` |
| `/home/yuukari_ne/My-Project/custom-phone/kernel-build/staging-release/android15-6.6/Image.gz` | `7c35bc3c8f84208afd9216c85877b55ecb8953feace55a3004b0e9cd965ffc90` |
| `/home/yuukari_ne/My-Project/custom-phone/kernel-build/staging-release/android15-6.6/Image.lz4` | `568c3899f9004cabe2ab81004be0cbed9484de43f188d185c104e765c9b250b2` |
| `/home/yuukari_ne/My-Project/custom-phone/kernel-build/staging-release/android15-6.6/android15-6.6-AnyKernel3.zip` | `2efa4cb99e49d3b4838e23ce83acacffcd1c196985bcab43797414ff6f0a7321` |

## Tính tương thích và Samsung guard
Các fixture phủ Xiaomi/RedMagic/Lenovo/Pixel/Nothing/Motorola/Sony/ASUS/Vivo/iQOO với boot v3/v4, raw/gzip/lz4/lz4-legacy, ramdisk-less và init_boot giữ nguyên. Đây là kiểm thử định dạng/installer, không phải chứng nhận mọi SKU. Manifest profile hiện khai báo Xiaomi/RedMagic/Lenovo; các họ còn lại chỉ là ứng viên GKI chuẩn cần kiểm tra KMI/module/firmware tương ứng.
Generated universal installer kiểm tra 5 property Samsung không phân biệt hoa/thường **trước source AK3 core**, vì core có setup tìm phân vùng. 9 ca host/profile gồm 5 Samsung property negatives, sai KMI, thiếu identity và positive. Sai nhánh major.minor/androidXX bị abort. Alias/trailing-slash template được canonicalize để không bỏ guard. Validator từ chối Samsung. Không có profile hay patch đặc thù Samsung.

## Ace 3V vàng — hardware-verified mốc cũ
Build tham chiếu Ace3V run `46146512176`. `test-05` được giữ byte-for-byte; runtime 4G/gọi thoại/Wi-Fi là nghiệm thu lịch sử của người dùng, không phải lần chạy ADB mới. Không chạy adb/fastboot.
15.615 stock exports + 3.081 WLAN imports + 2.642 cellular imports/46 module: recheck thực tế missing_provider=0, missing_symbol=0, changed_crc=0. Protected còn330, rfkill15, TIPC4, SELinux manual5/5. Clang17r487747c/pahole1.23; profile/build/Kconfig và hai anykernel.sh gốc giữ nguyên.
ZIP `/home/yuukari_ne/My-Project/custom-phone/kernel-build/local-builds/test-05/ace3v-ak3-test-05.zip` SHA256 `77c823cffaec54f47da3a18240ac2c7a2fc2376660122d204bf53679da62f0ef`.
**ZIP vàng không có Samsung guard mới**: không sửa artifact đã nghiệm thu để tạo bằng chứng guard giả. Chỉ các universal bundle mới có guard. Metadata tham chiếu ở `staging-release/legacy/ace3v-test05/manifest.json`.

## Discovery Pixel/android-gs và Oplus — phạm vi chưa được qualification
| Descriptor | Nguồn exact SHA | Kernel quan sát | Trạng thái |
|---|---|---|---|
| pixel/tegu-android16 | `893fbfd2192bc1c4a921f5daf23ea8543c09670d` | xem manifest Google/Tensor | BLOCKED |
| pixel/pixel10-g5 | `chưa xác minh` | xem manifest Google/Tensor | BLOCKED |
| pixel/shusky-android16 | `e33231175e227ee733489d45e3aae3fb9cf159aa` | xem manifest Google/Tensor | BLOCKED |
| pixel/raviole-android16 | `bd0c2456a40bf8c3fc6e2a20354a7b8f4b651261` | xem manifest Google/Tensor | BLOCKED |
| pixel/pantah-android16 | `d37eecb0e22718929ee648af19a8efe251ab7d50` | xem manifest Google/Tensor | BLOCKED |
| pixel/akita-android16 | `03613e807e230b3f5ed5d41f12cc70109fe8b197` | xem manifest Google/Tensor | BLOCKED |
| pixel/lynx-android16 | `69c38396056b88c896e680b3bc4d0c471c1d281d` | xem manifest Google/Tensor | BLOCKED |
| pixel/caimito-android16 | `cdef6011c8645d62360c08c557291cf54d930596` | xem manifest Google/Tensor | BLOCKED |
| pixel/bluejay-android16 | `3ca355a6f41854fae172d47e1234d46035f1127b` | xem manifest Google/Tensor | BLOCKED |
| oplus/sm8550 | `22b8ad7a37dedc4783a1f83a366ff6a53511d8cc` | 5.15.167 | BLOCKED |
| oplus/sm8750 | `e1b346b6b4f4096eb342ae3684838a942fd6f6c4` | 6.6.118 | BLOCKED |
| oplus/sm8650 | `d4ebeebda66f400ef47524375c42ac61b27e66ba` | 6.1.118 | BLOCKED |
| oplus/sm8475 | `a1171b1a497884528b73098e9dd578d2cad45572` | 5.10.226 | BLOCKED |

Pixel: 8 manifest chính chủ đã ghim; bảng Google Android16 ánh xạ Pixel6–9 sang android14-6.1, không suy từ launch kernel. Discovery này không bao trùm profile firmware4K mới ở profiles/pixel/qualified/. Consumer ABI cho hai firmware cụ thể đã được bổ sung ở đợt tiếp nối; vẫn không tuyên bố QEMU đã chạy Tensor modem/sensor/camera. Akita có unresolved common ref; Pixel10 community source6.6.82 chỉ là lead, không giả mạo official SHA. Xem `01-device-compatibility-matrix.md` và `pixel-manifest-pins.json`.
Oplus: 4 nguồn official SM8475/8550/8650/8750 đã ghim và kiểm Makefile/build.config. Chưa enroll bộ stock Module.symvers + ROM consumers/protected policy riêng đủ kiểm chứng; descriptor từ chối build-ready. Không copy allowlist/rfkill/TIPC/SELinux của Ace3V sang SoC khác. Xem `02-oneplus-oplus-matrix.md`. Không có Image/CI/CRC/QEMU nào được bịa cho13 descriptor này.

## 6.18 — kết quả nghiên cứu riêng
Google common `531718cea1e32dd7cc6c91731f0f6a07c8aae153`, release mục tiêu `6.18.39-android17-6-g531718cea1e3`; **Google baseline thật có10.029 exports**, không còn lý do “chưa có baseline”. Clang/LLD22.0.2r596125, Rust1.91.1.p4, pahole1.27 native musl đã xác minh.
SUSFS6.12 `936738f95f99304812a1a6056ee89a30edefb247` không apply sạch ở8path; mount-ID XArray/ownership, hlist/lifetime, namei/readdir/readlink/statx/GUP thay API. Partial trial không được adopt. Chưa có port BakaSU inline+SUSFS6.18 đã qualification. KSUN LKM hoặc fork skipSUSFS không thay thế stack.
Native diagnostic run46264123513 lỗi pha host do trộn glibc Rust libc++ vào musl pahole qua LD_LIBRARY_PATH. Sửa môi trường loader riêng, không hạ toolchain; test regression mới PASS. Retry46265263820 là **pristine diagnostic, không KSU/SUSFS**, không được cấp ci-verified dù build/ABI pristine thành công.
Trạng thái retry tại checkpoint: `completed` / `success`. Terminal evidence: build pristine PASS, Google10.029refs missing=0/CRC=0; Image SHA256 `23577b87a418ba5df2146891b105f3da5620cbefbe82a8ef00c3218bcfbf8570`. QEMU negative lên `/init`, probe trả `SUSFS_RUNTIME_FAIL: absent/uninitialized/invalid UAPI reply`; init exit1 dẫn đến panic dự kiến. Một control init riêng đã boot và poweroff sạch tại host (exit0, không panic/oops/warning), **không có KSU/SUSFS**. Đây không phải clean ActiveSUSFS qualification. Exact logs: `618-native-terminal.json`, `native618-control-exact.json` và CI build log trong evidence directory.
Xem `03-kernel-6.18-research.md` và actual logs trong `artifacts/multi-device-qualification/`.

## LTO6.12
Giữ native LTO=none: Rust+MODVERSIONS yêu cầu GENDWARFKSYMS và GENDWARFKSYMS phụ thuộc !LTO. ThinLTO trial cũ20missing/10.699drift; build mới noLTO10.719refs0/0. Không dùng thay đổi Kconfig để né struct/KMI gate.

## Kiểm thử và giao dịch rollback
Local gates: Rust13 tests + multi-GKI40 tests +12 shell suites PASS, fmt/clippy-Dwarnings/test--locked, ShellCheck/actionlint/YAML/bash syntax/diff-check PASS. Exact command/stdout/stderr/exit trong `artifacts/multi-device-qualification/final-local-gates-exact.json`.
Changed branch: universal AOSP generated Samsung/KMI pre-core guards; host staging/discovery/diagnostic. Cùng input manufacturer=SaMsUnG/release6.1: BASELINE stdout `CORE_TOUCHED\nFLASH\n`, stderr rỗng,exit0; MODIFIED stdout rỗng,stderr `ABORT: Samsung devices are not supported\n`,exit1; ROLLBACK khôi phục stdout/exit0 và hash/mode pristine. Bốn role thật ở `artifacts/test05-transaction/`, verification chứa command/input nguyên văn.

## Điều kiện hoàn thành còn thiếu
1. Pixel: enroll exact firmware consumers/protected/boot datasets và qualify source Tensor theo từng manifest; QEMU virt không thay physical firmware proof.
2. Oplus mới: enroll stock+consumer/protected riêng, resolve toolchain đầy đủ/pahole, qualify minimal allowlist, build và đóng gói từng SKU. Chưa có consumer data thì giữ BLOCKED.
3. 6.18: port toàn bộ API/lifetime theo source native, review không đổi core struct, buildGoogleCRC0/0, QEMUinit+ActiveSUSFS PASS trước khi staging qualified. Native pristine negative không đáp ứng điều kiện này.

## Chỉ khi có GO phát hành riêng
Không lệnh phát hành nào đã chạy. Các lệnh tương lai trong `DRAFT_RELEASE_NOTES.md` chỉ dành cho5 bundle đã qualified; không đưa discovery/6.18 vào nhãn ci-verified.
```bash
python3 scripts/stage_qualified_runs.py --runs docs/multi-device-qualification/QUALIFIED_RUNS.json --output staging-next
for d in staging-next/android*; do (cd "$d" && sha256sum -c SHA256SUMS.txt) || exit 1; done
# Sau GO riêng mới dùng APPROVED_TAG / QUALIFIED_FEATURE_SHA và notes đã duyệt.
```

Không ghi `ALL_MULTI_DEVICE_AND_618_COMPLETE` khi Pixel/Oplus/SUSFS6.18 chưa có toàn bộ kết quả yêu cầu.

## Trạng thái bảo toàn và checkpoint cuối

- Host validation run `46266721025` PASS tại commit `cefedb45eb3659a7d7652b78c1f775bd06b77450`; lần validation docs tiếp theo được ghi riêng trong verification ledger.
- Main local/remote `cd676aa08150c627de84796104ed4baa6aed00b6`; annotated tag object `e02fe2a1eeb50d9a74523a4f60e630d4c8b7c78f`; release/tag inventory không thay đổi.
- `preserved-final.json` đối chiếu64file; không commit `.ko`/ZIP/Image binary, không thay mã C/Kconfig/profile/build Ace3V.
- Cleanup chỉ loại thư mục tạm do chiến dịch tạo; giữ `.tmp/sim_baseline/`, `.tmp/sim_debug/`, tất cả `local-builds/` và staging artifacts.
- Các Phase có yêu cầu chưa thỏa mãn vẫn PARTIAL/BLOCKED; không ghi hoàn tất giả.


## Tiếp nối af6be6a — kết quả đã kiểm chứng

Commit triển khai consumer gate/metadata: `0e7dcae4d73cf09957c77487da593658ae9235c9`;
commit siết policy và12 regression fixtures: `1084f12ccb2ee3a123484e9e0f136df34a278db2`.
Validation code **46270685974 PASS**. Pixel consumer qualification **46270685948 PASS**:
workflow tải lại release-evidence từ build thật46263541526, chạy lại5 gate, Google8912
symbols0/0, QEMU mới init + **Active SUSFS UAPI PASS**, guarded AK3 PASS. Đây không phải
build kernel mới; mọi Image/bundle AOSP cũ được giữ nguyên byte.

| Target | OTA Google | Consumer imports / modules (4K) | missing / CRC | CI | Trạng thái |
|---|---|---:|---|---|---|
| Pixel7 panther | CP1A.260405.005 | 34555 /591 | 0 /0 |46270685948| ci-verified, không hardware-verified |
| Pixel8 shiba | CP1A.260505.005 | 20027 /331 | 0 /0 |46270685948| ci-verified **4K only**,320module16K chưa qualified |
| native6.18 | pristine common531718cea1e3 | Google10029; chưa có integrated consumer/stack build | pristine0/0, integrated N/A |46265263820 pristine| **PARTIAL**, không ZIP KSU/SUSFS |
| OnePlus12EU CPH2581 | chưa enroll được OTA hợp lệ |0 enrolled, ABI chưa chạy|N/A|không có build mới|**BLOCKED** |
| OnePlus12REU CPH2609 | link Oplus trả2306/body:null |0 enrolled, ABI chưa chạy|N/A|không có build mới|**BLOCKED** |

Pixel Linux release candidate: `6.1.182-android14-11-gdd2874e8da55`;
stock firmware `6.1.145-android14-11-gfa1d6308d1fe-ab14691759`.
Cả hai bootv4/ramdisk0/lz4-legacy; giữ stock init_boot/vendor_boot.
Hai archive Google đã stream toàn bộ và khớp checksum công bố; mọi partition/operation
cũng được hash kiểm chứng. Metadata, vermagic, imports/exports và provenance được commit;
không commit `.img`, `.ko` hoặc ZIP firmware.

Hai target Pixel dùng chung bundle bất biến ở
`/home/yuukari_ne/My-Project/custom-phone/kernel-build/staging-release/android14-6.1/`:
- AK3 `android14-6.1-AnyKernel3.zip`: `22939401653be42786b49e6d81229854e2354c1ca22ea2aaacb080e40eb43911`
- Image: `bf30027212b46ac3dada917c06e4f52aeb927af937dbecc4d422b8e33ce0f2e7`
- Image.gz: `b0b6175ca6de67210af99c27f9d9f55e81a6588bf884d00ac1267063f2de3979`
- Image.lz4: `61cf9310d0a9e1a2ce73307b37f166c5d3dc9601cac18ab91fe5c8c5649220e8`
Không chuyển kết quả consumerCRC0/0 thành cam kết boot/phần cứng Tensor; QEMU là virt.

6.18 đã có exact reject log/8path và native line/hash audit trong
`docs/multi-device-qualification/evidence/partial-gaps/`. Các lỗi allocator XArray/IDA,
counteru64/atomic64, mount hlist/lifetime, namei/readdir/statx/GUP chưa được port hoàn chỉnh.
Không có integrated build nên không bịa CRC/symbol drift; pristine10029/0/0 không được
đánh tráo thành GoldenStackPASS. Giữ nguyên Google CRC table và protected6.18 profile.
OnePlus đã thử API mới chính thức ứng dụng, repair API, public Telegram/CDN:403/522,
DNS/timeout và responseCode2306 là giới hạn truy cập thực tế, không kết luận mọi OTA
OnePlus trên Internet đều không khả dụng. Không copy allowlist Ace hay hạ baseline_protected.

Local: **13 Rust +40 multi-GKI +12 Pixel fixtures,12 shell suites**; fmt/clippy-Dwarnings/
test--locked/ShellCheck/actionlint/YAML/diff PASS. Năm bundle AOSP đã kiểm lại **đầy đủ5gate
và boot QEMU mới**, đều exit0. Ace recheck stock15615 +WLAN3081 +cellular2642/46module0/0;
protected330, rfkill15/TIPC4, SELinux5/5. Chi tiết exact command/stdout/stderr/exit ở
`artifacts/partial-gaps/five-recheck.json`, `local-gates-final.log`, `ace-recheck.log`.

Ba mũi việc đã **resolved hoặc documented**, không phải mọi target đã triển khai PASS.
CHƯA RELEASE; ZERO-SAMSUNG; không tag/release/main merge/adb/fastboot.

### Kiểm tra bảo toàn và dọn tạm cuối
64/64 tệp được bảo vệ hash-identical;78/78 tệp bundle/evidence cũ giữ nguyên.
Chỉ index staging tổng hợp được mở rộng theo yêu cầu. Đã xóa `.tmp/pixel-fw/`,
`.tmp/oplus-fw/`, `.tmp/partial618/` và các thư mục làm việc phiên này; chỉ giữ
`sim_baseline` và `sim_debug`. Local/remote main `cd676aa08150c627de84796104ed4baa6aed00b6`,
tag object `e02fe2a1eeb50d9a74523a4f60e630d4c8b7c78f`, toàn bộ tag/release inventory
đều giữ nguyên. Chứng cứ machine-readable: `evidence/partial-gaps/final-preservation.json`.
Mọi thay đổi commit chỉ nằm trên `feat/multi-gki-architecture`; không tạo release/tag mới.
CI validation cuối của commit báo cáo được theo dõi riêng, Run ID bàn giao cùng commit SHA.

## Tiếp tục sau bfbcc06 — 3 nút thắt được xử lý trung thực

### 6.18
Đã khôi phục đúng common `531718cea1e32dd7cc6c91731f0f6a07c8aae153`, SUSFS
`936738f95f99304812a1a6056ee89a30edefb247` và BakaSU
`cac1e79355ef451539f5c5ba9dc2bda1c64069de`. Chạy lại `git apply --reject`
trên bản sao: exit **1**, đúng 8 reject paths (`fs/Makefile`, `fs/namei.c`,
`fs/namespace.c`, `fs/open.c`, `fs/readdir.c`, `fs/stat.c`, `mm/memory.c`,
`security/selinux/hooks.c`). No-log signatures được kiểm tra trên source SUSFS tạm,
nhưng chưa tích hợp vào native 6.18. Vì vậy không tạo build/ZIP, không ghi `0/0`
được port stack, không nâng `ci-verified`. Pristine Run `46265263820` vẫn chỉ là
Google baseline diagnostic 10.029 symbols 0/0 với active SUSFS negative control.

### 4K Page-Size Guard
Universal renderer mới chèn guard trước `ak3-core`, sau Samsung/KMI identity:
`getconf PAGE_SIZE`, fallback `/proc/config.gz`, rồi `/proc/self/smaps`; 16K/64K
và unknown đều abort trước core/boot. `tests/test_page_guard.py` chứng minh 4K
được đi tiếp, 16K/64K bị từ chối; historical năm bundle không đổi byte.

### OnePlus 12 / 12R
Không lặp endpoint 403/2306. Đã chuẩn hóa drop-in offline duy nhất:
`/home/yuukari_ne/My-Project/custom-phone/kernel-build/scripts/enroll-oplus-local-ota.sh`.
Đặt **một** `payload.bin` full v2 hoặc `vendor_dlkm.img` vào
`.tmp/oplus-fw/<device>/`, chạy lệnh với `--baseline-protected PATH`. Công cụ
kiểm tra payload/partition SHA256, chỉ nhận full payload, trích `.ko` read-only,
đọc imports/exports/vermagic, bảo toàn protected baseline và sinh allowlist chỉ
cho export có consumer CRC khớp. Kết quả chỉ là `ENROLLED_UNQUALIFIED`; phải còn
map đúng `OnePlusOSS`, build, ABI 0/0, AK3/Samsung/KMI để ci-verified. Không có
OTA tự động hợp lệ trong phiên này, nên 12/12R vẫn **BLOCKED (manual OTA required)**.

## Cuối đợt staging này

Validation cuối guard/drop-in đã PASS trên commit `ba778689d892156c7a9e3a453d3d561ba97af0cd`; không dùng kết quả
CI của parent để giả mạo một Run 6.18. Mọi blocker còn lại đã được xử lý thành một
trạng thái có thể tái lập: 6.18 reject evidence + no-log audit, 4K guard regression,
và Oplus offline enrollment path.

### Validation cuối thực tế

Commit `ba778689d892156c7a9e3a453d3d561ba97af0cd` đã PASS:
- `ci-validate` Run **46275969803** — completed/success.
- `qualify-pixel-consumers` Run **46275687419** — completed/success.

ci-validate chạy trên commit này; Pixel qualification Run **46275687419** vẫn là workflow thành công của commit parent b6 với đúng artifact parent, không có thay đổi kernel giữa hai commit; không release/tag/main merge.
