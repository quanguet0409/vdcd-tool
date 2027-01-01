import calendar
# -*- coding: utf-8 -*-
"""MyVDCD backend core — API, accounts, attendance, batch.
Ported 1:1 from vdcd_tool.py business logic (same endpoints, payloads, schema).
Only additions: per-account auto time windows (checkinFrom/To, checkoutFrom/To, auto)
which are optional extra keys in accounts.json (old schema still loads fine)."""

import json
import mimetypes
import ssl
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timedelta

BASE = "https://hris.vdcd.vn/api/v1"

if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.environ.get("VDCD_DATA_DIR") or os.path.join(APP_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)
CONFIG_FILE = os.path.join(DATA_DIR, "config.json")
ACCOUNTS_FILE = os.path.join(DATA_DIR, "accounts.json")
TOKENS_FILE = os.path.join(DATA_DIR, "tokens.json")
STATE_FILE = os.path.join(DATA_DIR, "state.json")

ATTENDANCE_TYPE_OFFICE = 1
ATTENDANCE_TYPE_ONLINE = 5
ATTENDANCE_TYPE_NAMES = {1: "Văn phòng", 5: "Online"}
APPROVAL_LABELS = {1: "Chờ duyệt", 2: "Đã duyệt", 3: "Từ chối", 4: "Cần bổ sung"}
LEAVE_TYPE_ONLINE = 3        # LeaveRequest.leaveType: 1 Nghỉ phép · 2 Công tác · 3 Làm online
LEAVE_STATUS_PENDING = 1     # 1 Pending · 2 Approved · 3 Rejected
LEAVE_STATUS_APPROVED = 2


def approval_info(exp):
    """Trạng thái duyệt của record chấm công (từ explanation nếu có).
    ExplanationStatusEnum: 1 Pending · 2 Approved · 3 Rejected · 4 NeedMoreInfo."""
    if not exp:
        return {"has": False, "status": None, "label": "Chưa có giải trình",
                "by": None, "on": None, "reason": None, "text": "Chưa có giải trình"}
    st = exp.get("status")
    label = APPROVAL_LABELS.get(st, f"Mã {st}")
    by = exp.get("processedByUserName")
    on = exp.get("processedOnDate")
    reason = exp.get("rejectReason") or exp.get("needMoreInfoReason") or None
    text = label
    if by:
        text += f" — {by}"
    if on and len(str(on)) >= 10:
        text += f" ({str(on)[8:10]}/{str(on)[5:7]})"
    if reason:
        text += f" · {reason}"
    return {"has": True, "status": st, "label": label, "by": by, "on": on,
            "reason": reason, "text": text}


PHOTO_EXTS = (".jpg", ".jpeg", ".png", ".webp")
CUSTOM_OFFICE_NAME = "Vị trí tùy chọn (bản đồ)"

OFFICES = [
    ("Cơ sở Nguyễn Lương Bằng", 21.013375010153734, 105.82786421140521),
    ("Cienco 8", 21.012997952854295, 105.82793706672553),
]

DEFAULT_ACCOUNT = {
    "email": "", "password": "", "office": 0, "photoDir": "",
    "checkinFrom": "07:30", "checkinTo": "07:59",
    "checkoutFrom": "18:00", "checkoutTo": "19:00",
    "days": "1,2,3,4,5,6",     # 1=T2 ... 7=CN (ISO weekday)
    "auto": False,
    "proxy": "",
    "cloud": False,            # True = đẩy lên GitHub Actions khi đồng bộ cloud
    "onlineIfApproved": False, # True = có đơn 'Làm online' ĐÃ DUYỆT hôm nay → check-in Online, ngược lại Văn phòng
}


# ───────────────────────── config / state ─────────────────────────

def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def load_config():
    cfg = {"custom_lat": None, "custom_lon": None, "fontScale": 1.0, "animations": True}
    cfg.update(load_json(CONFIG_FILE, {}))
    return cfg


def save_config(cfg):
    save_json(CONFIG_FILE, cfg)


