# Ace 3V — cô lập namespace minh bạch, chưa triển khai trên máy

## Trạng thái

Hồ sơ `profiles/isolation/ace3v-namespace.json` là **userspace deployment profile**,
không phải kernel build profile. Nó tham chiếu SHA256 profile và ZIP `test-05`
bất biến, không tự thêm Kconfig, hook, struct hoặc symbol. Kernel/ZIP thử nghiệm PID_NS riêng
đã được build ở Run46350342509; không ghi đè kernel/ZIP vàng (xem phần cuối).

**Phát hiện chặn:** IKCONFIG trích trực tiếp từ Image trong ZIP vàng chứa
`# CONFIG_PID_NS is not set`. NET_NS, NAMESPACES, PROC_FS, SYSFS, AUDIT và
SECURITY_SELINUX đều `y`. Launcher và verifier từ chối thiếu PID_NS. Không bật
PID_NS trên kernel vàng, không suy luận rằng bật nó sẽ giữ CRC. Kernel thử nghiệm riêng
đã bật PID_NS và đo lại đủ ABI 0/0; golden vẫn bị chặn đúng như trước. Product
policy/tool enrollment và runtime máy thật vẫn chưa được xác minh.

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

## Bản kernel PID namespace thử nghiệm (không phải test-05)

Profile build riêng: `profiles/oplus/ace3v-6.1.118-namespace-exp.yaml`.
Chỉ cho phép delta ngữ nghĩa `CONFIG_PID_NS: n -> y` so với IKCONFIG vàng đã
pin SHA; NAMESPACES/NET_NS/KPROBES/UPROBES/UPROBE_EVENTS/AUDIT/SELinux giữ `y`,
USER_NS giữ `n`. Chạy olddefconfig thật trước và sau compile rồi đo CRC stock và
consumer thật; fixture không thay cho build. Không thêm kernel hook, UAPI, sửa
struct, smaps hay audit. Không thừa kế nghiệm thu runtime của test-05.

Chạy build trên nhánh thử nghiệm (không release):

```bash
cd /home/yuukari_ne/My-Project/custom-phone/kernel-build
gh workflow run build-oneplus.yml --ref exp/ace3v-tool-cloak-v1 -f namespace_experiment=true
# CI validation độc lập:
gh workflow run ci-validate.yml --ref exp/ace3v-tool-cloak-v1
```

Input mới mặc định `false`; chỉ đường experiment gọi reusable workflow
`build-ace3v-namespace.yml`. Không cần và không được đăng ký workflow bằng cách
sửa main. Artifact chỉ được đóng gói khi CRC stock/WLAN/cellular đạt 0/0; ZIP mới
thêm guard Samsung/KMI/4K, tiền tố `6.1.118-android14-11-o-*` và định danh
PJF110 / OP5958L1 trước khi source ak3-core. Suffix commit chạy hiện tại có thể
khác hoặc đã spoof; đây chỉ là kiểm tra tương thích installer, không phải chứng
minh ABI của kernel đang chạy. Image được đóng gói vẫn qua cổng UTS exact
`6.1.118-android14-11-o-gac2e718ebee6`.
Hai installer gốc và ZIP vàng không đổi. Gói kernel không cài bộ công cụ Android
hay SELinux policy vào system_ext; những phần đó vẫn cần product integration.

### Kiểm tra ColorOS 16 sau khi chủ máy tự flash

Các lệnh dưới đây **chưa chạy trên điện thoại trong phiên này**. Người dùng tự
flash sau khi sao lưu boot và chuẩn bị cách khôi phục test-05; không dùng chúng
để suy luận firmware khác tương thích. Chạy từ root console trực tiếp, không có
adb/fastboot trong quy trình tự động. Không tắt SELinux để vượt lỗi.

```sh
uname -r
# Phải đúng 6.1.118-android14-11-o-gac2e718ebee6
getconf PAGE_SIZE
# Phải là 4096; cần getconf đã được product cung cấp.
zcat /proc/config.gz | grep -E '^(CONFIG_(NAMESPACES|PID_NS|NET_NS|KPROBES|UPROBES|UPROBE_EVENTS|AUDIT|SECURITY_SELINUX)=|# CONFIG_USER_NS )'
# PID_NS=y; USER_NS vẫn not set. Kiểm tra đúng Image, không chỉ file config ngoài.
getenforce
# Phải Enforcing.
```

Với util-linux `unshare` đã build cho Android và được SELinux cấp quyền setup
(tên `unshare` bên dưới là binary đã duyệt, không mặc định toybox có đủ options):

