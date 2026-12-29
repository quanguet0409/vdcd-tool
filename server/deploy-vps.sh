#!/usr/bin/env bash
# Deploy MyVDCD headless runner lên VPS Ubuntu/Debian (chạy cron 07:55 & 17:30, T2-T6, giờ VN).
# Cách dùng:  bash server/deploy-vps.sh
# Biến tuỳ chọn: DIR=/opt/vdcd REPO=https://github.com/quanguet0409/vdcd-tool.git
set -e

REPO="${REPO:-https://github.com/quanguet0409/vdcd-tool.git}"
DIR="${DIR:-/opt/vdcd}"

echo "== 1. Cài python3 + git + cron =="
sudo apt-get update -y
sudo apt-get install -y python3 git cron

echo "== 2. Lấy code =="
sudo mkdir -p "$DIR"
sudo chown "$USER":"$USER" "$DIR"
cd "$DIR"
if [ ! -d .git ]; then git clone "$REPO" .; else git pull --ff-only; fi

echo "== 3. Chuẩn bị data =="
mkdir -p "$DIR/data"
if [ ! -f "$DIR/data/accounts.json" ]; then
  cat > "$DIR/data/accounts.json" <<'JSON'
[
  {
    "email": "d2@gmail.com",
    "password": "CHANGE_ME",
    "office": 0,
    "photoDir": "/opt/vdcd/data/photo.jpg",
    "checkinFrom": "07:30",
    "checkinTo": "08:30",
    "checkoutFrom": "17:00",
    "checkoutTo": "18:00",
    "auto": false,
    "proxy": ""
  }
]
JSON
  echo "  -> Đã tạo $DIR/data/accounts.json (mẫu) — SỬA email/password/photoDir trước khi chạy!"
fi
echo "  -> Đặt ảnh xác thực vào: $DIR/data/photo.jpg (hoặc photoDir trỏ tới thư mục ảnh)"

echo "== 4. Đặt timezone VN =="
sudo timedatectl set-timezone Asia/Ho_Chi_Minh || true

echo "== 5. Đăng ký cron (T2-T6, 07:55 check-in, 17:30 check-out, random trễ 0-5 phút) =="
CRON_FILE=$(mktemp)
crontab -l 2>/dev/null | grep -v "VDCD_DATA_DIR\|server/run.py" > "$CRON_FILE" || true
cat >> "$CRON_FILE" <<EOF
VDCD_DATA_DIR=$DIR/data
55 7 * * 1-5 sleep \$((RANDOM % 300)); python3 $DIR/server/run.py checkin >> $DIR/data/cron.log 2>&1
30 17 * * 1-5 sleep \$((RANDOM % 300)); python3 $DIR/server/run.py checkout >> $DIR/data/cron.log 2>&1
EOF
crontab "$CRON_FILE"
rm -f "$CRON_FILE"
echo "  -> crontab hiện tại:"
crontab -l | sed 's/^/     /'

echo "== 6. Chạy thử status =="
VDCD_DATA_DIR="$DIR/data" python3 "$DIR/server/run.py" status || true

echo ""
echo "XONG. Logs: $DIR/data/logs/server-YYYYMMDD.log · cron log: $DIR/data/cron.log"
echo "Sửa tài khoản: nano $DIR/data/accounts.json"
