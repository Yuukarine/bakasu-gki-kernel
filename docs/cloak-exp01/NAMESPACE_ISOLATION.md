# Ace 3V — cô lập namespace minh bạch, chưa triển khai trên máy

## Trạng thái

Hồ sơ `profiles/isolation/ace3v-namespace.json` là **userspace deployment profile**,
không phải kernel build profile. Nó tham chiếu SHA256 profile và ZIP `test-05`
bất biến, không thêm Kconfig, hook, struct hoặc symbol. Không có kernel/ZIP mới.

**Phát hiện chặn:** IKCONFIG trích trực tiếp từ Image trong ZIP vàng chứa
`# CONFIG_PID_NS is not set`. NET_NS, NAMESPACES, PROC_FS, SYSFS, AUDIT và
SECURITY_SELINUX đều `y`. Launcher và verifier từ chối thiếu PID_NS. Không bật
PID_NS trên kernel vàng, không suy luận rằng bật nó sẽ giữ CRC. Một kernel riêng
có PID_NS cần build và đo lại đủ ABI trước khi triển khai bộ launcher này.

## Khung kiến trúc

```
profiles/isolation/ace3v-namespace.json       deployment contract + pin kernel vàng
scripts/launch-ace3v-isolated.sh             preflight + unshare + privilege drop
scripts/verify-ace3v-cloak-runtime.sh        kiểm tra chỉ đọc, bên trong/bên ngoài
scripts/verify_namespace_isolation.py       kiểm tra contract/Kconfig offline
tools/ace3v-isolation/close_fds.c            đóng fd >=3 bằng close_range(2)
tools/ace3v-isolation/Makefile               host/NDK build helper, -Werror
policy/ace3v-namespace/ace3v_diag.cil         domain launcher/payload riêng
policy/ace3v-namespace/file_contexts         nhãn system_ext binaries
policy/ace3v-namespace/ace3v_diag.rc          init service disabled, oneshot
tests/test_namespace_isolation.py           fixtures + Linux namespace smoke thật
tests/fixtures/namespace-platform.cil        compiler fixture, KHÔNG phải policy ROM
```

1. Init hoặc ngữ cảnh platform được cấp quyền tường minh khởi chạy domain
   `ace3v_diag_launcher`, root, với capability setup giới hạn. Không cấp quyền cho
   app/su bất kỳ, không live-load policy, không permissive/dontaudit.
2. Preflight: release đúng từng ký tự, SELinux enforcing và domain launcher đúng,
   flags kernel đủ, toolkit đã enroll, UID 59999 chưa có tiến trình sử dụng.
3. `unshare` tạo PID/network/mount namespace mới; recursive-private propagation,
   mount proc mới, mount sysfs read-only theo netns. Không `setns` vào host.
4. Payload chạy UID/GID 59999 đã được **product reserve**, không supplementary
   group, toàn bộ capability sets rỗng, `no_new_privs=1`, môi trường reset,
   stdin `/dev/null`. Chỉ stdout/stderr là kênh log được bên gọi cấp rõ ràng;
   phải là log sink, không phải host socket/FD mang quyền. Mọi FD >=3 bị đóng.
5. `runcon` chuyển domain qua SELinux exec transition chuẩn. Policy cấp riêng
   `nnp_transition`; không có fallback chạy ở launcher domain. `tini` là PID1,
   reap con và chuyển signal; `--kill-child=SIGKILL` bảo đảm dọn namespace khi
   supervisor kết thúc. Tất cả mount chỉ tồn tại trong namespace, không sửa boot.

Network namespace mới chỉ có loopback (mặc định DOWN); không veth, host route,
bridge, NAT hay thay đổi rmnet/ipam/TIPC/rfkill. Đây là giới hạn kết nối có chủ ý,
không phải cách truy cập mạng host mà che socket. Host vẫn quan sát được các
process theo PID host. Mount namespace **không đồng nghĩa chroot** và không xóa
file host; DAC/SELinux hạn chế truy cập, không làm giả ENOENT/ESRCH. Không dùng
USER_NS trên thiết bị; launcher đã có quyền setup được product cấp.

## SELinux: artifact và giới hạn kiểm chứng

CIL đặt launcher/payload trong domain riêng, chỉ cấp đọc proc/net/sysfs cần thiết,
chạy toolkit và ghi kênh log kế thừa; không cho payload capabilities quản trị,
ptrace, thay enforcing hay nạp policy. Không có rule tắt audit. Domain mới không
làm thay đổi 5/5 SUSFS manual hooks hoặc chính sách hiện hành của app.

