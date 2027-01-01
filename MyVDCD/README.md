# MyVDCD 2.0 — Premium Enterprise Desktop UI

Ứng dụng chấm công tự động **MyVDCD** viết bằng **PySide6 + Qt Quick/QML**, giao diện Premium Dark (Deep Navy `#0B1020`, Electric Blue `#4F8CFF`, Emerald `#10B981`, Soft Red `#EF4444`).

## Chạy

```bash
pip install -r requirements.txt
python main.py
```

Hoặc tải `MyVDCD-2.exe` trong tab Releases (không cần cài Python).

## Cấu trúc

```
MyVDCD/
  main.py                  # entry — QGuiApplication + QQmlApplicationEngine
  requirements.txt
  backend/core.py          # API, auth, check-in/out, batch, photo shuffle, accounts, auto windows
  bridge/app_bridge.py     # QObject: Property / Slot / Signal cho QML, worker threads
  qml/
    Main.qml               # cửa sổ chính: sidebar + header + StackLayout pages + toasts
    styles/Theme.qml       # design tokens (colors, font scale)
    components/            # Sidebar, TopHeader, StatCard, AppButton, Field, ToastItem
    pages/                 # Dashboard, Accounts, Attendance, Console, Batch, Settings
    dialogs/               # AccountDialog, ConfirmDialog
  data/                    # accounts.json · config.json · tokens.json · state.json (không commit)
  assets/                  # icon/font (nếu bổ sung)
```

## Tính năng

| Trang | Chức năng |
|---|---|
| **Overview** | 4 stat card (Total Accounts / Checked In / Checked Out / Failed Tasks) — số liệu thật từ API; hoạt động gần đây; chấm công hôm nay từng account; trạng thái automation |
| **Accounts** | Bảng tài khoản: email, mật khẩu ẩn (có toggle), GPS, ảnh, trạng thái, khung auto; tìm kiếm + filter; Test / Edit / Xoá; dialog Thêm/Sửa |
| **Attendance** | Chọn tài khoản, GPS (đổi cơ sở / mở bản đồ chọn điểm), xem ảnh xác thực (Browse/Remove), 3 nút CHECK-IN / CHECK-OUT / CHECK STATUS |
| **Console** | Log realtime monospace (Cascadia Mono), màu theo level, search, filter level, pause auto-scroll, Copy, Export, Clear |
| **Automation** | Batch Check-in / Check-out / Status, progress bar %, đếm Total/Success/Failed/Processing, kết quả từng tài khoản + thời gian |
| **Settings** | Cỡ chữ (80–140%), bật/tắt animation, danh sách GPS + thêm vị trí tùy chọn, thông tin app |

## Auto theo khung giờ từng tài khoản

Mặc định: **T2–T7**, check-in **07:30–07:59**, check-out **18:00–19:00** (chỉnh được từng nick trong Accounts → Edit):

- **Ngày**: `1,2,3,4,5,6` (1=T2 … 6=T7, 7=CN) — rỗng = mọi ngày
- **Check-in từ → đến**, **Check-out từ → đến** (HH:MM, hỗ trợ khung qua đêm)
- Bật/tắt **Auto**

Khi app mở, scheduler kiểm tra 30s/lần: tài khoản đúng ngày + đang trong khung + chưa chấm hôm nay → tự chấm 1 lần/ngày (cờ trong `state.json`).

**Cloud (GitHub Actions)** — máy không cần bật: lịch đọc từ `schedule.json` ở repo root; trong app, sửa khung giờ/ngày của account → **Settings → GITHUB ACTIONS → ☁ Đẩy lịch auto lên cloud** (app ghi `schedule.json` qua GitHub API). Workflow chạy mỗi 10 phút trong dải rộng, `--window` chỉ chấm khi đúng ngày + đúng khung → nhiều cơ hội trúng giờ dù GitHub schedule có trễ.
Nút **☁ AUTO CHECK-IN / ☁ AUTO CHECK-OUT** ở Overview: hiện **progress** (dispatch → queued → running → kết quả), lỗi báo rõ **step bị fail** + link run; nếu hôm nay đã chấm rồi vẫn chạy được bình thường (báo "đã chấm công hôm nay" = OK) và lịch ngày mai vẫn giữ nguyên — card hiện **"Kế tiếp: check-in … · check-out …"**.