```sh
unshare --mount --pid --fork --mount-proc --propagation private \
  /system/bin/sh -c 'echo "PID=$$"; readlink /proc/self/ns/pid; readlink /proc/1/ns/pid; grep NSpid /proc/self/status'
# PID=1, hai namespace ID bên trong khớp; namespace host vẫn không thay đổi.
```

Nếu bị AVC denial: giữ log và xử lý qua product policy/neverallow review, không
`setenforce 0`, không live-patch policy. **CIL là nguồn policy**, không phải blob
có thể chép vào selinuxfs để "load" trực tiếp. Compile cùng đầy đủ platform/vendor
policy ColorOS 16 + mapping + neverallow trên host; tích hợp labels/init service
vào product đã duyệt. Kernel AK3 riêng không tự nạp fragment CIL.

Sau khi product policy đã được boot đúng, kiểm tra policy đang hoạt động:

```sh
ls -Z /system_ext/bin/ace3v-ns/launch /system_ext/bin/ace3v-ns/tini /system_ext/bin/ace3v-ns/probe
# Phải khớp file_contexts: launcher_exec và diag_exec, không chỉ chép file không nhãn.
start ace3v_diag
ps -AZ | grep ace3v_diag
# Service mặc định oneshot có thể đã kết thúc; dùng kênh log init đã cấp quyền.
# Với payload test được product giữ sống:
/system_ext/bin/ace3v-ns/probe --host "$HOST_PID"
stop ace3v_diag
```

Đối chiếu domain launcher/payload qua `/proc/<pid>/attr/current` khi còn sống;
không coi `ls -Z` hay `getenforce` là chứng cứ đủ cho transition hoặc audit
transport. Observer được cấp quyền cần giữ AVC logs gốc và đối chiếu policy build
hash; không xóa audit buffer hoặc dùng dontaudit. `--inside` giữ nguyên Dirty,
Anonymous và `[uprobes]`, chỉ kiểm tra RSS balance; không sửa thống kê.

### Radio/Wi-Fi và nghiệm thu thủ công

Kiểm tra trên **host phone**, không phải netns rỗng có chủ ý:

```sh
ip link show
ip route show
getprop gsm.network.type
cat /proc/modules | grep -E '^(tipc|rfkill|rmnet[^ ]*) '
```

Module không có trong `/proc/modules` có thể built-in/chưa load; không suy ra ABI
FAIL/PASS chỉ từ grep. Chủ máy cần ghi lại riêng: bật/tắt Wi-Fi và truy cập mạng,
4G data khi tắt Wi-Fi, cuộc gọi đi/đến + âm thanh hai chiều, VoLTE nếu SIM/nhà
mạng hỗ trợ, sleep/wake và khởi động lại. Đối chiếu với test-05 cùng ROM/SIM; ghi
thời điểm, release/Image hash và kết quả thực tế. Offline CRC 0/0 không chứng minh
4G/cuộc gọi/Wi-Fi hay SELinux runtime đã đạt. Không công bố raw dumpsys chứa số
điện thoại hoặc thông tin thuê bao.

### Kết quả build PID_NS đã quan sát

Run46350342509 PASS trên repository commit c96648ab081fba505f97fe51b474ce98575129a0:
chỉ CONFIG_PID_NS n->y, USER_NS=n; stock15615/WLAN3081/cellular2642 (46 module)
missing0/CRC0; ARM64/4K/exact release, protected330/rfkill15/TIPC4/SELinux5/5,
ZIP/unzip/installer guards PASS. Xem NAMESPACE_KERNEL_REPORT.md để lấy SHA256 và
phân biệt cổng offline với runtime. Không có kiểm thử flash/điện thoại trong phiên.

## Native Android revision — 2026-11-30 (product enrollment still required)

### Kconfig audit and exp02

Actual Run46350342509 config hash is
`9f16d0ac2dda4d78ba9537f72cfc058e89dbaae71095445068fa25287ef8fe9e`.
PID/NET/UTS namespaces and all requested perf/BPF flags are y, but CGROUP_PIDS=n
and IPC_NS is absent because SYSVIPC/POSIX_MQUEUE are n. USER_NS and
BPF_STREAM_PARSER stay n. Thus this session cannot use the “all y, no rebuild”
branch. New `ace3v-6.1.118-namespace-exp02.yaml` enables only PID_NS (relative to
golden), CGROUP_PIDS, SYSVIPC + its sysctl/compat prerequisites, IPC_NS. POSIX
message queues are not needed to enable IPC_NS and remain off to minimize surface.
The real olddefconfig delta and real build/stock+consumer CRC gates decide whether
exp02 may be packaged. No Google/Oplus CRC table rewriting or KABI struct patch.
Existing exp01 ZIP/Image and golden baseline remain immutable. See
NATIVE_ANDROID_REPORT.md for the observed build result, not inferred success.