def get_offices():
    """OFFICES + custom map location if saved. Returns list of [name, lat, lon]."""
    cfg = load_config()
    offs = [list(o) for o in OFFICES]
    lat, lon = cfg.get("custom_lat"), cfg.get("custom_lon")
    if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
        offs.append([CUSTOM_OFFICE_NAME, float(lat), float(lon)])
    return offs


def load_accounts():
    """Load accounts.json (schema preserved). Missing optional keys get defaults."""
    raw = load_json(ACCOUNTS_FILE, None)
    if raw is None:
        # first run: migrate single-account config if present
        cfg = load_config()
        if cfg.get("email"):
            raw = [{"email": cfg["email"], "password": cfg.get("password", ""),
                    "office": cfg.get("office", 0), "photoDir": cfg.get("photo", "")}]
        else:
            raw = []
    out = []
    for a in raw:
        acc = dict(DEFAULT_ACCOUNT)
        acc.update(a)
        out.append(acc)
    return out


def save_accounts(accounts):
    save_json(ACCOUNTS_FILE, accounts)


def account_public(acc):
    return {k: acc.get(k) for k in ("email", "office", "photoDir",
                                    "checkinFrom", "checkinTo",
                                    "checkoutFrom", "checkoutTo", "auto", "cloud",
                                    "onlineIfApproved")}


# ───────────────────────── HTTP layer ─────────────────────────

_OPENER_CACHE = {}
_SSL_CACHE = {}


def _ssl_ctx(tls12=False):
    """SSL context; tls12=True giới hạn TLS 1.2 — tránh lỗi handshake timeout
    với OpenSSL 3.x (ClientHello post-quantum bị một số nginx cũ drop)."""
    key = bool(tls12)
    if key not in _SSL_CACHE:
        ctx = ssl.create_default_context()
        if tls12:
            ctx.maximum_version = ssl.TLSVersion.TLSv1_2
        _SSL_CACHE[key] = ctx
    return _SSL_CACHE[key]


def _is_handshake_timeout(e):
    s = str(e).lower()
    return "handshake operation timed out" in s or "handshake timeout" in s


def _is_timeout(e):
    return "timed out" in str(e).lower()


def _opener(proxy, tls12=False):
    """Return an opener routing through proxy (http/https/socks). None = direct."""
    proxy = (proxy or "").strip()
    if not proxy:
        return None
    if proxy.lower().startswith("socks"):
        # socks cần requests + PySocks; xử lý ở nhánh riêng trong http()
        return None
    key = (proxy, bool(tls12))
    if key in _OPENER_CACHE:
        return _OPENER_CACHE[key]
    handler = urllib.request.ProxyHandler({"http": proxy, "https": proxy})
    https = urllib.request.HTTPSHandler(context=_ssl_ctx(tls12))
    op = urllib.request.build_opener(handler, https)
    _OPENER_CACHE[key] = op
    return op


def _http_socks(url, method, headers, data, proxy):
    """SOCKS proxy qua requests + PySocks (nếu có cài)."""
    try:
        import requests
    except Exception:
        raise RuntimeError("SOCKS proxy cần cài gói 'requests' + 'pysocks'")
    proxies = {"http": proxy, "https": proxy}
    try:
        r = requests.request(method, url, headers=headers, data=data, proxies=proxies, timeout=30)
    except Exception as e:
        raise RuntimeError(f"Không kết nối được proxy {proxy}: {e}") from None
    if r.status_code >= 400:
        try:
            payload = r.json()
        except Exception:
            payload = {"message": r.text[:300]}
        raise RuntimeError(payload.get("message") or f"HTTP {r.status_code}")
    return r.text