## Xử lý "Bạn đã chấm công hôm nay"

Khi server trả lỗi này (đã có record trong ngày), app không báo lỗi đỏ mà hiện toast thông tin **"Đã chấm công hôm nay · ảnh …"** và cập nhật trạng thái thật từ `attendance-today`.

## Build EXE

```bash
pip install pyinstaller PySide6
pyinstaller --noconfirm --onefile --windowed --name MyVDCD-2 ^
  --add-data "qml;qml" main.py
```

## Bảo toàn backend

API endpoints, payload check-in (`attendanceType`, `location{lat,lon,radius}`, `checkinImageAttachmentIds`), upload `/upload/blob/attach`, auth JWT, photo shuffle, batch (8 luồng) — giữ nguyên như bản v1.x (`vdcd_tool.py` ở thư mục gốc repo vẫn hoạt động song song).


## Chấm công Online + trạng thái duyệt
- Accounts → Edit → **Hình thức chấm công**: Văn phòng (attendanceType=1) hoặc **Online** (attendanceType=5) — cùng endpoint `/attendances/checkin`, online gửi thêm `tasks: []`
- Sau khi chấm, Attendance page hiển thị **Duyệt:** lấy từ `explanation` của record (1 Chờ duyệt · 2 Đã duyệt · 3 Từ chối · 4 Cần bổ sung) kèm `processedByUserName` + ngày duyệt + lý do
- Checkout dùng attendanceType của record hôm nay (fallback theo account)
- Online sync lên cloud qua ☁ Đồng bộ tài khoản + ảnh (có `attendanceType` trong accounts JSON)

## Cờ ☁ cloud + CLOUD ACCOUNTS (Settings)

- Mỗi tài khoản có cờ `cloud` (Accounts → Edit → **☁ Chạy trên cloud**; nick mới mặc định bật, nick cũ chưa có cờ = tắt). Accounts hiện badge ☁ cạnh email khi nick bật cờ.
- **☁ Đồng bộ tài khoản + ảnh** chỉ đẩy các nick đang bật ☁ (kèm tối đa 8 ảnh/nick) lên GitHub secrets `VDCD_ACCOUNTS_JSON` + `VDCD_PHOTOS_ZIP_B64`.
- Mục **CLOUD ACCOUNTS** trong Settings liệt kê các nick đang bật ☁: email, hình thức (Văn phòng/Online), khung giờ, số ảnh, ● đã đồng bộ / ○ chưa, và **lần đồng bộ cuối** (lưu trong `config.json` local, không lên git). Nút **Gỡ khỏi cloud** tắt cờ ☁ của nick rồi tự đẩy lại secret + ảnh ngay — nick vẫn còn trong danh sách local.
- Không còn nick nào bật ☁ mà bấm Đồng bộ → app ghi `VDCD_ACCOUNTS_JSON = []` và xoá secret ảnh → cloud trống hẳn. `server/run.py` khi cloud có 0 tài khoản sẽ bỏ qua (exit 0), không crash nhánh `--window`.
- GitHub secret là **write-only** (không đọc lại được) → danh sách cloud phản ánh đúng những gì app đã đẩy theo cờ ☁ local; muốn chắc thì bấm Đồng bộ 1 lần sau khi sửa cờ.
- Cần `PyNaCl` để mã hoá secret khi đồng bộ (đã thêm vào `requirements.txt`); token GitHub phải có quyền **Secrets: Read and write** + **Contents: Read and write** (fine-grained) trên repo.
- **☁ Kiểm tra cloud**: dispatch workflow `attendance-info.yml` (chỉ đọc — in ra danh sách tài khoản thật trong secret + lịch `schedule.json`, không gọi API chấm công) rồi đọc log trả về → hiện đúng "TRÊN CLOUD THẬT" trong Settings.
- **⏹ Hủy tác vụ cloud**: hủy mọi workflow run `attendance-*` đang chạy / đang xếp hàng trên GitHub Actions (cần token quyền Actions: Read and write).
- **Ảnh cloud tự thu nhỏ** (QImage → JPEG ≤480px, giảm dần tới 140px nếu cần, tối đa 8 ảnh/nick) để vừa giới hạn secret GitHub **48 KB** — trước đây ảnh gốc 65 KB gây lỗi `GitHub 422: Value is too large`. `gh_request` cũng tự thử lại 3 lần khi lỗi mạng tạm thời (timeout/connection aborted).
- **Kiểm tra cloud** hiển thị đúng (đã dedupe dòng log trùng từ file tổng hợp + file từng step).

