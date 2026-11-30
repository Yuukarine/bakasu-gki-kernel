# Ace 3V: bề mặt quan sát và kiến trúc cô lập minh bạch

Ngày tra cứu: **2026-11-30**. Repository base: `b5dc6d191bebc4603fc9d76f8192baeafa9a7516`,
nhánh `exp/ace3v-tool-cloak-v1`. Tên tệp giữ theo yêu cầu; nội dung là đánh giá
**containment có thể kiểm toán**, không phải thiết kế stealth/rootkit.

## 1. Phạm vi, trạng thái và kết luận chính

Báo cáo so sánh namespaces, quyền SELinux, tracing và API đọc dữ liệu để chẩn đoán
**phần mềm/máy do người vận hành sở hữu hoặc được ủy quyền**. Không cung cấp cách
che giấu công cụ đọc bộ nhớ/thu gói, lấy khóa phiên, né cơ chế chống gian lận,
loại bỏ bằng chứng tracing, sửa `smaps` hoặc triệt audit. Các yêu cầu theo hướng
đó được thay bằng instrumentation hợp tác, dữ liệu giả lập/offline và ranh giới
truy cập rõ ràng. Không thực hiện bất kỳ thay đổi kernel/policy/launcher/installer
nào trong phiên nghiên cứu này. **CHƯA RELEASE; không hỗ trợ Samsung.**

**Thông tin boot mới:** người dùng xác nhận gói namespace đã boot ổn định trên
thiết bị thật trong yêu cầu đính kèm. Ghi nhận là **USER-REPORTED**; phiên này
không tự quan sát boot, AVC, 4G/cuộc gọi/Wi-Fi hoặc chạy bất kỳ lệnh trên điện thoại.
Không chuyển báo cáo offline trước đó thành chứng nhận hardware-verified.

Các phát hiện có tác động trực tiếp:

1. PID namespace là containment **một chiều**: namespace cha vẫn thấy tiến trình
   trong namespace con; không phải cách che nhóm công cụ khỏi ứng dụng cùng host.
2. Mount namespace riêng không tự xóa dấu vết `/data`, đổi nhãn SELinux hoặc giới
   hạn root của host. `memfd` vẫn có FD/mapping; không đồng nghĩa “vô hình”.
3. Netns riêng không tự nhận gói của netns Android gốc. Tách mạng và bắt lưu lượng
   của ứng dụng ngoài sandbox là hai mục tiêu khác nhau, không thể coi là cùng một bước.
4. Kernel có PID/NET namespaces, perf/HWBP, uprobes, memfd, OverlayFS và BPF;
   **có Kconfig không đồng nghĩa có quyền sử dụng** trên ColorOS.
5. Policy mẫu hiện tại cố ý cấm ptrace, NET_RAW và NET_ADMIN cho payload.
   Không thể chạy nguyên bộ công cụ thu thập ngoài sandbox chỉ bằng launcher đó.
6. Không có bằng chứng số BRP/WRP thực tế của máy; không chấp nhận con số
   “4–6 BRP, 4 WRP” như một đặc tả đã đo. Không bảo đảm `Private_Dirty=0` hay
   `TracerPid=0` cho toàn bộ tiến trình bằng cách chọn một API.

## 2. Phương pháp, skill và chất lượng bằng chứng

### 2.1 Skill/tool thực sự có trong phiên

| Mục | Thực hiện và giới hạn |
|---|---|
| `autoskills` | Đã gọi; command not found, exit **127**. Không có skill cùng tên trong các root đã tìm |
| `findskills` | Đã gọi; command not found, exit **127**; thay bằng tìm kiếm skill cục bộ và đọc `find-skills/SKILL.md` |
| `find-skills` | Đã nạp hướng dẫn discovery; không tự cài package/skill mới |
| `deep-research` | Đã nạp hướng dẫn; backend Gemini **không chạy** vì không cấu hình `GEMINI_API_KEY` |
| `pi-web-search` | Đã nạp; các tool `web_search`/`fetch_content` không được expose trong phiên; không giả mạo kết quả Exa/Tavily |
| `bakasu-gki-kernel` | Đã nạp quy tắc repo; phiên docs-only không thay build/ABI/guard |
| `verification-before-completion` | Đã nạp; phân biệt source review, fixture, build cũ và runtime do người dùng báo cáo |
| Telegram MCP | Kết nối thành công; chỉ list/search, không gửi tin, join nhóm hoặc tải binary |

Đã thử **8 truy vấn Google** theo 8 trục, nhưng HTTP200 chỉ trả trang chuyển hướng
không có kết quả dùng được. **4 truy vấn DuckDuckGo dự phòng** trả HTTP202/captcha;
không vượt captcha, không xem những phản hồi này là kết quả tìm kiếm thành công.
Phương án thay thế đã thực hiện: đọc trực tiếp tài liệu Linux/AOSP, GitHub Search/API,
nguồn OnePlusOSS tại exact SHA, cùng truy vấn Telegram có giới hạn. Không gọi đây là
khảo sát đầy đủ mọi công trình 2024–2026 hay toàn bộ Telegram.

Một số URL AOSP mirror/path cũ trả 404; đã sửa sang Gitiles chính chủ, pin
sepolicy Android16 tại `d4a7f392598cee96d9479a8ac0f84259c19b043a`.
Trang thông số OnePlus timeout; không suy diễn số thanh ghi debug từ kết quả đó.
Các URL lỗi không dùng để chứng minh kết luận. Tài liệu man-pages hiện hành được
đối chiếu với source kernel 6.1 đã ghim; tính năng mới hơn trong man page không
được tự động coi là có trên kernel này.

### 2.2 Phân tầng chứng cứ

- **LOCAL-ARTIFACT:** config và SHA256 đã đọc lại từ bộ artifact Run46350342509;
  không phải dump mới từ điện thoại.