def http(path, method="GET", body=None, token=None, raw=None, content_type=None, proxy=None):
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = None
    if raw is not None:
        data = raw
        if content_type:
            headers["Content-Type"] = content_type
    elif body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    elif method == "POST":
        data = b"{}"
        headers["Content-Type"] = "application/json"
    proxy = (proxy or "").strip()

    if proxy.lower().startswith("socks"):
        text = _http_socks(BASE + path, method, headers, data, proxy)
        return json.loads(text) if text else {}

    req = urllib.request.Request(BASE + path, method=method, data=data, headers=headers)
    text = ""
    last_err = None
    for nettry in range(3):          # retry khi timeout (mạng chập chờn / bị tarpit)
        ok_done = False
        for attempt, tls12 in enumerate((True, False)):
            op = _opener(proxy, tls12=tls12)
            try:
                if op is not None:
                    with op.open(req, timeout=30) as r:
                        text = r.read().decode("utf-8", "ignore")
                else:
                    with urllib.request.urlopen(req, timeout=30, context=_ssl_ctx(tls12)) as r:
                        text = r.read().decode("utf-8", "ignore")
                ok_done = True
                last_err = None
                break
            except urllib.error.HTTPError as e:
                text = e.read().decode("utf-8", "ignore")
                try:
                    payload = json.loads(text)
                except ValueError:
                    payload = {"message": text[:300]}
                raise RuntimeError(payload.get("message") or f"HTTP {e.code}") from None
            except Exception as e:
                last_err = e
                if attempt == 0 and _is_handshake_timeout(e):
                    continue
                if proxy and ("proxy" in str(e).lower() or "refused" in str(e).lower()):
                    raise RuntimeError(f"Không kết nối được proxy {proxy}: {e}") from None
                break
        if ok_done:
            break
        if nettry < 2 and last_err is not None and _is_timeout(last_err):
            time.sleep(1.5)
            continue
        raise last_err
    return json.loads(text) if text else {}


def api_login(email, password, proxy=None):
    res = http("/authentication/jwt/login", method="POST", body={
        "email": (email or "").lower(), "password": password, "rememberMe": True}, proxy=proxy)
    data = res.get("data") or {}
    if not data.get("tokenString"):
        raise RuntimeError(res.get("message") or "Đăng nhập thất bại")
    cache = {"token": data["tokenString"], "userId": data["userId"],
             "expiresAt": data.get("expiresAt")}
    tokens = load_json(TOKENS_FILE, {})
    tokens[(email or "").lower()] = cache
    save_json(TOKENS_FILE, tokens)
    return cache


def get_token(email, password, proxy=None):
    tokens = load_json(TOKENS_FILE, {})
    cache = tokens.get((email or "").lower())
    if cache:
        try:
            exp = datetime.fromisoformat(cache["expiresAt"])
            if exp > datetime.now(exp.tzinfo) - timedelta(hours=1):
                return cache
        except Exception:
            pass
    return api_login(email, password, proxy=proxy)


def upload_photo(token, photo, proxy=None):
    if not photo or not os.path.exists(photo):
        raise RuntimeError(f"Không tìm thấy ảnh: {photo}")
    mime = mimetypes.guess_type(photo)[0] or "image/jpeg"
    boundary = uuid.uuid4().hex
    with open(photo, "rb") as f:
        img = f.read()
    raw = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "
           f"filename=\"{os.path.basename(photo)}\"\r\nContent-Type: {mime}\r\n\r\n"
           ).encode() + img + f"\r\n--{boundary}--\r\n".encode()
    res = http("/upload/blob/attach", method="POST", raw=raw, token=token,
               content_type="multipart/form-data; boundary=" + boundary, proxy=proxy)
    att_id = (res.get("data") or {}).get("id")
    if not att_id:
        raise RuntimeError("Upload ảnh thất bại: " + str(res.get("message")))
    return att_id


# ───────────────────── photo shuffle ─────────────────────

