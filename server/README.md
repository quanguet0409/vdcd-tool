# Chạy MyVDCD trên server (không cần bật máy tính)

Tool chỉ là HTTP client gọi API `hris.vdcd.vn` → chạy 24/7 trên bất kỳ máy nào có Python 3.8+.
Không cần PySide6/tkinter cho chế độ server (`server/run.py` chỉ dùng stdlib).

## Cách dùng runner

```bash
python server/run.py checkin          # check-in toàn bộ accounts.json
python server/run.py checkout         # check-out
python server/run.py status           # đọc trạng thái hôm nay
python server/run.py checkin --email d2@gmail.com
VDCD_DATA_DIR=/opt/vdcd/data python server/run.py checkin
```

- Đọc `accounts.json` (cùng schema app: email/password/office/photoDir + `proxy`, khung giờ…)
  từ `VDCD_DATA_DIR` (mặc định `MyVDCD/data`)
- Log ghi ra `<data>/logs/server-YYYYMMDD.log`
- Exit code `1` nếu có nick lỗi → cron/monitoring bắt được
- Proxy từng nick (`"proxy": "http://…"`) và photo shuffle hoạt động y như app

## Phương án A — VPS (ổn định nhất, ~50–100k VND/tháng)

Một VPS Ubuntu 22/24 (1 vCPU/512MB–1GB là đủ; Oracle Cloud Free ARM / Hetzner / Vultr / Vietnix…).

```bash
# trên VPS, sau khi ssh vào
git clone https://github.com/quanguet0409/vdcd-tool.git /opt/vdcd   # hoặc để script tự clone
bash /opt/vdcd/server/deploy-vps.sh
# sửa nick thật:
nano /opt/vdcd/data/accounts.json     # email / password / photoDir / proxy
# copy ảnh xác thực lên VPS (scp) rồi trỏ photoDir tới file đó, vd /opt/vdcd/data/photo.jpg
python3 /opt/vdcd/server/run.py status   # test tay
```

Script tự:
- cài python3 + cron, set timezone `Asia/Ho_Chi_Minh`
- thêm 2 dòng cron: **07:55** check-in, **17:30** check-out (T2–T6), mỗi lần `sleep $((RANDOM % 300))` cho tự nhiên
- tạo mẫu `data/accounts.json` nếu chưa có

Chạy tay không cần cron:

```bash
VDCD_DATA_DIR=/opt/vdcd/data python3 /opt/vdcd/server/run.py checkin
```

## Phương án B — GitHub Actions (free, không cần VPS)

Repo đã có 2 workflow: `.github/workflows/attendance-checkin.yml` (cron 00:55 UTC = 07:55 VN, T2–T6)
và `attendance-checkout.yml` (10:30 UTC = 17:30 VN).

Cần tạo 2 **Repository secrets** (Settings → Secrets and variables → Actions):

| Secret | Nội dung |
|---|---|
| `VDCD_ACCOUNTS_JSON` | Nội dung `accounts.json` (JSON array). `photoDir` để `"MyVDCD/data/photo.jpg"` |
| `VDCD_PHOTO_B64` | ảnh xác thực mã hoá base64: `base64 -w0 photo.jpg` |

Muốn chạy tay: Actions → *MyVDCD check-in* → **Run workflow**.

Lưu ý GitHub Actions:
- Cron của GitHub có thể trễ 5–15 phút (bình thường), đôi khi bị bỏ nếu hệ thống tải cao → dùng khung giờ rộng (07:30–08:30) vẫn ok
- Workflow bị **tắt sau 60 ngày repo không có commit** → vào Actions bật lại hoặc commit nhẹ
- IP là IP của GitHub runner (thay đổi liên tục) — muốn IP cố định thì gắn `proxy` vào từng nick
- Repo public: secrets vẫn được mã hoá, không lộ. **Không bao giờ commit accounts.json / ảnh thật**

### GitHub schedule có thể trễ / bị bỏ (đã gặp thật)

Trong vận hành thực tế gặp: cron `30 10 * * 1-5` (17:30 VN) của của checkout chạy lúc **01:14 VN** (trễ 7h44), còn cron check-in 07:55 không chạy. Đây là hạn chế đã biết của `schedule` trên GitHub Actions (delay/drop khi tải cao, đặc biệt repo công khai).