- **PINNED-SOURCE:** OnePlusOSS commit `65c3035422d899d95bfde4e30dc426712ffe52f2`,
  AOSP sepolicy exact SHA và snapshot repo công cụ dưới đây.
- **UPSTREAM-DOC:** tài liệu phiên bản 6.1 hoặc tài liệu API có đối chiếu source;
  không thay cho kiểm chứng policy/vendor kernel ở runtime.
- **COMMUNITY:** Telegram; chỉ là đầu mối, không phải chứng nhận ABI/hardware.
- **UNKNOWN:** ColorOS policy hợp nhất, sysctl/perf runtime, số debug slots,
  domain thực tế của công cụ, lifecycle/freezer thực tế; không điền giá trị đoán.

Nguồn thô, SHA256, HTTP status, truy vấn và provenance được lưu cục bộ trong
`/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/cloak-deep-research/`.
Không commit raw Telegram chứa thông tin cá nhân, firmware hoặc binary công cụ.

## 3. Nền build đã có và những gì chưa được nghiệm thu

| Đối tượng | Kết quả đọc lại |
|---|---|
| Kernel release trong artifact | `6.1.118-android14-11-o-gac2e718ebee6` |
| Config SHA256 | `9f16d0ac2dda4d78ba9537f72cfc058e89dbaae71095445068fa25287ef8fe9e` |
| ZIP thử nghiệm | `5e854d4108baa6b4182e4370277af0008918cab263d3fe11f319d7effc217f65` |
| Image | `245506406af94a10596219625dc1f08e7e7c946e659bd9eec855aee67001e203` |
| Kconfig có `y` | NAMESPACES, PID_NS, NET_NS, MEMFD_CREATE, SHMEM, TMPFS, TMPFS_XATTR, OVERLAY_FS, PERF_EVENTS, HAVE_HW_BREAKPOINT, UPROBES, UPROBE_EVENTS, BPF, BPF_SYSCALL, BPF_JIT, NET_CLS_BPF, NET_ACT_BPF, CGROUP_BPF, CGROUPS, CGROUP_FREEZER, AUDIT, SECURITY_SELINUX |
| Kconfig giữ `n` | USER_NS, BPF_STREAM_PARSER |
| Build đã nghiệm thu trước phiên | Run46350342509; stock15615/WLAN3081/cellular2642 (46 module) missing0/CRC0, protected330, rfkill15/TIPC4, SELinux manual5/5 |
| Validation đã có trước phiên | Run46355267502 PASS trên base b5dc6d1; không phải CI mới cho báo cáo này |

Không có cờ riêng `CONFIG_MNT_NS` cần bật: mount namespace thuộc hạ tầng namespaces
của kernel này. USER_NS=n nghĩa là không thể mặc định dùng luồng unshare rootless;
quyền tạo namespace phải được cấp cho setup domain rồi thu hồi trước payload.
Không bật USER_NS hoặc BPF_STREAM_PARSER để giải quyết quyền truy cập.

Tệp launcher đang tồn tại vẫn kiểm tra **exact** release, độc lập với installer
mới chấp nhận tiền tố KMI. Khi `uname` bị spoof, launcher có thể từ chối dù installer
đã cho phép. Đây là điều kiện deployment còn tồn tại, không phải lỗi được sửa
trong phiên docs-only. Không dùng việc đổi installer để suy ra launcher/runtime PASS.

## 4. Nhận diện 4 repository: không suy từ tên gọi

| Công cụ / snapshot GitHub | Điều thực sự có bằng chứng | Giới hạn nghiên cứu |
|---|---|---|
| `LightSnow-x/arm64-virtual-page-breakpoint`, `0e00b762f1970f80375b7be6e6e0f4763e1a3097` [T01] | README mô tả consumer dùng Linux uprobes/BRK và API kernel; không phải chỉ một chương trình userspace HWBP | Không tích hợp mã hoặc hướng dẫn đổi backend để né quan sát |
| `LightSnow-x/UAM-CoordDecrypt`, `aa05d12c026b53472194e5ad7e7eb070dbc078ce` [T02] | Repo mô tả giải mã UDP/tái dựng tọa độ trò chơi; không thể coi mô tả “chẩn đoán” là bằng chứng quyền truy cập | Chỉ đề xuất dữ liệu giả lập/packet capture được ủy quyền; không quy trình lấy khóa hay thu thập kín |
| `LightSnow-x/cfxf-physx-collision-reader`, `155e319194c6acd604262d9c5cc43957637104f6` [T03] | README yêu cầu callback đọc bộ nhớ và snapshot/scene generation; không bắt buộc một backend kernel cụ thể | Đề xuất snapshot hợp tác/offline; không chép offset/pointer chain sang báo cáo |
| `LightSnow-x/radar-pages`, `3d6f54f29614cfaac7024223d028040639ec0b2d` [T04] | Root tree có HTML/JS/CSS và thư mục trang; README.md trả 404 | Chưa xác định server/backend hoặc protocol WebSocket; không tự gán một cổng/listener cho repo frontend |

Đây là kết quả nhận diện repo công khai, **không phải bằng chứng** binary trên máy
được build từ các commit này. Muốn triển khai cần hash binary, giấy phép/quyền
đối với target, manifest capability và interface hợp tác của từng chương trình.

## 5. Trục 1 — Namespace, dữ liệu tạm và SELinux

### 5.1 Kiến trúc được đề xuất: cô lập thay vì che dấu

```text
init / product service có khai báo và nhật ký
  └─ setup domain đã enroll, quyền giới hạn để tạo namespace
       └─ PID + mount + net namespaces riêng; PID1 có reaper/supervisor
            └─ payload domain + UID riêng đã cấp trong product
                 ├─ công cụ xử lý snapshot/dữ liệu tự tạo có ủy quyền
                 ├─ workspace dữ liệu tạm; binary từ product đã xác minh
                 └─ kênh log/IPC được khai báo, giữ audit và smaps nguyên bản

Host quản trị vẫn quan sát được toàn bộ vòng đời và tài nguyên theo quyền.
Ứng dụng không liên quan bị giới hạn bởi DAC + SELinux, không nhận thông tin giả.
```

