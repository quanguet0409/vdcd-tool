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

Trong **Accounts → Edit** (hoặc dialog Thêm tài khoản) có mục:

- Bật/tắt **Auto check-in / check-out theo khung giờ**
- **Check-in từ** `HH:MM` **đến** `HH:MM` (vd 07:30 → 08:30)
- **Check-out từ** `HH:MM` **đến** `HH:MM` (vd 17:00 → 18:00)

Khi app đang mở, scheduler kiểm tra mỗi 30 giây: tài khoản nào đang trong khung giờ và chưa chấm công hôm nay sẽ tự chấm **1 lần/ngày** (lưu cờ trong `state.json`). Khung giờ qua đêm (`22:00 → 06:00`) cũng hỗ trợ.

Các key này là **tuỳ chọn bổ sung** trong `accounts.json` — schema cũ (email/password/office/photoDir) vẫn load bình thường, tool CLI v1.x dùng chung file được.

```json
[
  {
    "email": "user@gmail.com", "password": "***",
    "office": 0, "photoDir": "C:\\anh\\user1",
    "checkinFrom": "07:30", "checkinTo": "08:30",
    "checkoutFrom": "17:00", "checkoutTo": "18:00",
    "auto": true
  }
]
```

## Proxy riêng cho từng nick (mỗi nick 1 IP)

Trong **Accounts → Edit/Add** có ô **Proxy riêng cho nick này** — điền proxy dạng:

```
http://user:pass@ip:port
https://user:pass@ip:port
socks5://user:pass@ip:port      (cần pysocks — exe đã bundle sẵn)
```

- Toàn bộ request của nick đó (**login, upload ảnh, check-in, check-out, status, auto** đều đi qua proxy này) → server thấy IP của proxy, không thấy IP thật.
- Để trống = dùng IP thật như cũ.
- Nick hiện proxy sẽ thấy dòng `proxy http://...` nhỏ dưới email trong bảng Accounts.
- Proxy chết/sai → lỗi báo rõ *"Không kết nối được proxy ..."* trong Console.
- Muốn mỗi nick 1 IP: mua/rotate proxy (residential/datacenter) rồi gán 1 proxy vào từng nick trong accounts.json (`"proxy": "http://..."`).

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
