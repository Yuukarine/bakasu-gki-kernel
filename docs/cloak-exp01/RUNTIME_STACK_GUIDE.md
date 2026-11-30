# Ace 3V — runtime diagnostics minh bạch, không rebuild kernel

## Phạm vi thực sự

Đây là bundle **self-diagnostics chạy thủ công**, không phải module KernelSU,
không phải kernel `cloak-exp02`, không có chế độ tự khởi động/persistence.
Không tích hợp các trình đọc bộ nhớ/game hoặc nhận PID/địa chỉ/payload từ ngoài.
Không thêm hook che PID/socket/path, UAPI bí mật, SUSFS-hide, memfd-exec,
sửa `smaps`, triệt audit, hay triển khai control plane cho các thao tác đó.

Giữ nguyên kernel/ZIP exp01, Kconfig, policy, installer và cấu hình uname của
người dùng. Không yêu cầu thay đổi/bỏ spoof uname; bộ này không so sánh uname.
Không load CIL/policy, không tự chuyển SELinux domain, không đổi enforcing.
Namespace launcher cũ vẫn cần product policy/domain/workspace đã được enroll;
bundle này không bỏ qua các điều kiện đó và **không tự tuyên bố đã cô lập namespace**.

Số đo trước đây 6 BRP/4 WRP là **admission reservations của thread probe**, không
phải đảm bảo số slot vật lý có thể dùng trên mọi CPU/tiến trình. Binary self-probe
cũ được tái sử dụng nguyên hash; không tạo HWBP manager cho tiến trình bên ngoài.
memfd mới chỉ kiểm tra **một byte dữ liệu có seal + negative-write**, không thực thi.

## Cấu trúc

```text
tools/ace3v-runtime-stack/
  snapshot.c              # chỉ đọc self ns/maps/smaps/SELinux; Unix socket 1 lượt
  bridge.py               # PC: fetch/verify; JSON bounded/strict, cleanup forward
  pc_offload_bridge.sh    # wrapper PC Arch Linux
  verify_stack.sh         # PC: kiểm tra snapshot đã có, không ADB
  build.sh                # NDK r27d/API30/Bionic-static/-Werror
  package.py              # ZIP deterministic + hashes, không KernelSU autostart
artifacts/ace3v-transparent-runtime-diagnostics.zip
```

Bundle gồm `phone/bin/ace3v-diagnostic-snapshot`, binary `ace3v-env-probe` cũ,
`host/`, guide, provenance, manifest và `SHA256SUMS.txt`. Không có `module.prop`,
`service.sh`, `cloakctl`, kernel Image hay installer flash. Không cài nó bằng
KernelSU Manager như module; giải nén thông thường và kiểm hash trước khi dùng.

## Build và test trên Arch Linux

Chạy từ `/home/yuukari_ne/My-Project/custom-phone/kernel-build`:

```bash
bash tests/test_runtime_stack.sh
NDK_ROOT=/path/to/android-ndk-r27d bash tools/ace3v-runtime-stack/build.sh
python3 tools/ace3v-runtime-stack/package.py
unzip -tq artifacts/ace3v-transparent-runtime-diagnostics.zip
```

NDK phải là `27.3.13750724`, target AArch64 Android API30, static **Bionic**,
`-Wall -Wextra -Werror`, không INTERP/NEEDED. NDK userspace này không thay toolchain
kernel Clang17/pahole1.23. Không chạy build/repack/flash kernel.

Test host thực thi C qua AF_UNIX abstract thật, kiểm tra exit/cleanup, smaps
accounting, memfd seal/negative-write và từ chối API PID/address/payload. Test
transport dùng **mock ADB**, không kết nối điện thoại. QEMU-user (nếu chạy) chỉ là
thực thi userspace trên host, không phải QEMU ARM64 kernel boot/runtime phone proof.

## Chạy thủ công trên điện thoại, sau khi tự cấp phép riêng

Không có lệnh ADB nào được chạy trong phiên triển khai này. Các lệnh dưới đây chỉ
dành cho một phiên triển khai được cấp phép sau; không tự chép vào `/system`,
`/vendor`, `/data/adb/modules`, không sửa policy, không reboot hay flash.

Sau khi người dùng tự chép binary vào một thư mục chẩn đoán công khai, kiểm SHA256
và cấp quyền thực thi, chạy trên terminal điện thoại bằng shell/root được phép:

```sh
/PATH/TO/ace3v-diagnostic-snapshot --snapshot
# Hoặc giữ terminal này ở foreground, chờ PC tối đa 15 giây:
/PATH/TO/ace3v-diagnostic-snapshot --once
```

`--once` mở duy nhất AF_UNIX abstract `ace3v_diagnostics_v1`. Không tạo cổng TCP,
WebSocket, file socket hay node kernel trên điện thoại; không nhận lệnh/payload.
Chỉ peer cùng UID, root hoặc shell UID2000 được đọc. Kết nối đầu tiên nhận một
snapshot tự thân rồi process thoát. SIGTERM/timeout/thoát đều giải phóng abstract
socket theo vòng đời process; không có service chạy nền. Không coi socket này là
kênh bí mật hay cơ chế chống quan sát.

## Cầu nối PC qua USB

PC cần Python3, `adb`, `ss` (iproute2). Thay `SERIAL` bằng thiết bị đã được cho phép;
serial chỉ nằm trong argv/RAM, script không lưu nó vào log hoặc snapshot:

```bash
bash tools/ace3v-runtime-stack/pc_offload_bridge.sh fetch --serial SERIAL --port 28761
```

Script tạo `adb forward --no-rebind tcp:28761 localabstract:ace3v_diagnostics_v1`,
xác minh ownership và listener PC **chỉ loopback**, đọc tối đa64KiB/timeout5s,
validate snapshot rồi xóa **đúng forward của lần chạy** trong `finally`, kể cả khi
JSON lỗi/non-loopback. Không `--remove-all`, không ghi đè forward có sẵn; không
tự start process trên điện thoại. Không cần USB RNDIS hoặc thay đổi route/firewall.
Nếu cleanup lỗi, lệnh báo FAIL; người dùng kiểm tra/xóa riêng forward của mình.
Thư viện ADB/OS có thể hiển thị serial trong bảng tiến trình; script không hứa
ẩn argv khỏi hệ thống. Không dùng serial thật trong log chia sẻ.

Không đưa JSON chưa validate vào dashboard/app khác. Muốn lưu một snapshot đã
validate, chuyển stdout của lệnh thành file cục bộ rồi kiểm lại:

```bash
bash tools/ace3v-runtime-stack/verify_stack.sh /PATH/TO/SELF_SNAPSHOT.json
```

JSON chỉ có UID/PID của chính collector, namespace IDs của chính nó, page size,
các counter self-smaps nguyên trạng, memfd controls và context/enforce tự thân.
Không thu IP/MAC, serial/IMEI, đường dẫn app, socket table của app hay memory target.
Không có remote command execution, adapter đọc dữ liệu cho bốn công cụ hoặc UI radar.

## Ý nghĩa kiểm chứng, giới hạn không đánh tráo

- `self_maps.uprobes_present=false`: chỉ quan sát maps **collector**, không phải
  chứng minh trạng thái công cụ/tiến trình khác; không có hook ẩn mapping.
- `Rss` được đối chiếu tổng Shared/Private Clean/Dirty trong cùng self-rollup.
  Không ép Private_Dirty/Anonymous về0. Nếu sample không nhất quán, validator FAIL,
  không sửa counter cho khớp. Đây là kiểm tra cấu trúc/accounting, không attestation
  tính chân thực kernel bằng mật mã.
- `audit_delivery=UNVERIFIED` luôn giữ nguyên. Chỉ đọc context/enforce; không có
  phép thử audit-delivery hay rule triệt AVC.
- `network_functionality=UNVERIFIED`: AF_UNIX của collector không có nghĩa toàn bộ
  điện thoại không có listener khác. Không đọc/giấu socket của app khác.
- Không bật/tắt interface/radio. Kiểm tra WLAN/rmnet/TIPC và thử cuộc gọi/dữ liệu
  cần một phiên runtime riêng được phép; không ghi PASS hồi quy mạng từ test host.
- Không thay source/config/kernel/exp01 ZIP: không có ABI/CRC mới để công bố.
  Các số0/0 trước đây là bằng chứng của bản exp01 cũ, không phải build exp02 mới.
- Không tạo release/tag hoặc thực hiện bước cài đặt trên máy trong phiên này.

Để dừng: Ctrl-C/SIGTERM foreground collector. Bridge luôn đóng socket và gỡ riêng
forward do nó tạo. Xóa các binary diagnostic do người dùng tự chép nếu không cần
nữa; không có thay đổi phân vùng/module/policy cần rollback.