Launcher hiện có đóng FD kế thừa không cần thiết, drop groups/capabilities,
no_new_privs, netns rỗng và mount propagation private. Không thêm host-network FD
ngầm để vượt containment. Tách một namespace **không tự tạo** root filesystem
riêng; bind mounts/chroot/product integration phải được thiết kế nếu cần giới hạn
tệp, với allowlist và nhãn SELinux có thể kiểm toán. [S01–S03]

| Phương án | Lợi ích hợp lệ | Giới hạn/đối tượng còn quan sát | Quyết định |
|---|---|---|---|
| PID namespace + proc mount đúng namespace | PID view cô lập; supervisor quản lý con | Host/ancestor vẫn thấy task; target ngoài namespace không mặc nhiên truy cập được; PID1 phải reap/forward signal | Giữ kiến trúc hiện có, không quảng bá như cơ chế ẩn |
| Mount namespace + MS_PRIVATE | Tránh propagation mount ra host | Không xóa tệp nguồn trên `/data`; không thay DAC/SELinux; host quản trị vẫn inspect được | Dùng cho containment |
| tmpfs cho dữ liệu tạm | Giảm ghi persistent, cleanup theo lifecycle | RAM/swap/FD/mapping và log vẫn tồn tại; không đảm bảo “không ghi ra flash” nếu có swap backing | Chỉ dữ liệu tạm, có quota và cleanup |
| OverlayFS | View filesystem thử nghiệm, lower/upper tách rõ | Copy-up/xattr/SELinux/upper filesystem cần kiểm tra; không tự là ranh giới bảo mật | Chưa cần cho kiến trúc tối thiểu [S11] |
| memfd | Shared buffer có thể dùng sealing cho IPC/snapshot | `/proc/*/fd` và mappings có thể chỉ ra memfd; `(deleted)` không nghĩa không tồn tại | Có thể khảo sát IPC hợp tác; không triển khai anonymous execution để che tệp [S04] |
| memfd + execveat/fexecve | Cơ chế exec chuẩn Linux | Quyền execute, label, loader/library và Android policy vẫn áp dụng; phiên bản API mới không được giả định trên6.1 | Không chọn cho mục tiêu xóa dấu vết; ưu tiên binary product đã xác minh [S05] |

Các đối tượng `/proc/self/ns/*`, cgroup membership, thông số hệ thống và namespace
inode không phải lỗi cần “vá để giấu”. PID/mount/netns không tạo cgroup namespace;
không mặc định ảo hóa mọi sysctl như pid_max, UID hoặc bộ đếm host. USER_NS=n nên
UID không được tự remap. Không dùng UID0 chung cho payload; UID hiện tại trong
mẫu chỉ là reservation đề xuất, phải được OEM/product cấp để tránh xung đột.

### 5.2 Domain SELinux: chặn truy cập thật, không trả dữ liệu giả

Policy mẫu `policy/ace3v-namespace/ace3v_diag.cil` dùng setup domain và payload
domain riêng, cấm payload có sys_admin/sys_ptrace/net_admin/net_raw, cấm ptrace
sang domain khác và load_policy/setenforce. Đây là sandbox xử lý dữ liệu, không
phải sandbox có quyền thu thập dữ liệu mọi app. `runcon` không tự cấp quyền;
transition/entrypoint/NNP transition đều phải hợp lệ trong policy đã compile.

AOSP Android16 có neverallow hạn chế sys_ptrace và ptrace giữa domain hệ thống/app;
không thể giải bằng “thêm allow” tùy ý. AOSP chỉ là nền, **không phải** policy
ColorOS hợp nhất đã giải nén. Cần compile đầy đủ platform/system_ext/product/vendor
policy với neverallow, chạy kiểm tra CTS phù hợp và giữ enforcing/audit. [S13,S25,S37]
Không sao chép rule `dontaudit`, không live-load CIL hoặc dùng permissive để vượt lỗi.

## 6. Trục 2 — HWBP, uprobes và accounting bộ nhớ trung thực

Bảng dưới phục vụ lựa chọn công cụ profiling cho **test process có ủy quyền**,
không xếp hạng phương án né phát hiện hoặc hướng dẫn trích khóa.

| Thuộc tính | Hardware breakpoint/watchpoint qua perf | Uprobe/BRK | Instrumentation do ứng dụng chủ động xuất |
|---|---|---|---|
| Cơ chế | Tài nguyên debug phần cứng, event/FD do perf quản lý | Kernel quản lý probe, có sửa instruction mapping và đường XOL khi cần | Điểm đo/telemetry có khai báo trong test build |
| Thay instruction bằng SW breakpoint | Không cần dùng uprobe/BRK chỉ để đặt HWBP | Có; source đã ghim quản lý việc ghi opcode [S19] | Không cần breakpoint |
| `[uprobes]` | Không tự tạo mapping uprobe chỉ vì dùng HWBP | Có thể tồn tại theo đường XOL; không giả định mọi instruction đều cần XOL | Không tạo uprobe chỉ để xuất dữ liệu |
| `Private_Dirty` | Không có lý do uprobe-COW từ chính HWBP, nhưng **không bảo đảm tổng bằng0** | Accounting phụ thuộc trang/VMA và lifecycle; không được sửa để đạt con số mong muốn | Đo dữ liệu thật; có chi phí buffer riêng |
| Giới hạn | Debug slots, cạnh tranh tài nguyên, perf/SELinux/capability và affinity | Độ tương thích instruction/consumer, quyền tracing, vòng đời mapping | Cần quyền sửa test app, version schema và overhead đã đo |
| Quan sát quản trị | Event/FD/task và hoạt động profiling vẫn tồn tại | Event/probe/mapping vẫn có thể quan sát | Nhật ký và endpoint hợp tác rõ ràng |
| Phù hợp dự án | Chưa có runtime proof hoặc grant phù hợp trong mẫu policy | Chỉ chẩn đoán được ủy quyền, không chuyển thành lớp che dấu | Ưu tiên khi kiểm soát ứng dụng/test harness |