Compile CIL với fixture tối thiểu và negative `neverallow` là kiểm tra parser và
invariant, **không phải** compile cùng policy ColorOS. Cần full platform/vendor
policy Android 16, mapping/versioned public policy, file_contexts, product UID
reservation, Android/bionic toolkit được ghim, và neverallow checks OEM. Có thể
cần quyền filesystem/proc subtype cụ thể của ROM; không tự thêm allow rộng hay
chuyển permissive. UID 59999 là đề xuất riêng của deployment, chưa được OEM dành
riêng; kiểm tra `/proc` chỉ chặn trùng tiến trình hiện tại, không chứng minh UID
chưa thuộc package. Không nạp fragment này vào policy sống trong phiên làm việc.

## Build/check chính xác (host)

```bash
cd /home/yuukari_ne/My-Project/custom-phone/kernel-build
make -C tools/ace3v-isolation
# Cần secilc, util-linux, cc, Python3. Host hỗ trợ unprivileged user namespaces:
python3 tests/test_namespace_isolation.py
# Trên runner sudo có mount/net/PID namespace privileges:
NAMESPACE_SMOKE_MODE=sudo python3 tests/test_namespace_isolation.py
python3 scripts/verify_namespace_isolation.py \
  --config artifacts/namespace-isolation/Image.config
```

Lệnh cuối **dự kiến exit 1** với chính kernel vàng: `missing=[CONFIG_PID_NS]`.
Fixture config có PID_NS=y chỉ kiểm tra gate, không được quảng cáo thành kernel
đã build. Smoke Linux thật dùng user namespace (hoặc sudo trên runner), PID1,
network/mount namespace khác host, host socket không xuất hiện trong netns,
capability zero và RSS balance. Nó không kiểm chứng SELinux/4G trên Android.

Helper Android được build bằng NDK do product chọn, không dùng ELF glibc host:

```bash
make -C tools/ace3v-isolation \
  CC="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android35-clang" \
  OUT="$PWD/artifacts/namespace-isolation/android-bin" CFLAGS='-O2 -static'
```

Toolchain NDK, util-linux `unshare/setpriv`, libselinux `runcon`, `tini`, mount,
BusyBox và labels phải được build/enroll qua product; không có binary Android
đã chạy/được chứng nhận trong phiên này. Không dùng ngầm toybox `unshare` có tập
option khác. Cần các options đúng như launcher, không bỏ tùy chọn để chạy tiếp.

## Chạy trên máy chỉ sau khi product integration và kernel prerequisites đạt

Install qua product build: `launch` là launcher, `probe` là verifier;
toolkit đặt tại `/system_ext/bin/ace3v-ns/`, SELinux labels theo `file_contexts`.
Import init rc trong product. Không flash/cài tự động bằng các script ở đây.

```sh
# Root console trên thiết bị, KHÔNG phải lệnh đã chạy trong phiên này:
start ace3v_diag
stop ace3v_diag
# Với payload còn sống, dùng PID host từ /proc do observer có quyền ghi nhận:
/system_ext/bin/ace3v-ns/probe --host "$HOST_PID"
```

Probe mặc định là oneshot; để đối chiếu trong lúc chạy cần product test command
được policy cho phép còn sống, không nhập PID đã thoát. Verifier so PID starttime
trước/sau để phát hiện reuse; không so `smaps` của hai task khác nhau. Nó giữ
`[uprobes]`, Private_Dirty và Anonymous nguyên trạng; chỉ kiểm tra RSS bằng tổng
Shared/Private Clean/Dirty. Capture host AVCs bằng log observer được cấp quyền để
kiểm tra delivery/end-to-end. Config AUDIT=y hoặc không có `dontaudit` chưa chứng
minh audit daemon nhận log; verifier luôn ghi `AUDIT_RUNTIME_DELIVERY=UNVERIFIED`.
Không tạo denial hoặc xóa/điều chỉnh log trong script kiểm tra chỉ đọc.

## ABI / rollback

Không có đổi Image, Module.symvers, Kconfig, core structs hay protected exports.
Recheck `test-05` đủ 15.615 stock / 3.081 WLAN / 2.642 cellular (46 module),
không lấy kết quả này để chứng nhận một kernel mới với PID_NS=y. TIPC/rfkill và
SELinux 5/5 được bảo toàn bằng hash và evidence build cũ; test fixtures bảo vệ
đường chuẩn. Chưa có chứng cứ radio/SELinux runtime mới.

Rollback deployment: stop service để namespace và private mounts mất cùng task;
gỡ product integration qua bản product đã duyệt, không chỉnh policy đang sống.
Bốn role transaction cũ được giữ cùng vị trí và bổ sung snapshot/giao dịch của
verifier; rollback kiểm trên bản sao riêng, không thay artifact vàng.
