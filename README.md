# 🐴 MyVDCD Auto Check-in/out Tool

Tool chấm công tự động cho **MyVDCD HRIS** (`hris.vdcd.vn`) — GUI desktop + CLI trong **một file duy nhất**, chỉ dùng thư viện chuẩn Python (không cần `pip install` gì cả).

## Cách hoạt động

Tool gọi thẳng API nội bộ của MyVDCD (đã reverse-engineer từ frontend):

| Bước | Endpoint |
|---|---|
| Đăng nhập (JWT) | `POST /api/v1/authentication/jwt/login` |
| Upload ảnh xác thực | `POST /api/v1/upload/blob/attach` |
| Check-in (kèm toạ độ GPS) | `POST /api/v1/attendances/checkin` |
| Check-out | `POST /api/v1/attendances/checkout` |
| Trạng thái trong ngày | `GET /api/v1/attendances/{userId}/attendance-today` |

Token được cache trong `token.json` và tự động gia hạn khi hết hạn.

## Cài đặt

```bash
git clone https://github.com/quanguet0409/vdcd-tool.git
cd vdcd-tool
python vdcd_tool.py        # mở GUI
```

Yêu cầu: Python 3.8+ (tkinter có sẵn trên Windows/macOS; Linux cần `sudo apt install python3-tk`).

## Sử dụng

### GUI
```bash
python vdcd_tool.py
```
- Nhập **email + mật khẩu** (lưu vào `config.json`, tự điền lần sau)
- Chọn **địa chỉ GPS** hợp lệ (2 cơ sở có sẵn)
- Chọn **ảnh thẻ** dùng để xác thực
- Bấm **CHECK-IN / CHECK-OUT / Trạng thái**

### CLI (tiện hẹn giờ)
```bash
python vdcd_tool.py status
python vdcd_tool.py checkin
python vdcd_tool.py checkout
```

## 🗺 Chọn vị trí trên bản đồ

Trong panel **GPS LOCATION** → bấm **🗺 Chọn trên bản đồ**:

- Cửa sổ bản đồ mở ra (OpenStreetMap tiles — không cần API key), center sẵn ở cơ sở đang chọn
- **Click vào điểm muốn chấm công** → marker đỏ hiện ra, tọa độ hiện ngay bên dưới (đồng thời copy vào clipboard)
- Bấm **✓ Lưu vị trí này** → tọa độ ghi vào `config.json` (`custom_lat`, `custom_lon`), xuất hiện trong dropdown GPS với tên **"Vị trí tùy chọn (bản đồ)"** và được áp cho toàn bộ tài khoản
- CLI dùng được vị trí này: `accounts.json` để `"office": 2`

> Lưu ý: hệ thống chỉ validate GPS theo vùng hợp lệ của công ty — chọn điểm lệch quá xa khu vực cho phép sẽ bị từ chối khi check-in.

## Batch — nhiều tài khoản (GUI + CLI)

Điền `accounts.json` (tool tự tạo file mẫu khi chạy lần đầu):

```json
[
  { "email": "user1@gmail.com", "password": "…", "office": 0, "photoDir": "C:\\anh\\user1" },
  { "email": "user2@gmail.com", "password": "…", "office": 1, "photoDir": "C:\\anh\\user2" }
]
```

- `photoDir` = thư mục ảnh của tài khoản đó. Mỗi lần check-in tool **chọn ngẫu nhiên 1 ảnh trong thư mục, không lặp ảnh vừa dùng** (`state.json` ghi nhớ). Nếu thư mục chỉ có 1 ảnh thì dùng ảnh đó.
- CLI: `python vdcd_tool.py batch-checkin` · `batch-checkout` · `batch-status` · `accounts`
- GUI: 3 nút Batch ở dưới cùng.
- Tất cả tài khoản chạy **song song** (tối đa 8 luồng).

## Bản .exe (không cần cài Python)

Tải `MyVDCD-Tool.exe` từ tab **Releases**. Đặt file anywhere, chạy:

```bat
MyVDCD-Tool.exe                :: GUI
MyVDCD-Tool.exe batch-checkin  :: CLI batch
```

`config.json` / `accounts.json` / `token.json` được ghi **cạnh file exe**.

Build exe từ source (nếu tự build):

```bash
pip install pyinstaller
pyinstaller --onefile --name MyVDCD-Tool vdcd_tool.py
```

## Hẹn giờ tự động (Windows Task Scheduler)

```bat
:: Check-in 7:55 thứ 2..6 (+ jitter ngẫu nhiên nếu bạn tự thêm)
schtasks /Create /TN "VDCD_Checkin"  /TR "\"C:\Path\to\python.exe\" \"C:\vdcd-tool\vdcd_tool.py\" checkin"  /SC WEEKLY /D MON,TUE,WED,THU,FRI /ST 07:55 /F

:: Check-out 17:30
schtasks /Create /TN "VDCD_Checkout" /TR "\"C:\Path\to\python.exe\" \"C:\vdcd-tool\vdcd_tool.py\" checkout" /SC WEEKLY /D MON,TUE,WED,THU,FRI /ST 17:30 /F
```

## Cấu trúc file

| File | Ý nghĩa | Cam kết git? |
|---|---|---|
| `vdcd_tool.py` | Toàn bộ tool (GUI + CLI) | ✅ |
| `config.json` | Email/mật khẩu/toạ độ/ảnh | ❌ gitignored |
| `accounts.json` | Danh sách tài khoản batch (có mật khẩu!) | ❌ gitignored |
| `state.json` | Ghi nhớ ảnh đã dùng (shuffle) | ❌ gitignored |
| `token.json` | JWT cache | ❌ gitignored |
| `anhithe.jpg` | Ảnh xác thực của bạn | ❌ gitignored |

## Lưu ý

- Toạ độ GPS phải nằm trong vùng hợp lệ của hệ thống (tool mặc định dùng 1 trong 2 cơ sở đã khai báo).
- Ảnh xác thực được server lưu lại — dùng ảnh thẻ thật của bạn.
- Tool chạy với tài khoản của chính bạn; vui lòng tuân thủ nội quy chấm công của đơn vị.