**BRP/WRP trên Snapdragon 7+ Gen3:** chưa đo số slot máy thực tế hay kiểm tra
TRM từng revision Cortex-X4/A720/A520 trong phiên. Source OnePlus đã pin tính số
slot bằng `1 +` trường BRPs/WRPs của `read_sanitised_ftr_reg(SYS_ID_AA64DFR0_EL1)`;
đây là khả năng kernel sử dụng, không phải bảng marketing của SoC. [S17,S33]
Khả năng còn trống còn phụ thuộc event khác, CPU affinity và policy. Kiểm tra
admission/ENOSPC với test program tự sở hữu là bước đánh giá sau, **chưa chạy**.

Không giả định perf multiplexing PMU tự mở rộng số HWBP theo yêu cầu. Source
`reserve_bp_slot` có kiểm tra giới hạn pinned slots và trả ENOSPC. Rotation/one-shot
làm thay đổi độ phủ, có thể bỏ lỡ sự kiện; báo cáo không đưa lịch xoay hay quy trình
one-shot để lấy khóa. [S18,S28] Quyền perf phụ thuộc perf_event_paranoid,
CAP_PERFMON/permission checks và LSM; không hạ sysctl hay cấp blanket capability. [S09]

**Unregister không chứng minh xóa accounting:** source có XOL area gắn với mm,
`get_xol_area()` và `uprobe_clear_state(mm)`. Không có cơ sở tuyên bố gỡ probe sẽ
ngay lập tức xóa mọi VMA hoặc đảo mọi COW/accounting trong vài mili-giây.
Thời gian sống và overhead phải đo trên workload thử nghiệm, không suy từ tên
“one-shot”. Giữ nguyên `maps/smaps/smaps_rollup` để nhận biết tác động thật. [S19,S30]

## 7. Trục 3 — Thu dữ liệu mạng: đúng phạm vi và giữ khả năng kiểm toán

| Cơ chế | Phạm vi/quyền và khả năng quan sát | Hạn chế cần giữ nguyên |
|---|---|---|
| AF_PACKET | Socket có quyền NET_RAW/LSM; có thể thấy qua `/proc/net/packet` và socket diagnostics theo netns/quyền [S23,S29] | Không mặc định theo dõi netns khác; policy payload hiện cấm NET_RAW |
| TC/eBPF | Program/map/link và hook gắn với interface/network path; cần loader/capabilities/LSM hợp lệ | Không phải “không có đối tượng”; policy BPF Android và lifetime/pinning cần kiểm toán [S16,S31] |
| XDP | Điểm móc ở ingress; phụ thuộc driver/offload hoặc generic path phù hợp | CONFIG_BPF=y không chứng minh XDP hoạt động trên đường dữ liệu rmnet của máy |
| cgroup_skb | Áp vào phạm vi cgroup/network được chọn, có program/map và policy | Không tương đương mọi semantic của packet capture, không mặc định thu mọi app |
| Netns riêng | Cô lập socket, route và interface của sandbox | Không tự có rmnet/WLAN hay gói của host; veth/proxy là kết nối quản trị rõ ràng, không tạo ở phiên này |
| Telemetry/trace được app chủ động xuất | Dữ liệu/phạm vi được kiểm soát, có consent; dùng pcap/snapshot đã khử dữ liệu nhạy cảm | Ưu tiên cho kiểm thử UAM; không trích khóa/thu lưu lượng của bên thứ ba |

Không chọn cơ chế theo tiêu chí “ít bị phát hiện toàn cục nhất”. Chọn theo quyền,
độ chính xác và overhead đo được trên traffic test. Không di chuyển rmnet/WLAN,
không sửa Qualcomm drivers, TIPC hoặc rfkill để cấp khả năng capture.

Với dashboard: frontend tĩnh không tự tạo listener. Khi xác định được backend,
cần định nghĩa endpoint quản trị, authentication, dữ liệu cho phép và lifecycle.
Một server trong netns rỗng không tự truy cập được từ browser Android host;
localhost là theo từng netns. Kết nối qua broker/proxy nếu cần phải có khai báo,
allowlist và test authentication; **không ngầm giữ host-network FD** vượt launcher.

## 8. Trục 4 — Đọc bộ nhớ và `TracerPid`: không đánh đồng với khả năng truy cập

| Phương án | Điều kiện/độ tin cậy | `TracerPid` và audit | Hướng đánh giá hợp lệ |
|---|---|---|---|
| `process_vm_readv` | Source dùng `mm_access(..., PTRACE_MODE_ATTACH_REALCREDS)`; partial read và dữ liệu không atomic [S06,S20] | Không phải PTRACE_ATTACH chỉ vì gọi API; vẫn có access check/LSM. Không bảo đảm0 nếu có debugger khác | Chỉ test target thuộc quyền kiểm soát; đối chiếu snapshot version, reject partial/stale |
| `/proc/<pid>/mem` | `PTRACE_MODE_ATTACH_FSCREDS`; proc mount và DAC/SELinux vẫn quyết định [S07,S21] | FD/proc access và AVC có thể quan sát; không phải cách né audit | Không ưu tiên như phương án tránh access controls |
| Shared buffer do target tạo | Contract dữ liệu/sequence/version do hai bên cùng thực hiện; cần nhãn/FD grant đúng | Không cần tạo quan hệ tracer chỉ để trao đổi dữ liệu; kernel accounting giữ nguyên | Ưu tiên test app hợp tác, least privilege; có thể xử lý snapshot offline |
| Batch/page-oriented read | Có thể giảm số syscall nhưng không tạo snapshot atomic, vẫn có race/unmap/page fault | Không có bảo đảm ít audit hơn hay không bị quan sát | Chỉ benchmark độ trễ và tính toàn vẹn; không hướng dẫn tối ưu thu thập kín |