def pick_photo(email, photo_dir):
    """Random photo in folder, not repeating the last one (1 photo -> that photo).
    photo_dir may also be a direct file path."""
    if photo_dir and os.path.isfile(photo_dir):
        return photo_dir
    if not photo_dir or not os.path.isdir(photo_dir):
        raise RuntimeError(f"Không tìm thấy thư mục ảnh: {photo_dir}")
    photos = [os.path.join(photo_dir, f) for f in sorted(os.listdir(photo_dir))
              if f.lower().endswith(PHOTO_EXTS)]
    if not photos:
        raise RuntimeError(f"Thư mục không có ảnh nào: {photo_dir}")
    if len(photos) == 1:
        return photos[0]
    import random
    state = load_json(STATE_FILE, {})
    last = (state.get("lastPhoto") or {}).get(email)
    candidates = [p for p in photos if p != last] or photos
    chosen = random.choice(candidates)
    state.setdefault("lastPhoto", {})[email] = chosen
    save_json(STATE_FILE, state)
    return chosen


def list_photos(photo_dir):
    if photo_dir and os.path.isfile(photo_dir):
        return [photo_dir]
    if photo_dir and os.path.isdir(photo_dir):
        return [os.path.join(photo_dir, f) for f in sorted(os.listdir(photo_dir))
                if f.lower().endswith(PHOTO_EXTS)]
    return []


# ───────────────────── attendance ops ─────────────────────

def today_status(email, password, proxy=None):
    """Read today's attendance for the account (login + attendance-today)."""
    cache = get_token(email, password, proxy=proxy)
    res = http(f"/attendances/{cache['userId']}/attendance-today", token=cache["token"], proxy=proxy)
    rows = res.get("data") or []
    row = rows[0] if isinstance(rows, list) and rows else (rows if isinstance(rows, dict) else None)
    out = {"checkedIn": False, "checkedOut": False, "checkinAt": None,
           "checkoutAt": None, "isLate": False, "officeName": None,
           "attendanceType": None, "typeName": None,
           "approval": approval_info(None), "approvalText": "Chưa có giải trình",
           "text": "Chưa chấm công"}
    if row:
        out["checkedIn"] = bool(row.get("checkinAt"))
        out["checkedOut"] = bool(row.get("checkoutAt"))
        out["checkinAt"] = row.get("checkinAt")
        out["checkoutAt"] = row.get("checkoutAt")
        out["isLate"] = bool(row.get("isLate"))
        out["officeName"] = row.get("officeName")
        out["attendanceType"] = row.get("attendanceType")
        out["typeName"] = ATTENDANCE_TYPE_NAMES.get(row.get("attendanceType"))
        ap = approval_info(row.get("explanation"))
        out["approval"] = ap
        out["approvalText"] = ap["text"]
        if out["checkedIn"] and out["checkedOut"]:
            out["text"] = f"Đã check-in {out['checkinAt'][11:16]} · check-out {out['checkoutAt'][11:16]}"
        elif out["checkedIn"]:
            out["text"] = f"Đã check-in {out['checkinAt'][11:16]}" + (" (muộn)" if out["isLate"] else "")
        elif out["checkedOut"]:
            out["text"] = "Đã check-out"
    return out


def do_checkin(email, password, lat, lon, photo, proxy=None, attendance_type=ATTENDANCE_TYPE_OFFICE):
    """Returns (ok, already, message). 'already' when server says đã chấm công.
    attendance_type: 1 = Văn phòng, 5 = Online (cùng endpoint /attendances/checkin)."""
    attendance_type = int(attendance_type or ATTENDANCE_TYPE_OFFICE)
    cache = get_token(email, password, proxy=proxy)
    att_id = upload_photo(cache["token"], photo, proxy=proxy)
    payload = {"attendanceType": attendance_type,
               "location": {"latitude": lat, "longitude": lon, "radius": 10000},
               "checkinImageAttachmentIds": [att_id]}
    if attendance_type == ATTENDANCE_TYPE_ONLINE:
        payload["tasks"] = []  # web gửi tasks (có thể rỗng) khi chấm công online
    try:
        res = http("/attendances/checkin", method="POST", body=payload, token=cache["token"], proxy=proxy)
        return True, False, res.get("message") or "Check-in thành công"
    except RuntimeError as e:
        msg = str(e)
        if "đã chấm công" in msg.lower():
            return True, True, msg
        return False, False, msg


