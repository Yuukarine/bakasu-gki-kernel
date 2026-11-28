# 03 — Root detection/hiding: ma trận kỹ thuật và giới hạn chứng cứ

## Kết luận trước: Garuda “Hiding module (6)” chưa có mapping đã xác minh

GitHub [GarudaDefender](https://github.com/kikyps/GarudaDefender) hiện chỉ phân phối
APK/README/images/version; không có implementation để liên kết mã6 với một syscall,
SUSFS feature hay module cụ thể. README và [Telegram17](https://t.me/garudadefender/17)
nói anti-hook/LSPosed, không công bố semantics mã6. Search GitHub issues và Telegram
không tìm được bằng chứng tái lập mapping chính xác. Vì vậy **không chốt “6 = UID
filter/seccomp/HMA”**, không vá kernel dựa vào con số. Đây là UNKNOWN, không phải
kết quả PASS hay kết luận Garuda báo sai.

Nguồn mở có giá trị là [Duck Refactoring ở e246cb67](https://github.com/eltavine/Duck-Detector-Refactoring/tree/e246cb67c2b8dfb2dde0cbc514f6fde92067612c).
Đó là bản source cụ thể, không mặc định đồng nhất APK Duck khác hoặc Garuda/Chunqiu.
`feature/dangerousapps/EVIDENCE.md:250–309` mô tả raw getpriority/UID visibility,
seccomp interference; cùng tài liệu mô tả PackageManager/callback controls và
trường hợp kết quả không đủ coverage. `feature/selinux/EVIDENCE.md` phân biệt
negative observation với chứng minh không có policy hiding. Nên dùng cách phân
loại “observed / unavailable / inconclusive”, không biến timeout thành detection.

## A. Tầng kernel / SUSFS (không thay trong phiên này)

| Bề mặt / feature | Điều kernel có thể tác động | KMI/ABI và ổn định | Dấu vết ngược / cách đánh giá |
|---|---|---|---|
| sus_path | Lọc path ở VFS theo UID/bitmap/policy | Thêm field vào inode/dentry hoặc thay inline có thể đổi ABI; source integration-specific | ENOENT ở lookup nhưng readdir/statx/readlink còn thấy tạo bất nhất; app khác/user khác không cùng góc nhìn |
| sus_path_loop | Worker tái áp rule với path/inode đổi | Lifetime/RCU/workqueue và chi phí quét; không tự động an toàn vì không export symbol | Race giữa listing và lookup; chu kỳ đổi inode có thể quan sát |
| sus_mount | Biểu diễn mount/procfs và namespace | mount/vfsmount và seq iteration nhạy layout/lifetime | mountinfo/mounts/statfs/device ID/parent IDs không nhất quán |
| hide_sus_mnts_for_non_su_procs | Runtime static key cho góc nhìn non-su | Kconfig=y không đồng nghĩa runtime=1; tương tác thứ tự module mount | Upstream susfs.c:835–836 mặc định false để zygisk nhận mount; ép mặc định khác có thể làm hỏng loader |
| sus_kstat / statx | Giá trị metadata file | Không đổi struct public không có nghĩa không ảnh hưởng race/behavior; phải full CRC | Size/ino/dev/btime/path khác nhau giữa API, descriptor cũ và pathname |
| sus_map | Biểu diễn maps/smaps theo luật | vm_area/mm và seq reader cần rà kỹ; không che nội dung bộ nhớ của chính app | /proc/maps đã lọc nhưng dl_iterate_phdr, mprotect state, native integrity vẫn quan sát được |
| memfd / anonymous rwx/r-x | Kernel quản lý mapping và procfs; tên/permissions chỉ là metadata | Can thiệp executable mappings rộng dễ phá ART/JIT, browser và security model | memfd/r-x không tự chứng minh root; JIT hợp lệ cũng dùng. Xóa dòng maps không xóa injected code/trampoline |
| open_redirect | Chuyển hướng một số open theo luật | Permission/lifetime/FD semantics và TOCTOU cần kiểm tra | open trả nội dung khác stat/lstat/readlink/cached fd; không giải quyết cert ký bởi TEE |
| spoof_uname | Runtime thay uname được kernel trả cho caller | Kconfig feature != config manager đã gửi/enabled; không thay bytes Image thật | uname khác /proc/version/banner/IKCONFIG là dấu bất nhất; không dùng uname spoof làm provenance build |
| spoof_cmdline_or_bootconfig | Thay góc nhìn procfs/cmdline/bootconfig | Không đổi root-of-trust hardware; preserve actual boot and AVB | Properties/cmdline/KeyMint signed root-of-trust có thể trái nhau |
| avc_log_spoofing | Runtime static key sửa biểu diễn AVC theo policy | Đã dùng manual SUSFS; không thêm hook cùng slow_avc_audit của Next | JSON=true nhưng module runtime0 có thể do chưa apply, sai controller hoặc disable muộn; đọc đúng controller trước kết luận |
| selinux_hide | Bản manual đầy đủ attr/current/context/access/status | Giữ5/5; thêm auto fops hook trùng gây recursion/lifetime/crash; CRC0 chưa chứng minh không deadlock | status page policyload/sequence, context/access và policy visibility cần nhất quán trong app domain; root shell không đại diện untrusted_app |
| try_umount | Quy tắc mount namespace cho non-root app | Unmount broad có thể phá app data/SDK hoặc root tools, không thể chỉ suy từ flag | Namespace/dependency bất nhất; không bật hàng loạt theo một module config chung |
| getdents64 / readlink / procfs / sysfs | Nguồn dữ liệu native bên dưới PackageManager | Đổi syscall ABI/usercopy/iteration dễ phát sinh corner case; giữ errno chuẩn | Dentry tồn tại nhưng app inventory biến mất; sysfs/module count và device topology không đồng nhất |
| overlayfs / loop / ext4 / erofs | VFS backing/mount topology | Không thay filesystem type/structure chỉ vì detector; EROFS/ext4 khác có thể là ROM bình thường | Hiding mount không đồng nghĩa device/rdev/fstatfs/loop backing đều biến mất |
| sucompat | Kernel root compatibility exec/access hooks và authorization | Giữ root authorization; không mở rộng caller hay sửa cred tùy tiện | Hook có thể có observable path behavior; tắt có thể làm hỏng su dùng hợp lệ |
| PRIORITY_UID_FILTER | KSU/SUSFS priority/UID query handling | UID-range, kernel semantics, multiuser và manager rules phải cùng phiên bản | Chồng seccomp user-notif có thể double-filter/latency hoặc PM/syscall mismatch; chưa có chứng cứ cần tắt trên test05 |
| Binder/netlink/socket/ioctl hooks | Hệ thống truyền thông và process identity | Rất cao khi sửa cred/sk_buff/task_struct/dispatch, có thể hỏng NICM/DSI | Không chọn hook broad để sửa mã detector; test05 đã có bài học TIPC transport độc lập hiding |

Các feature SUSFS liệt kê được kiểm chứng source tại `source-evidence.tsv` và
[SUSFS v2.4.0 source](https://gitlab.com/simonpunk/susfs4ksu/-/tree/a5baf90df53511ea60629f079e328fa05e1f2a38).
Không phải mọi feature là một Kconfig symbol riêng. AVC/static-key/runtime knobs có
thể không hiện dưới dạng một CONFIG_* riêng trong IKCONFIG.

### Thay đổi upstream cần theo dõi, chưa port

Pin f76b81f2 → a5baf90 chỉ đổi `susfs.c:812`: UID>=90000 return true→false.
Comment của hàm: true là UID **bị ngăn thấy path**, không phải “được phép thấy”.
Vì vậy đây là thay đổi semantics cho dải UID, cần kiểm isolated UIDs/multi-user,
không quảng bá là universal hiding fix. BakaSU current99ff0a27 sửa policy generation
và SELinux legacy/auto so cac1e793; có shared sepolicy helpers nên không kết luận
hoàn toàn không liên quan manual6.1, cũng không tự nâng pin trong research này.

## B. Userspace: kernel không phải nơi sửa mọi detection

| Thành phần | Tác động thực tế / nguồn | Có cần patch kernel? | Rủi ro dấu mới |
|---|---|---|---|
| HMA / hma_oss_zygisk | Lọc package inventory / framework; fork [hma-oss-uid853aeac7](https://github.com/qq2070006042-create/hma-oss-uid/tree/853aeac70f322d17bdcd6ff01d39a83c524dd109) tích hợp UID engine0.2.8 | Không để triển khai PM filtering; cần giữ kernel semantic chuẩn | PM/getChangedPackages/Intent callbacks/native UID lookup khác nhau; seccomp listener và latency có thể bị probe |
| cq_uid_seccomp / UID- | Seccomp user notification với broker trên target process; SOURCE.md mô tả tích hợp vào HMA | Không port broker vào kernel để che filter | Inherited filters, notify precedence, errno/timing; HIDE_PROCESS.md cũ còn nói module rời trong khi SOURCE/README mới nói tích hợp |
| zygisksu/ZygiskNext/ReZygisk | Loader/injection/process lifecycle | Không đổi kernel chỉ để che một loader | Modules/libs/memfd/trampoline/companion/thread; xếp nhiều loader làm chẩn đoán khó hơn |
| zygisk_vector / Vector | ART/LSPlant/Xposed-family hooks | Không phải GKI root hook | Native code integrity/ART/stack traces, callback khác; đổi /proc/maps không hoàn tác patch trong process |
| auditpatch | Tên cộng đồng gồm nhiều bản; chưa xác thực một source/version duy nhất | Không áp một “auditpatch” vô danh vào kernel | Có thể làm mất log cần chẩn đoán, không chứng minh sửa SELinux runtime |
| Attestation interceptors | TrickyStore / TEESimulator ở keystore/certificate | Không sửa TrustZone bằng Linux | Provider/crypto/operation-lifecycle/timing/root-of-trust mismatch; không tương đương OEMCryptoL1 |

Không thiết lập module/config trên điện thoại trong chiến dịch này. Trích dẫn source
là nghiên cứu kiến trúc, không chứng minh một bộ cài bất kỳ vượt app cụ thể.

## C. Tình trạng bằng chứng theo app và năm

| App / nhóm | Nguồn quan sát được 2025–2026 | Điều chưa được chứng minh |
|---|---|---|
| Garuda Defender | Public repo distribution v5.0.1; Telegram15-10-2026 demo anti-hook | Mapping Hiding module6; universal kernel/userspace fix |
| Duck Detector | Source refactoring hash e246cb67; evidence docs phân rõ coverage; PM/UID/seccomp/SELinux/TEE probes | APK đang cài có đúng hash/version source; detection ngoài scope mô hình |
| Chunqiu Native Check | Telegram list nhắc v4.6.3; UID seccomp code/fork mô tả integration | Source detector/version/signature chưa xác thực; không gán kết quả từ tên sản phẩm |
| Momo / Native Detector / TB Checker | Momo xuất hiện trong community list; NativeDetector public wrapper đã đọc, native code vắng | Không có source đầy đủ đã kiểm chứng cho mọi bản và mọi tín hiệu |
| APatch/KSU/Zygisk detector | Loader/root artifacts, syscall/framework/memory khác là lớp vector có thật | Mỗi app có thể dùng rule/version riêng; không suy label giống nhau là cùng code |
| Ngân hàng / game anti-cheat | Có thể kết hợp local integrity, server policy, app identity, attestation, behavioral signals | Không có test runtime/ủy quyền/app telemetry trong phiên để xác nhận pass hoặc chốt một patch |

## Khuyến nghị cụ thể cho “Hiding module (6)”

1. Ghi chính xác phiên bản APK/signature, nguyên văn báo cáo và feature đang bật;
   đối chiếu cùng app UID/domain. Root-shell thấy sạch không nghiệm thu app sạch.
2. Khi người dùng sẵn sàng thực nghiệm, dùng ma trận một biến với cùng kernel:
   baseline tối thiểu → một loader → HMA → UID filter, ghi cả kết quả không hoàn tất,
   thời gian và lỗi chức năng. Không thay nhiều module lẫn kernel cùng lúc.
3. Ưu tiên bỏ sự trùng lặp framework/UID filtering khi đã chứng minh xung đột;
   không hứa “thêm một module” sẽ làm ít detection hơn. Lưu ý benchmark tự tạo keys
   hoặc start app là thao tác ghi trên thiết bị: chưa thực hiện trong audit chỉ đọc.
4. Không clear taint/falsify IKCONFIG, không chặn app_zygote toàn cục, không gỡ
   audit/security/module-signature/SELinux checks, không xóa330 protected exports.
5. Nếu chưa chứng minh detection thuộc kernel, giữ nguyên Image test05. Hai mục
   đáng làm ngay là provenance chính xác và bộ test fail-closed, đã triển khai cổng
   protected-list integrity thay vì patch hiding suy đoán.