`TracerPid` mô tả quan hệ tracing, không phải cờ “không có hoạt động đọc bộ nhớ”.
Không sửa trường này và không ép về0. Tần suất AVC tùy kết quả truy cập, policy,
AVC cache và cấu hình audit: không thể đưa một số sự kiện cố định cho mỗi API.
Thử nghiệm negative phải tạo denial đúng thiết kế và xác minh chuỗi audit, không
thêm suppressor. Không truy cập khóa phiên, dữ liệu ứng dụng khác hoặc sửa target.

Với cfxf, callback snapshot có sẵn là điểm tích hợp an toàn hơn việc thêm hook
kernel: dữ liệu giả lập hoặc target tự xuất theo schema/version, tách collector
được phép khỏi bộ xử lý. Không lẫn bản chụp khác generation hoặc địa chỉ sau restart.

## 9. Telegram MCP: kết quả thật, lọc nhiễu và kiểm chứng chéo

Đã chọn nhóm liên quan **OnePlus Nord 4/Ace 3V**, public alias
`OnePlusNord4_Official`; Saved Messages với `PJF110` trả không có kết quả.
Mỗi từ khóa chính tìm tối đa3 kết quả; đây là tìm kiếm giới hạn, không phải dump
hay rà soát toàn bộ lịch sử. Không truy vấn/đăng lại hội thoại cá nhân không liên quan.

| Nhóm từ khóa | Kết quả có thể dùng |
|---|---|
| Ace 3V, PJF110 | Tin ROM/firmware; không phải proof cho namespace build của dự án |
| 6.1.118 | Có trao đổi về version Nord4 và link OnePlusOSS; không chứng minh module CRC/runtime của Ace3V |
| uprobes, HWBP, breakpoint, smaps, namespace, netns, UAM, cfxf | **Không có kết quả** trong truy vấn giới hạn nhóm này |
| radar | Kết quả thời tiết/hàng không, loại vì không liên quan |
| SUSFS | Tin kernel cộng đồng, không có measured proof cho stack đã pin; không nhận kernel/patch đó vào dự án |
| ColorOS16 | Trao đổi firmware/recovery; không có policy hợp nhất hoặc log namespace phù hợp |
| Bổ sung freezer, neverallow, background | Không có bằng chứng kỹ thuật phù hợp: freezer nghĩa tủ lạnh, background là nhiễu; neverallow không kết quả |
| Bổ sung SELinux | Có báo lỗi policy Bluetooth/AVC của ROM khác; chỉ là đầu mối, không đủ để sinh allow rule |

Trích dẫn ngắn đã loại tên người gửi và dữ liệu cá nhân:

- **TG01** — [219214, 2026-01-29](https://t.me/OnePlusNord4_Official/219214):
  “PJF110_16.0.3.500(CN01)”. Chỉ chứng minh có bài thông báo firmware cộng đồng.
- **TG02** — [168432, 2025-07-30](https://t.me/OnePlusNord4_Official/168432):
  “compatible with Kernel Version 6.1.118”. Không suy rộng Nord4 sang Ace3V/vendor modules.
- **TG03** — [161716, 2025-07-15](https://t.me/OnePlusNord4_Official/161716):
  dẫn [OnePlusOSS issue1](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm7675/issues/1).
  Đây là đầu mối nguồn, không thay exact source SHA của profile.
- **TG04** — [230001, 2026-05-12](https://t.me/OnePlusNord4_Official/230001):
  “the problem is with selinux policy Bluetooth doesn't work”. Kinh nghiệm cảnh
  báo tác động policy lên chức năng máy, **không** proof nguyên nhân trên ColorOS hiện tại.

Không nhận snippet stealth, binary/kernel cộng đồng hoặc mẹo tắt enforcement.
Đối chiếu chính thức: AOSP cgroup/task profiles và cached-app freezer xác nhận
lifecycle do framework quản lý, không do namespace tự miễn trừ. Android16 còn
có API quan sát frozen state qua Binder và thay đổi quota JobScheduler; không
suy ra foreground service bảo đảm chạy vô hạn. [S14,S15,S32,S35]
**Chưa có nguồn xác thực riêng cho cơ chế kill/freezer ColorOS16 của PJF110**.

## 10. Ba nhóm áp dụng: điều kiện rõ ràng, không gán PASS sớm

### Nhóm 1 — Không cần rebuild kernel hiện tại

- Chạy lại kiểm tra config của launcher và fixture trên artifact đã build; xử lý
  snapshot/pcap tổng hợp, dashboard dùng dữ liệu giả lập hoặc đã được ủy quyền.
- Giữ binary từ product image có provenance; dùng dữ liệu tạm có cleanup/quota,
  không chạy binary vô danh để xóa dấu vết. Memfd có thể nghiên cứu cho **IPC dữ liệu**,
  không mặc định execute được trong domain hiện tại.
- Namespace features đã có trong Image nhưng launcher trên điện thoại vẫn phụ
  thuộc toolkit ARM64 Android/product policy/UID đã enroll. Không gọi đây là
  “chạy ngay trên máy” chỉ vì host fixture PASS hoặc máy đã boot.
- HWBP cho chương trình test tự sở hữu là **khả năng kernel cần kiểm chứng quyền**,
  chưa phải chức năng turnkey trên domain hiện tại. Không chọn để né quan sát.

### Nhóm 2 — Product/policy/lifecycle, không sửa kernel

- Compile CIL mẫu cùng toàn bộ ColorOS platform/vendor policy và neverallow;
  pin toolchain, toolkit, file_contexts, transition và UID allocation trong product.
- Giữ sandbox xử lý dữ liệu không có quyền thu thập cross-domain; ưu tiên dữ liệu
  target chủ động xuất. Không blanket-grant sys_ptrace/NET_RAW/BPF hoặc tắt audit.
- Supervisor/product init service minh bạch cho workload hệ thống đã được duyệt;
  app người dùng dùng API lifecycle/foreground service hợp lệ, thông báo rõ,
  tuân quota Android16. Đo cgroup/freezer và hiệu năng/battery/radio thực tế.
- Không né OEM quản lý nền bằng đổi danh tính/giả tiến trình hệ thống. Không tự
  thêm whitelist hoặc kill-prevention khi chưa có product policy được phê duyệt.

### Nhóm 3 — Kernel chỉ khi có yêu cầu chức năng được chứng minh

Hiện **không có nhu cầu đã chứng minh phải sửa kernel** cho containment này.
Không đề xuất kernel filter tiến trình/socket, sửa smaps, rootkit UAPI, triệt audit,
hoặc thêm trường vào task/mm/VMA/inode/sock/net. Không đổi protected exports.

Nếu một chức năng chẩn đoán hợp lệ sau này thực sự thiếu: xác định thiếu sót bằng
reproducer trên test app, ưu tiên API upstream có kiểm soát quyền, rồi mở nhiệm vụ
riêng. Không sửa core struct **vẫn chưa đủ** để bảo đảm CRC: Kconfig, kiểu/hàm export,
dependency và toolchain cũng có thể tác động ABI. Mọi build mới phải đo lại đủ
stock15615/WLAN3081/cellular2642 (46 module), missing0/changed_crc0, protected330,
SELinux manual5/5, rfkill15/TIPC4; không sửa bảng baseline để làm đẹp kết quả.
Không kế thừa boot/radio của test05 hay gán nhãn stable từ báo cáo nghiên cứu.

## 11. Ma trận quyết định cho từng công cụ

| Công cụ | Đầu vào/ranh giới được chọn | Nhóm phù hợp | Điều kiện chưa có |
|---|---|---|---|
| arm64-virtual-page-breakpoint | Profiling test app có ủy quyền; ưu tiên điểm đo hợp tác. Không triển khai consumer che dấu | 1 nếu test tooling/quyền đã có; 2 nếu cần product integration; 3 không có đề xuất kernel hiện tại | Binary/kernel component thực tế, grant perf/tracing, tài nguyên HW và overhead đo thật |
| UAM-CoordDecrypt | UDP/pcap tổng hợp hoặc capture có consent; xử lý offline trong sandbox | 1 cho dữ liệu test, 2 cho endpoint hợp tác | Quyền đối với target/data, backend capture đã duyệt; không thực hiện trích khóa |
| cfxf-physx-collision-reader | Snapshot versioned do test app xuất; callback reader từ snapshot offline | 1 cho xử lý offline, 2 cho IPC product | Schema/binary provenance và kiểm chứng consistency; không cấp đọc app bất kỳ |
| radar-pages | Frontend dữ liệu test; backend/listener phải được xác định riêng | 1 cho frontend offline, 2 nếu cần broker có auth | Backend repo, protocol, port manifest, identity/auth và test boundary |

## 12. Lộ trình kiểm thử có thể kiểm toán cho bước triển khai sau

Các mốc dưới đây **chưa thực thi trên điện thoại trong phiên này**:

1. **R0 — Provenance:** người dùng cung cấp log boot/config/package hash và phiên
   bản firmware; pin binary/source từng công cụ, chỉ dùng workload thuộc quyền kiểm soát.
2. **R1 — Policy/product:** compile full ColorOS policy/neverallow; enroll UID,
   toolkit Android, executable labels và transition; denial phải fail-closed.
3. **R2 — Namespace:** payload và supervisor quan sát PID/net/mnt inode khác nhau;
   PID1 reap sạch; host vẫn thấy task theo quyền; không mount propagation ra host;
   không host-net FD kế thừa, không tự có đường ra ngoài.
4. **R3 — Data correctness:** snapshot sequence/generation nhất quán; partial/stale
   bị từ chối. Đối chiếu `smaps`/`smaps_rollup` nguyên bản, không ép Dirty/Anon về0;
   kiểm tra cross-domain denial và audit còn hoạt động bằng test case được phép.
5. **R4 — Performance/resources:** đo p50/p95/p99, CPU, RSS, page faults, drops,
   sampling coverage trên dữ liệu thử; dùng budget do chủ máy duyệt, không bịa ngưỡng.
   Khi xem HWBP phải ghi slot admission/ENOSPC/CPU affinity, không mặc định multiplex.
6. **R5 — Lifecycle/radio:** screen-off/cached/freezer/restart/cleanup dưới policy
   chuẩn; xác nhận TIPC/rfkill, Wi-Fi, 4G/cuộc gọi/VoLTE với người vận hành tại máy.
   Không đổi modem/network driver hoặc whitelist để vượt kiểm chứng.

Tiêu chí hoàn tất của nhiệm vụ hiện tại là **báo cáo có provenance và bảo toàn**,
không phải một bản cloak mới hoặc certification runtime cho4 công cụ.

## 13. Nhật ký kiểm chứng và bảo toàn của phiên docs-only

- Baseline đọc lại: **68 tệp** = ledger67 trước đó + ZIP thử nghiệm hiện hành;
  main/tag/feature refs đúng giá trị người dùng yêu cầu. Kết quả kiểm tra cuối
  được ghi trong progress và evidence cục bộ, không thay dữ liệu CRC/kernel.
- Không sửa code, profile, Kconfig, policy, installer hoặc ZIP. Không tải firmware,
  không compile kernel, không chạy adb/fastboot, không tạo tag/release/merge/push.
- Run46350342509 và Run46355267502 là **bằng chứng lịch sử**, không giả run nghiên
  cứu mới. Báo cáo này không thay `boot_smoke=UNVERIFIED` trong verifier bằng PASS.
- Bốn role transaction cũ tiếp tục lưu tại
  `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/lane1-transaction/`:
  `MODIFIED_FILE`, `DIFF_FILE`, `VERIFICATION.txt`, `ROLLBACK.sh`.
  Replay installer dùng cùng release spoof/PJF110/4K vẫn phải cho
  **BASELINE exit1 / MODIFIED exit0 / ROLLBACK exit1**. Đây là kiểm tra installer,
  không phải proof namespace/ẩn công cụ; rollback chỉ tác động bản sao installer.
- Bản báo cáo và checkpoint được chuẩn bị cho commit docs-only trên nhánh hiện
  tại sau kiểm tra provenance/tính nhất quán/preservation; SHA cụ thể ghi trong
  bàn giao. Không push hoặc kích hoạt build/release chỉ vì có thay đổi tài liệu.

Kiểm tra mới của phiên: **18 Python tests (10 isolation + 8 kernel-profile/guard),
real host namespace smoke và CIL controls PASS**; report integrity kiểm tra 35 source IDs
đã tải HTTP200/SHA256, preservation68 và mock installer replay PASS. Đây không
phải lần chạy full local gates/CI hoặc runtime điện thoại mới.

## 14. Danh mục nguồn trực tiếp

Các ID dưới đây được dùng trong nội dung; URL pin commit khi có thể. HTTP200 chỉ
chứng minh đã tải được nguồn, không tự chứng minh kết luận hay tương thích thiết bị.
- **S01** — [https://man7.org/linux/man-pages/man7/pid_namespaces.7.html](https://man7.org/linux/man-pages/man7/pid_namespaces.7.html)
- **S02** — [https://man7.org/linux/man-pages/man7/network_namespaces.7.html](https://man7.org/linux/man-pages/man7/network_namespaces.7.html)
- **S03** — [https://man7.org/linux/man-pages/man7/mount_namespaces.7.html](https://man7.org/linux/man-pages/man7/mount_namespaces.7.html)
- **S04** — [https://man7.org/linux/man-pages/man2/memfd_create.2.html](https://man7.org/linux/man-pages/man2/memfd_create.2.html)
- **S05** — [https://man7.org/linux/man-pages/man2/execveat.2.html](https://man7.org/linux/man-pages/man2/execveat.2.html)
- **S06** — [https://man7.org/linux/man-pages/man2/process_vm_readv.2.html](https://man7.org/linux/man-pages/man2/process_vm_readv.2.html)
- **S07** — [https://man7.org/linux/man-pages/man5/proc_pid_mem.5.html](https://man7.org/linux/man-pages/man5/proc_pid_mem.5.html)
- **S08** — [https://man7.org/linux/man-pages/man2/ptrace.2.html](https://man7.org/linux/man-pages/man2/ptrace.2.html)
- **S09** — [https://www.kernel.org/doc/html/v6.1/admin-guide/perf-security.html](https://www.kernel.org/doc/html/v6.1/admin-guide/perf-security.html)
- **S10** — [https://www.kernel.org/doc/html/v6.1/trace/uprobetracer.html](https://www.kernel.org/doc/html/v6.1/trace/uprobetracer.html)
- **S11** — [https://www.kernel.org/doc/html/v6.1/filesystems/overlayfs.html](https://www.kernel.org/doc/html/v6.1/filesystems/overlayfs.html)
- **S12** — [https://www.kernel.org/doc/html/v6.1/admin-guide/cgroup-v2.html](https://www.kernel.org/doc/html/v6.1/admin-guide/cgroup-v2.html)
- **S13** — [https://source.android.com/docs/security/features/selinux/customize](https://source.android.com/docs/security/features/selinux/customize)
- **S14** — [https://source.android.com/docs/core/perf/cached-apps-freezer](https://source.android.com/docs/core/perf/cached-apps-freezer)
- **S15** — [https://developer.android.com/develop/background-work/services/fgs/service-types](https://developer.android.com/develop/background-work/services/fgs/service-types)
- **S16** — [https://source.android.com/docs/core/architecture/kernel/bpf](https://source.android.com/docs/core/architecture/kernel/bpf)
- **S17** — [https://raw.githubusercontent.com/OnePlusOSS/android_kernel_common_oneplus_sm7675/65c3035422d899d95bfde4e30dc426712ffe52f2/arch/arm64/kernel/hw_breakpoint.c](https://raw.githubusercontent.com/OnePlusOSS/android_kernel_common_oneplus_sm7675/65c3035422d899d95bfde4e30dc426712ffe52f2/arch/arm64/kernel/hw_breakpoint.c)
- **S18** — [https://raw.githubusercontent.com/OnePlusOSS/android_kernel_common_oneplus_sm7675/65c3035422d899d95bfde4e30dc426712ffe52f2/kernel/events/hw_breakpoint.c](https://raw.githubusercontent.com/OnePlusOSS/android_kernel_common_oneplus_sm7675/65c3035422d899d95bfde4e30dc426712ffe52f2/kernel/events/hw_breakpoint.c)
- **S19** — [https://raw.githubusercontent.com/OnePlusOSS/android_kernel_common_oneplus_sm7675/65c3035422d899d95bfde4e30dc426712ffe52f2/kernel/events/uprobes.c](https://raw.githubusercontent.com/OnePlusOSS/android_kernel_common_oneplus_sm7675/65c3035422d899d95bfde4e30dc426712ffe52f2/kernel/events/uprobes.c)
- **S20** — [https://raw.githubusercontent.com/OnePlusOSS/android_kernel_common_oneplus_sm7675/65c3035422d899d95bfde4e30dc426712ffe52f2/mm/process_vm_access.c](https://raw.githubusercontent.com/OnePlusOSS/android_kernel_common_oneplus_sm7675/65c3035422d899d95bfde4e30dc426712ffe52f2/mm/process_vm_access.c)
- **S21** — [https://raw.githubusercontent.com/OnePlusOSS/android_kernel_common_oneplus_sm7675/65c3035422d899d95bfde4e30dc426712ffe52f2/fs/proc/base.c](https://raw.githubusercontent.com/OnePlusOSS/android_kernel_common_oneplus_sm7675/65c3035422d899d95bfde4e30dc426712ffe52f2/fs/proc/base.c)
- **S22** — [https://raw.githubusercontent.com/OnePlusOSS/android_kernel_common_oneplus_sm7675/65c3035422d899d95bfde4e30dc426712ffe52f2/fs/proc/task_mmu.c](https://raw.githubusercontent.com/OnePlusOSS/android_kernel_common_oneplus_sm7675/65c3035422d899d95bfde4e30dc426712ffe52f2/fs/proc/task_mmu.c)
- **S23** — [https://raw.githubusercontent.com/OnePlusOSS/android_kernel_common_oneplus_sm7675/65c3035422d899d95bfde4e30dc426712ffe52f2/net/packet/af_packet.c](https://raw.githubusercontent.com/OnePlusOSS/android_kernel_common_oneplus_sm7675/65c3035422d899d95bfde4e30dc426712ffe52f2/net/packet/af_packet.c)
- **S24** — [https://android.googlesource.com/platform/system/sepolicy/+/d4a7f392598cee96d9479a8ac0f84259c19b043a/private/app_neverallows.te?format=TEXT](https://android.googlesource.com/platform/system/sepolicy/+/d4a7f392598cee96d9479a8ac0f84259c19b043a/private/app_neverallows.te?format=TEXT)
- **S25** — [https://android.googlesource.com/platform/system/sepolicy/+/d4a7f392598cee96d9479a8ac0f84259c19b043a/private/domain.te?format=TEXT](https://android.googlesource.com/platform/system/sepolicy/+/d4a7f392598cee96d9479a8ac0f84259c19b043a/private/domain.te?format=TEXT)
- **S28** — [https://man7.org/linux/man-pages/man2/perf_event_open.2.html](https://man7.org/linux/man-pages/man2/perf_event_open.2.html)
- **S29** — [https://man7.org/linux/man-pages/man7/packet.7.html](https://man7.org/linux/man-pages/man7/packet.7.html)
- **S30** — [https://man7.org/linux/man-pages/man5/proc_pid_smaps.5.html](https://man7.org/linux/man-pages/man5/proc_pid_smaps.5.html)
- **S31** — [https://docs.kernel.org/bpf/libbpf/program_types.html](https://docs.kernel.org/bpf/libbpf/program_types.html)
- **S32** — [https://source.android.com/docs/core/perf/cgroups](https://source.android.com/docs/core/perf/cgroups)
- **S33** — [https://raw.githubusercontent.com/OnePlusOSS/android_kernel_common_oneplus_sm7675/65c3035422d899d95bfde4e30dc426712ffe52f2/arch/arm64/include/asm/hw_breakpoint.h](https://raw.githubusercontent.com/OnePlusOSS/android_kernel_common_oneplus_sm7675/65c3035422d899d95bfde4e30dc426712ffe52f2/arch/arm64/include/asm/hw_breakpoint.h)
- **S35** — [https://developer.android.com/about/versions/16/behavior-changes-all](https://developer.android.com/about/versions/16/behavior-changes-all)
- **S37** — [https://android.googlesource.com/platform/system/sepolicy/+/d4a7f392598cee96d9479a8ac0f84259c19b043a/private/app.te?format=TEXT](https://android.googlesource.com/platform/system/sepolicy/+/d4a7f392598cee96d9479a8ac0f84259c19b043a/private/app.te?format=TEXT)
- **S38** — [https://android.googlesource.com/platform/system/sepolicy/+/d4a7f392598cee96d9479a8ac0f84259c19b043a/private/untrusted_app_all.te?format=TEXT](https://android.googlesource.com/platform/system/sepolicy/+/d4a7f392598cee96d9479a8ac0f84259c19b043a/private/untrusted_app_all.te?format=TEXT)
- **S39** — [https://android.googlesource.com/platform/system/sepolicy/+/d4a7f392598cee96d9479a8ac0f84259c19b043a/private/isolated_app_all.te?format=TEXT](https://android.googlesource.com/platform/system/sepolicy/+/d4a7f392598cee96d9479a8ac0f84259c19b043a/private/isolated_app_all.te?format=TEXT)
- **T01** — [LightSnow-x/arm64-virtual-page-breakpoint @ 0e00b762f1970f80375b7be6e6e0f4763e1a3097](https://github.com/LightSnow-x/arm64-virtual-page-breakpoint/tree/0e00b762f1970f80375b7be6e6e0f4763e1a3097); README HTTP200; README reviewed.
- **T02** — [LightSnow-x/UAM-CoordDecrypt @ aa05d12c026b53472194e5ad7e7eb070dbc078ce](https://github.com/LightSnow-x/UAM-CoordDecrypt/tree/aa05d12c026b53472194e5ad7e7eb070dbc078ce); README HTTP200; README reviewed.
- **T03** — [LightSnow-x/cfxf-physx-collision-reader @ 155e319194c6acd604262d9c5cc43957637104f6](https://github.com/LightSnow-x/cfxf-physx-collision-reader/tree/155e319194c6acd604262d9c5cc43957637104f6); README HTTP200; README reviewed.
- **T04** — [LightSnow-x/radar-pages @ 3d6f54f29614cfaac7024223d028040639ec0b2d](https://github.com/LightSnow-x/radar-pages/tree/3d6f54f29614cfaac7024223d028040639ec0b2d); README HTTP404; root tree reviewed; backend unverified.

Nguồn version6.1 dùng làm cơ sở API: [Linux documentation6.1](https://www.kernel.org/doc/html/v6.1/). Không đưa URL404/timeout vào danh sách chứng cứ khẳng định.