def do_checkout(email, password, proxy=None, attendance_type=ATTENDANCE_TYPE_OFFICE):
    cache = get_token(email, password, proxy=proxy)
    try:
        res = http("/attendances/checkout", method="POST",
                   body={"attendanceType": int(attendance_type or ATTENDANCE_TYPE_OFFICE)},
                   token=cache["token"], proxy=proxy)
        return True, False, res.get("message") or "Check-out thành công"
    except RuntimeError as e:
        msg = str(e)
        # "Phiếu chấm công đã checkout" = hôm nay đã checkout rồi -> coi như xong, không phải lỗi
        if "đã checkout" in msg.lower():
            return True, True, msg
        return False, False, msg


# ───────────────────── time windows / auto ─────────────────────

WORKING_TYPE_WORKDAY = 1


def work_month_info(email, password, proxy=None, now=None):
    """CHỈ ĐỌC: thông tin công tháng này — ngày công, đi muộn, phép, số ngày làm còn lại, ngày online đã dùng."""
    now = now or datetime.now()
    cache = get_token(email, password, proxy=proxy)
    tok, uid = cache["token"], cache["userId"]
    out = {"monthLabel": f"{now.month:02d}/{now.year}", "workingDaysWorked": None, "onTimeDays": None,
           "lateDays": None, "leaveDays": None, "workingDaysTotal": None, "workingDaysLeft": None,
           "onlineDaysUsed": None}
    try:
        last = calendar.monthrange(now.year, now.month)[1]
        res = http(f"/timesheets/my-summary?fromDate={now.year}-{now.month:02d}-01"
                   f"&toDate={now.year}-{now.month:02d}-{last:02d}T23:59:59", token=tok, proxy=proxy)
        d = res.get("data") or {}
        out["workingDaysWorked"] = d.get("workingDays")
        out["onTimeDays"] = d.get("onTimeDays")
        out["lateDays"] = d.get("lateDays")
        out["leaveDays"] = d.get("leaveDays")
    except Exception as e:
        out["summaryError"] = str(e)[:140]
    try:
        days = http("/working-date", token=tok, proxy=proxy).get("data") or []
        wd = [d for d in days
              if int(d.get("month") or 0) == now.month and int(d.get("year") or 0) == now.year
              and int(d.get("type") or 0) == WORKING_TYPE_WORKDAY]
        out["workingDaysTotal"] = len(wd)
        out["workingDaysLeft"] = sum(1 for d in wd if int(d.get("day") or 0) > now.day)
    except Exception as e:
        out["workdayError"] = str(e)[:140]
    try:
        rows = (http(f"/attendances?userId={uid}&size=100", token=tok, proxy=proxy).get("data") or {}).get("content") or []
        prefix = f"{now.year}-{now.month:02d}"
        dates = {(r.get("checkinAt") or "")[:10] for r in rows
                 if r.get("attendanceType") == ATTENDANCE_TYPE_ONLINE and (r.get("checkinAt") or "").startswith(prefix)}
        out["onlineDaysUsed"] = len([x for x in dates if x])
    except Exception as e:
        out["onlineError"] = str(e)[:140]
    return out


def hm_to_min(s):
    try:
        h, m = str(s).strip().split(":")
        return int(h) * 60 + int(m)
    except Exception:
        return None


def parse_days(days):
    """'1,2,3,4,5,6' -> set {1..6}; rỗng = mọi ngày."""
    out = set()
    for part in str(days or "").replace(" ", "").split(","):
        if part.isdigit():
            n = int(part)
            if 1 <= n <= 7:
                out.add(n)
    return out


def day_ok(days, now=None):
    now = now or datetime.now()
    ds = parse_days(days)
    return (not ds) or (now.isoweekday() in ds)


def due_window(acc, mode, now=None):
    """Account có đến giờ chấm không: đúng ngày trong tuần + đúng khung giờ."""
    now = now or datetime.now()
    if not day_ok(acc.get("days", "1,2,3,4,5,6"), now):
        return False
    frm, to = (("checkinFrom", "checkinTo") if mode == "checkin"
               else ("checkoutFrom", "checkoutTo"))
    return in_window(now.strftime("%H:%M"), acc.get(frm), acc.get(to))


