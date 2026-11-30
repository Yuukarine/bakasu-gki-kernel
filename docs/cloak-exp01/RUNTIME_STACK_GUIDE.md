# Ace 3V — runtime diagnostics minh bạch, không rebuild kernel

## Phạm vi thực sự

Đây là bundle **self-diagnostics chạy thủ công**, không phải module KernelSU,
không phải kernel `cloak-exp02`, không có chế độ tự khởi động/persistence.
Không tích hợp trình đọc bộ nhớ/game hoặc API PID/địa chỉ từ ngoài.
Chế độ stream mới vận chuyển dữ liệu opaque; không diễn giải hay thực thi nội dung.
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
Snapshot giữ phép thử một byte seal + negative-write; chế độ `--sealed-stream`
bổ sung chuyển snapshot thật bằng memfd bốn seal sang bridge, không thực thi dữ liệu.

## Cấu trúc

```text
tools/ace3v-runtime-stack/
  snapshot.c              # chỉ đọc self ns/maps/smaps/SELinux; Unix socket 1 lượt
  stream.c                # Android: stream framed hai chiều + sealed-memfd input
  bridge.py               # PC: fetch/verify/stream; bounded I/O, cleanup forward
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


## Stream framed hai chiều (bổ sung, không đổi `fetch` / `--once`)

- Android mở AF_UNIX **abstract** `ace3v_stream_v1`, chỉ nhận một kết nối; kiểm tra
  SO_PEERCRED cho cùng UID/root/shell2000. Không tạo socket file cần `unlink`.
- PC dùng `stream --serial SERIAL --port 28762`: chỉ kết nối `127.0.0.1`, xác minh
  listener loopback và đúng tuple forward, dùng `--no-rebind`, chỉ gỡ rule sở hữu.
- **Cả stdin và stdout của hai endpoint đều là stream framed**, không phải terminal
  text. Mỗi frame = `uint32_be(length)` + đúng `length` byte; 0..65536 byte/frame.
  Binary (kể cả NUL) và JSON UTF-8 dùng cùng định dạng; không có autodetect JSON,
  opcode hay lệnh thực thi. Bên nhận tự chọn parser/schema; snapshot dùng validator
  hiện có. Không chuyển trực tiếp dữ liệu chưa kiểm tra vào ứng dụng khác.
- Hai hướng độc lập, không request/response lockstep. Chỉ forward frame hoàn chỉnh;
  header/body thiếu hoặc length >64KiB => FAIL. Giới hạn bộ đệm một frame/hướng;
  backpressure không tạo queue vô hạn. EOF hợp lệ giữa hai frame: half-close hướng
  gửi, tiếp tục nhận cho đến EOF; phía collector phải drain stdout song song.
- Chờ kết nối Android tối đa15s, idle/backpressure không có tiến triển tối đa30s;
  không giới hạn tổng số frame khi còn tiến triển. SIGINT/SIGTERM đóng FD; abstract
  socket tự giải phóng. PC gỡ forward trong finally, trả130/143; setup/cleanup có
  thể cần chờ subprocess timeout10s. Không thể cleanup sau SIGKILL/mất điện.
- Nếu forward bị thay thế/ADB mất kết nối, báo lỗi cleanup và giữ nguyên rule lạ;
  không có remove-all. ADB không cung cấp thao tác compare-and-remove nguyên tử:
  ownership được kiểm ngay trước remove, không hứa loại trừ race với quản trị viên
  khác đồng thời thay rule. Không dùng chung port của phiên đang chạy.

### Chuyển snapshot collector -> bridge bằng memfd, không ghi flash

Đặt hai binary cùng thư mục trên Android (sau một phiên triển khai được cấp phép
riêng). Lệnh sau **chỉ là hướng dẫn**, không được chạy qua ADB trong phiên này:

```sh
/PATH/TO/ace3v-diagnostic-snapshot --sealed-stream </dev/null >/dev/null
```

Collector ghi snapshot self-only vào memfd (RAM), thêm đủ
`F_SEAL_WRITE | F_SEAL_SHRINK | F_SEAL_GROW | F_SEAL_SEAL`, bỏ CLOEXEC đúng một FD,
rồi exec **binary sibling cố định** `ace3v-framed-stream --memfd-fd FD` (không exec
nội dung memfd). Bridge xác minh memfd qua F_GET_SEALS và `/proc/self/fd`, kiểm kích
thước <=64KiB, dùng `pread` không đổi offset collector, đóng FD sau khi đọc, gửi
snapshot thành frame đầu tiên; sau đó vẫn relay stdin/stdout framed hai chiều.
Collector tự viết khác có thể dùng cùng `--memfd-fd N` với descriptor được kế thừa
qua exec/pass_fds. FD của tiến trình collector khác vẫn thuộc collector đó. FD
thường, memfd thiếu bất kỳ seal nào, size quá lớn đều bị từ chối trước khi bind.
Không có đường dẫn tệp payload hay memfd-exec.

PC Arch Linux (Python3 + platform-tools + iproute2), nhận một snapshot JSON:

```bash
python3 tools/ace3v-runtime-stack/bridge.py stream --serial SERIAL --port 28762 \
  </dev/null | python3 -c 'import json,struct,sys; b=sys.stdin.buffer.read(); assert len(b)>=4; n,=struct.unpack("!I",b[:4]); assert n==len(b)-4; print(json.dumps(json.loads(b[4:]),indent=2))'
```

Cho collector hai chiều: nối output framed của collector vào stdin của Android
`ace3v-framed-stream`, nối stdout framed về collector; trên PC nối ứng dụng framed
vào stdin/stdout của `bridge.py stream`. Không gửi text/JSON trần không có header.
Ví dụ encoder Python: `wire = struct.pack("!I", len(data)) + data`; decoder phải
đọc đủ4 byte header rồi đọc đủ body (không giả định một recv là một frame).

### Bằng chứng kiểm thử và giới hạn

`bash tests/test_runtime_stack.sh` chạy snapshot cũ và stream mới: AF_UNIX thật,
stream hai chiều >1MiB, phân mảnh/coalescing, binary/JSON/empty/max frames,
backpressure, half-close, truncation/oversize, idle timeout, SIGINT/SIGTERM lúc
accept/đã kết nối, memfd từng seal thiếu/FD thường/oversize/offset/negative-write,
collector sealed handoff, PC loopback thật nhưng ADB/ss mock, cleanup và rule lạ.
Cross-build NDK r27d/API30 Bionic-static/-Werror cho **cả hai** binary, bundle có
`phone/bin/ace3v-framed-stream`. Test host và CI không phải bằng chứng runtime
Android; không có ADB thật, rebuild/repack kernel, policy load, tag hay release.