### Launcher

The shell entrypoint remains the config/release offline preflight. Real `--run`
now invokes the static Bionic `ace3v-isolate`, not GNU/unshare/runcon binaries.
The native binary independently enforces root/enforcing launcher domain, Ace3V
identity, 4K pages, required embedded config and the non-empty KMI prefix
`6.1.118-android14-11-o-*`. Kernel Image UTS verification remains byte-exact.

Required deployment pieces (product image integration, **not** a live CIL loader):

- Reserve UID/GID59999, install labeled native binaries and optional read-only
  payload verifier/BusyBox, plus init service and `/mnt/ace3v-diag` mountpoint.
- Link common + offline + optional self-probe CIL fragments with **full**
  Android16 and actual ColorOS vendor policy; run the product's full neverallow
  checks. Minimal local fixture compilation is not that proof.
- Domain `ace3v_diag_launcher` must be reached through init's declared transition,
  not arbitrary `su`/`runcon` hacks. Payloads must have the declared entrypoint
  labels; arbitrary files do not acquire execution permission.

Native PID1 reaps children, forwards termination and applies a5-second hard-stop
bound. Parent death SIGKILL kills PID1; the kernel kills remaining PID-namespace
members. MNT is MS_PRIVATE; fresh proc, read-only sysfs, new PID/NET/UTS/CGROUP
namespaces. IPC is isolated when the actual embedded config supports it;
otherwise `ipc=UNAVAILABLE` is printed, not silently claimed. No USER_NS change.
Cgroup namespace alone **does not** enroll a cgroup, set pids.max/freezer, or
create CPU/memory quotas. The launcher does not mutate the host cgroup hierarchy.

Workspace is a namespace-local, noexec/nodev/nosuid tmpfs at `/mnt/ace3v-diag`,
16MiB,4096inodes, UID59999 mode0700. All data disappear with the namespace on normal
exit/crash; the empty root-owned mountpoint remains. NOFILE256/NPROC64/core0 limits
apply. This is containment, not a chroot: accessible host paths still follow
DAC/SELinux; ancestors/system processes see the child processes and honest maps.
No runtime hooks, PID hiding, audit suppression or smaps rewrites.

### Explicit cooperative input and FD contract

Optional invocation from the enrolled launcher domain:

```sh
/system_ext/bin/ace3v-ns/ace3v-isolate --snapshot /absolute/root-owned-snapshot -- /system_ext/bin/ace3v-ns/offline-payload
/system_ext/bin/ace3v-ns/ace3v-isolate --self-probe -- /system_ext/bin/ace3v-ns/ace3v-env-probe
```

Snapshot must be a regular, owner-matching, non-group/other-writable non-symlink,
<=8MiB. Copying a concurrently modified source is not an atomic producer snapshot:
producer must publish a completed/immutable file before invocation. Data are copied
into an ordinary named memfd and sealed WRITE/GROW/SHRINK/SEAL; FD3 is the only
extra inherited FD, explicitly announced by ACE3V_SNAPSHOT_FD=3. It is observable,
not a secret IPC/UAPI. stdin=/dev/null; stdout/stderr are explicit pipe/regular log
or /dev/null, never socket/directory/other-device channels. Every FD>=4 is closed;
without snapshot FD3 is closed too. Environment, groups and all Linux capability
sets/bounding/ambient are cleared; no_new_privs and normal SELinux exec transition
apply. No inherited host-network socket; there is no live capture or external
memory acquisition. Offline payload has no network or ptrace grants.

### Phone evidence (owner-run only)

Build static binaries with the exact command in tools/ace3v-env-probe/README.md.
After owner deployment, run `ace3v-env-probe > /absolute/ace3v-env-proof.json` in
the appropriate context. It measures only itself; root-shell output is labeled
as root-shell evidence, not self-probe-domain qualification. Compare config,
namespace links, proc/network isolation and unchanged real smaps with
`verify-ace3v-cloak-runtime.sh --inside/--host HOST_PID`. Check SELinux domain and
NNP/caps, then independently review actual audited denials in platform audit
logs. **Audit delivery remains UNVERIFIED** until actual phone evidence is supplied;
absence of AVC lines is not proof. No script loads policy or disables enforcement.
4G/call/Wi-Fi checks require owner testing and are not inferred from desktop CI.