def next_window_time(acc, mode, now=None):
    """Thời điểm bắt đầu khung auto kế tiếp (datetime) cho account/mode."""
    now = now or datetime.now()
    frm = acc.get("checkinFrom" if mode == "checkin" else "checkoutFrom") or "00:00"
    m = hm_to_min(frm)
    if m is None:
        return None
    for add_days in range(0, 9):
        d = now + timedelta(days=add_days)
        if not day_ok(acc.get("days", "1,2,3,4,5,6"), d):
            continue
        cand = d.replace(hour=m // 60, minute=m % 60, second=0, microsecond=0)
        if cand <= now:
            continue
        return cand
    return None


def in_window(now_hm, start_hm, end_hm):
    """True if now within [start,end]; supports overnight window (start>end)."""
    n, a, b = hm_to_min(now_hm), hm_to_min(start_hm), hm_to_min(end_hm)
    if n is None or a is None or b is None:
        return False
    if a <= b:
        return a <= n <= b
    return n >= a or n <= b


def auto_done_flags():
    st = load_json(STATE_FILE, {})
    return st.setdefault("autoDone", {})


def mark_auto_done(email, kind):
    st = load_json(STATE_FILE, {})
    done = st.setdefault("autoDone", {})
    day = datetime.now().strftime("%Y-%m-%d")
    entry = done.get(email) or {}
    if entry.get("date") != day:
        entry = {"date": day}
    entry[kind] = True
    done[email] = entry
    save_json(STATE_FILE, st)


def auto_pending(acc, offices, now=None):
    """Which auto actions are due for this account right now (day + window + not done today).
    Returns list of 'checkin' / 'checkout'."""
    if not acc.get("auto"):
        return []
    now = now or datetime.now()
    day = now.strftime("%Y-%m-%d")
    done = auto_done_flags().get(acc["email"]) or {}
    done_today = (done.get("date") == day)
    due = []
    for mode in ("checkin", "checkout"):
        if due_window(acc, mode, now) and not (done_today and done.get(mode)):
            due.append(mode)
    return due


def account_office(acc, offices):
    idx = acc.get("office", 0)
    if isinstance(idx, int) and 0 <= idx < len(offices):
        return offices[idx]
    return offices[0]


def checkin_account(acc, offices):
    """Full checkin for one account dict.
    Returns (ok, already, msg, photo_name, note) — note = lý do chọn loại chấm công
    (vd 'đơn làm online đã duyệt' / 'cố định')."""
    office = account_office(acc, offices)
    photo = pick_photo(acc["email"], acc.get("photoDir", ""))
    proxy = acc.get("proxy", "")
    atype, note = resolve_checkin_type(acc)
    ok, already, msg = do_checkin(acc["email"], acc["password"], office[1], office[2], photo, proxy=proxy,
                                  attendance_type=atype)
    return ok, already, msg, os.path.basename(photo), note


def my_leave_requests(email, password, proxy=None, size=500, max_pages=5):
    """CHỈ ĐỌC: đơn (nghỉ phép/công tác/làm online) của chính tài khoản.
    API /leave-requests trả về danh sách toàn công ty → lọc client-side theo userId."""
    cache = get_token(email, password, proxy=proxy)
    tok, uid = cache["token"], cache["userId"]
    out, page = [], 1
    while page <= max_pages:
        res = http(f"/leave-requests?size={size}&page={page}", token=tok, proxy=proxy)
        d = res.get("data") or {}
        rows = d.get("content") or []
        out.extend(r for r in rows if r.get("userId") == uid)
        if not rows or page >= int(d.get("totalPages") or 1):
            break
        page += 1
    return out


def online_leave_today(email, password, proxy=None, now=None):
    """Đơn 'Làm online' (leaveType=3) phủ hôm nay của tài khoản, kèm trạng thái duyệt.
    Trả dict: {approved: bool, pending: bool, text: str, approver?, error?}."""
    now = now or datetime.now()
    day = now.strftime("%Y-%m-%d")
    try:
        rows = my_leave_requests(email, password, proxy=proxy)
    except Exception as e:
        return {"approved": False, "pending": False, "error": True,
                "text": f"lỗi đọc đơn: {str(e)[:90]}"}
    pending = False
    for r in rows:
        try:
            if int(r.get("leaveType") or 0) != LEAVE_TYPE_ONLINE:
                continue
        except Exception:
            continue
        sd = str(r.get("startDate") or "")[:10]
        ed = str(r.get("endDate") or "")[:10] or sd
        if not (sd and sd <= day <= ed):
            continue
        st = int(r.get("status") or 0)
        if st == LEAVE_STATUS_APPROVED:
            by = r.get("processedUserName") or ""
            return {"approved": True, "pending": False, "approver": by or None,
                    "text": "đơn làm online ĐÃ DUYỆT" + (f" ({by})" if by else "")}
        if st == LEAVE_STATUS_PENDING:
            pending = True
    if pending:
        return {"approved": False, "pending": True, "text": "đơn làm online đang CHỜ duyệt"}
    return {"approved": False, "pending": False, "text": "không có đơn làm online đã duyệt"}


def online_leave_approved(email, password, proxy=None, now=None):
    """Hôm nay có đơn 'Làm online' (leaveType=3) ĐÃ DUYỆT (status=2) không? → (bool, note)."""
    r = online_leave_today(email, password, proxy=proxy, now=now)
    return bool(r.get("approved")), r.get("text", "")


def resolve_checkin_type(acc, now=None):
    """Loại chấm công dùng khi check-in → (attendanceType, note).
    - onlineIfApproved=True: hôm nay có đơn 'Làm online' ĐÃ DUYỆT → Online (5); ngược lại Văn phòng (1).
    - onlineIfApproved=False: giữ attendanceType cố định của tài khoản (1 hoặc 5)."""
    atype = int(acc.get("attendanceType", ATTENDANCE_TYPE_OFFICE) or 1)
    if not acc.get("onlineIfApproved"):
        return atype, "cố định"
    ok, why = online_leave_approved(acc["email"], acc["password"],
                                    proxy=acc.get("proxy", ""), now=now)
    if ok:
        return ATTENDANCE_TYPE_ONLINE, why
    return ATTENDANCE_TYPE_OFFICE, why


def checkout_account(acc):
    atype = int(acc.get("attendanceType", ATTENDANCE_TYPE_OFFICE) or 1)
    try:
        st = today_status(acc["email"], acc["password"], proxy=acc.get("proxy", ""))
        if st.get("attendanceType"):
            atype = int(st["attendanceType"])
    except Exception:
        pass
    return do_checkout(acc["email"], acc["password"], proxy=acc.get("proxy", ""), attendance_type=atype)


# ───────────────────── GitHub Actions (cloud auto, free) ─────────────────────

GITHUB_API = "https://api.github.com"


def gh_request(method, path, token, body=None, timeout=30):
    """Call GitHub REST API. path relative to https://api.github.com (bắt đầu bằng /)."""
    url = path if path.startswith("http") else GITHUB_API + path
    headers = {"Accept": "application/vnd.github+json",
               "Authorization": "Bearer " + (token or "").strip(),
               "X-GitHub-Api-Version": "2022-11-28",
               "User-Agent": "MyVDCD-AutoAttendance"}
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, method=method, data=data, headers=headers)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read().decode("utf-8", "ignore")
                return r.status, (json.loads(raw) if raw else {})
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", "ignore")
            try:
                payload = json.loads(raw)
                msg = payload.get("message") or raw[:200]
            except ValueError:
                msg = raw[:200] or f"HTTP {e.code}"
            raise RuntimeError(f"GitHub {e.code}: {msg}") from None
        except Exception as e:
            err = str(e).lower()
            transient = any(k in err for k in ("timed out", "timeout", "connection", "reset",
                                               "aborted", "10053", "10054", "eof", "ssl"))
            if attempt < 2 and transient:
                time.sleep(2)
                continue
            raise RuntimeError(f"Không kết nối được GitHub: {e}") from None