## Check-in Online theo đơn "Làm online" đã duyệt (tuỳ chọn từng nick)

- Accounts → Edit → bật **📝 Online nếu đơn "Làm online" đã duyệt** (`onlineIfApproved`; Accounts hiện icon 📝). Tắt = dùng `attendanceType` cố định như cũ.
- Khi check-in (app local auto / batch / cloud): app gọi `/api/v1/leave-requests` (API trả toàn công ty → lọc client theo `userId`), tìm đơn `leaveType=3` (Online = "Làm online") phủ **hôm nay** và `status=2` (Đã duyệt):
  - **Đã duyệt** → chấm công **Online** (`attendanceType=5`);
  - **Chờ duyệt / bị từ chối / không có đơn** → chấm công **Văn phòng** (`attendanceType=1`).
- Log/toast ghi rõ lý do: *"đơn làm online ĐÃ DUYỆT (tên người duyệt)"* / *"đơn làm online đang CHỜ duyệt"* / *"không có đơn làm online đã duyệt"*. Lỗi đọc đơn → fallback Văn phòng.
- Nút **Test** (Accounts) và **CHECK STATUS** hiện thêm dòng `📝 Đơn hôm nay: … → check-in sẽ chọn Online (5)` / `… → check-in sẽ chọn Văn phòng (1)`; nếu cờ tắt: `📝 Online-theo-đơn: tắt → hình thức cố định …`.
- Cloud: cờ `onlineIfApproved` nằm trong accounts JSON (bấm **☁ Đồng bộ tài khoản + ảnh** sau khi bật/tắt).
- Endpoint `/leave-requests` trả về `leaveType` (1 Nghỉ phép · 2 Công tác · 3 Làm online), `status` (1 Pending · 2 Approved · 3 Rejected), `startDate/endDate`, `startSession/endSession` (1 Sáng · 2 Chiều) — đọc từ frontend HRIS.

## Sửa cron ngoài (Cloudflare Worker) bỏ qua lịch ngày/khung giờ

- `attendance-checkin.yml` / `attendance-checkout.yml` giờ **luôn dùng `--window`** (chỉ chạy đúng ngày + khung giờ của account) cho cả `schedule` lẫn `workflow_dispatch` không có input. Nút **☁ AUTO CHECK-IN / AUTO CHECK-OUT** trong app dispatch kèm `inputs.force=1` → chạy ngay, bỏ qua ngày/khung giờ như trước.
- Lỗi cũ: Cloudflare Worker (cron 07:30 / 18:00 VN) dispatch trần → workflow chạy `run.py` không `--window` → **ngày nghỉ vẫn chấm công** (vd 01/01/2027 thứ 6, `days=1,2,3,4,6`, lamnv vẫn bị check-in 07:31 + check-out 18:01).
- Log `SKIP`/`Trong khung` của `server/run.py` in đúng tên thứ (trước đây ISO weekday 5 in "thứ 5" thay vì "thứ 6").