Cách giảm rủi ro (đã áp dụng trong repo):
- Cron chạy **mỗi 10 phút** trong `07:00–08:50` (check-in) và `17:00–19:50` (check-out) VN, **T2–T7**
- Lệnh có cờ `--window`: đọc `schedule.json` (repo root) hoặc field account — chỉ chấm khi đúng **ngày** (`days`) + đúng **khung giờ**; ngoài khung → `SKIP` (exit 0), không gọi API
- Mặc định: `days=1,2,3,4,5,6` · check-in `07:30–07:59` · check-out `18:00–19:00`; sửa trong app → Settings → ☁ Đẩy lịch auto lên cloud
- Ghim **nhiều cơ hội** → chỉ cần 1 lần chạy trúng khung giờ là xong; các lần sau nhận "Đã chấm công hôm nay" = OK

Muốn **đúng giờ tuyệt đối** thì dùng nguồn cron ngoài (miễn phí) gọi `workflow_dispatch`:
- **cron-job.org** (free): tạo 2 job POST tới
  `https://api.github.com/repos/quanguet0409/vdcd-tool/actions/workflows/attendance-checkin.yml/dispatches`
  và `…/attendance-checkout.yml/dispatches`
  - Body: `{"ref":"main"}`
  - Header: `Authorization: Bearer <GitHub token>`, `Accept: application/vnd.github+json`, `Content-Type: application/json`
  - Giờ: 07:55 và 17:30 (T2–T6, timezone Asia/Ho_Chi_Minh)
- Hoặc Cloudflare Worker Cron Trigger gọi API trên, hoặc VPS cron (Phương án C).

## Phương án C — server bất kỳ có Python (cron tay)

```cron
VDCD_DATA_DIR=/opt/vdcd/data
55 7 * * 1-5  python3 /opt/vdcd/server/run.py checkin  >> /opt/vdcd/data/cron.log 2>&1
30 17 * * 1-5 python3 /opt/vdcd/server/run.py checkout >> /opt/vdcd/data/cron.log 2>&1
```

## Lưu ý chung

- Server/VPS sẽ để lại `checkinIp` = IP server trong record chấm công (đúng như bản app chạy máy nhà) — dùng `proxy` per-nick nếu cần IP khác
- Bản app desktop (PySide6) có thêm xem ảnh, sửa từng nick, auto theo khung giờ… — server runner chỉ cần `accounts.json` + ảnh
- Không cần đồng bộ gì thêm: app và server đọc cùng 1 file schema `accounts.json`


## Thông báo Telegram (feature 1) + cảnh báo miss-window (3) + quên checkout hôm qua (4)

### App (desktop)
Settings → **TELEGRAM — THÔNG BÁO KẾT QUẢ AUTO**: nhập bot token + chat id → **Lưu & gửi thử**.
- Mỗi lần ☁ AUTO CHECK-IN/OUT xong/lỗi → Telegram (kèm link run)
- Auto local chạy xong → Telegram
- Watchdog trong app (mỗi 60s): sau `checkinTo` mà chưa checkin, sau `checkoutTo` mà chưa checkout, hoặc hôm qua còn record chưa checkout → log WARN + toast + Telegram (1 lần/ngày)

### Cloud (GitHub Actions)
Thêm 2 secrets: `VDCD_TG_TOKEN`, `VDCD_TG_CHAT` (Settings → Secrets → Actions).
- Workflow `attendance-checkin` / `attendance-checkout` gửi summary Telegram sau mỗi run
- Workflow mới **`attendance-watch.yml`** — cron `5 1,12 * * 1-6` (08:05 & 19:05 VN, T2–T7) chạy `python server/run.py watch`:
  - ⚠ chưa check-in sau khung, ⚠ chưa check-out sau khung, ⚠ hôm qua quên checkout
  - exit 0 kể cả có cảnh báo (cảnh báo là thông tin, không phải lỗi CI)

Tạo bot: @BotFather → /newbot → token; chat id: nhắn /start bot rồi GET `api.telegram.org/bot<TOKEN>/getUpdates`.

## Cron ngoài đúng giờ (feature 2) — Cloudflare Worker

`server/cloudflare-worker/` có sẵn `worker.js` + `wrangler.toml` (cron 00:30 & 11:00 UTC = 07:30 & 18:00 VN, T2–T7 → gọi `workflow_dispatch`). LƯU Ý: Cloudflare đánh số thứ Quartz (1=CN … 7=T7) — dùng tên `MON-SAT`, đừng dùng `1-6` kẻo mất thứ 7.

```bash
npm i -g wrangler
wrangler login
cd server/cloudflare-worker
wrangler secret put GH_TOKEN     # GitHub PAT fine-grained: Actions read & write, repo này
wrangler deploy
# test tay: https://<worker>.workers.dev/?wf=attendance-checkin.yml
```

Không dùng Cloudflare thì **cron-job.org** (free) — xem mục cron ngoài ở trên.