def gh_dispatch(token, repo, workflow, ref="main", inputs=None):
    """Kích hoạt workflow_dispatch. Trả về thời điểm dispatch (UTC) để poll run mới.
    inputs: dict (vd {"force": "1"} cho nút AUTO trong app — bỏ qua khung giờ/ngày)."""
    body = {"ref": ref}
    if inputs:
        body["inputs"] = inputs
    st, _ = gh_request("POST", f"/repos/{repo}/actions/workflows/{workflow}/dispatches",
                       token, body)
    return st


def gh_latest_run(token, repo, workflow):
    st, data = gh_request("GET", f"/repos/{repo}/actions/workflows/{workflow}/runs?per_page=1", token)
    runs = (data or {}).get("workflow_runs") or []
    return runs[0] if runs else None


def gh_run(token, repo, run_id):
    st, data = gh_request("GET", f"/repos/{repo}/actions/runs/{run_id}", token)
    return data


def gh_run_jobs(token, repo, run_id):
    st, data = gh_request("GET", f"/repos/{repo}/actions/runs/{run_id}/jobs", token)
    return (data or {}).get("jobs") or []


def gh_active_runs(token, repo):
    """Các workflow run đang chạy / đang xếp hàng (dedupe by id)."""
    out = {}
    for status in ("in_progress", "queued", "waiting", "requested", "pending"):
        try:
            st, data = gh_request("GET", f"/repos/{repo}/actions/runs?status={status}&per_page=50", token)
            for r in (data or {}).get("workflow_runs") or []:
                out[r.get("id")] = r
        except Exception:
            continue
    return list(out.values())


def gh_run_logs(token, repo, run_id):
    """Tải log của run (zip) và trả về text gộp các file .txt."""
    import io
    import zipfile
    url = f"{GITHUB_API}/repos/{repo}/actions/runs/{run_id}/logs"
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": "Bearer " + (token or "").strip(),
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "MyVDCD-AutoAttendance"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"GitHub {e.code}: {e.read().decode('utf-8', 'ignore')[:200]}") from None
    except Exception as e:
        raise RuntimeError(f"Không tải được log GitHub: {e}") from None
    try:
        z = zipfile.ZipFile(io.BytesIO(raw))
        seen = set()
        parts = []
        for n in z.namelist():
            if not n.endswith(".txt"):
                continue
            for line in z.read(n).decode("utf-8", "ignore").splitlines():
                if line not in seen:          # log tổng hợp (0_*.txt) trùng với log từng step
                    seen.add(line)
                    parts.append(line)
        return "\n".join(parts)
    except Exception:
        return raw.decode("utf-8", "ignore")


# ───────────────────── Telegram notify ─────────────────────

def tg_send(token, chat_id, text, timeout=15):
    """Gửi tin nhắn Telegram (nếu có token+chat). Trả về True nếu ok."""
    token = (token or "").strip()
    chat_id = str(chat_id or "").strip()
    if not token or not chat_id:
        return False
    body = json.dumps({"chat_id": chat_id, "text": text[:3900],
                       "disable_web_page_preview": True}).encode("utf-8")
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage",
                                 method="POST", data=body,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


# ───────────────────── quên checkout hôm qua ─────────────────────

def yesterday_open_records(email, password, proxy=None):
    """Tên ngày (dd/mm) của các record hôm qua chưa checkout (nếu có)."""
    try:
        cache = get_token(email, password, proxy=proxy)
        res = http(f"/attendances?userId={cache['userId']}", token=cache["token"], proxy=proxy)
        rows = ((res.get("data") or {}).get("content")) or []
    except Exception:
        return []
    y = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    out = []
    for r in rows:
        ci = (r.get("checkinAt") or "")[:10]
        if ci == y and not r.get("checkoutAt"):
            out.append(y)
            break
    return out
