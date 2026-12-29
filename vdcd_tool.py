#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
═══════════════════════════════════════════════════════════════
 MyVDCD Auto Check-in / Check-out Tool (GUI + CLI)
═══════════════════════════════════════════════════════════════

GUI   : python vdcd_tool.py            -> mo cua so
CLI   : python vdcd_tool.py status     -> xem trang thai
        python vdcd_tool.py checkin
        python vdcd_tool.py checkout

Chỉ dùng thư viện chuẩn (tkinter + urllib), không cần pip install gì.
"""

import json
import mimetypes
import os
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime

BASE = "https://hris.vdcd.vn/api/v1"
# Console Windows mac dinh cp1252 -> tieng Viet crash. Ep UTF-8.
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")
if getattr(sys, "frozen", False):
    # exe build: luu config/state canh chieu file .exe
    DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(DIR, "config.json")
TOKEN_FILE = os.path.join(DIR, "token.json")
ATTENDANCE_TYPE_OFFICE = 1

OFFICES = [
    ("Cơ sở Nguyễn Lương Bằng", 21.013375010153734, 105.82786421140521),
    ("Cienco 8", 21.012997952854295, 105.82793706672553),
]
CUSTOM_OFFICE_NAME = "Vị trí tùy chọn (bản đồ)"


# ─────────────────────────── CONFIG ───────────────────────────

def load_config():
    cfg = {"email": "", "password": "", "office": 0, "photo": os.path.join(DIR, "anhithe.jpg")}
    if os.path.exists(CONFIG_FILE):
        try:
            cfg.update(json.load(open(CONFIG_FILE, encoding="utf-8")))
        except Exception:
            pass
    return cfg


def save_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=1)


def get_offices():
    """OFFICES + vị trí tùy chọn đã lưu từ bản đồ (custom_lat/custom_lon trong config)."""
    cfg = load_config()
    offs = list(OFFICES)
    lat, lon = cfg.get("custom_lat"), cfg.get("custom_lon")
    if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
        offs.append((CUSTOM_OFFICE_NAME, float(lat), float(lon)))
    return offs


# ─────────────────────────── HTTP ───────────────────────────

def http(path, method="GET", body=None, token=None, raw=None, content_type=None):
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
    req = urllib.request.Request(BASE + path, method=method, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            text = r.read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        text = e.read().decode("utf-8", "ignore")
        try:
            payload = json.loads(text)
        except ValueError:
            payload = {"message": text[:300]}
        raise RuntimeError(f"HTTP {e.code}: {payload.get('message', '')}") from None
    return json.loads(text) if text else {}


def api_login(email, password):
    res = http("/authentication/jwt/login", method="POST", body={
        "email": (email or "").lower(), "password": password, "rememberMe": True})
    data = res.get("data") or {}
    if not data.get("tokenString"):
        raise RuntimeError(res.get("message") or "Đăng nhập thất bại")
    cache = {"token": data["tokenString"], "userId": data["userId"],
             "expiresAt": data.get("expiresAt")}
    with open(TOKEN_FILE, "w", encoding="utf-8") as f:
        json.dump(cache, f)
    return cache


def get_token(email, password):
    if os.path.exists(TOKEN_FILE):
        try:
            from datetime import timedelta
            cache = json.load(open(TOKEN_FILE, encoding="utf-8"))
            exp = datetime.fromisoformat(cache["expiresAt"])
            if exp > datetime.now(exp.tzinfo) - timedelta(hours=1):
                return cache
        except Exception:
            pass
    return api_login(email, password)


def upload_photo(token, photo):
    if not os.path.exists(photo):
        raise RuntimeError(f"Không tìm thấy ảnh: {photo}\nHãy chọn ảnh thẻ trong phần cài đặt.")
    mime = mimetypes.guess_type(photo)[0] or "image/jpeg"
    boundary = uuid.uuid4().hex
    with open(photo, "rb") as f:
        img = f.read()
    raw = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "
           f"filename=\"{os.path.basename(photo)}\"\r\nContent-Type: {mime}\r\n\r\n"
           ).encode() + img + f"\r\n--{boundary}--\r\n".encode()
    res = http("/upload/blob/attach", method="POST", raw=raw, token=token,
               content_type="multipart/form-data; boundary=" + boundary)
    att_id = (res.get("data") or {}).get("id")
    if not att_id:
        raise RuntimeError("Upload ảnh thất bại: " + str(res.get("message")))
    return att_id


# ────────────────────── NGHIỆP VỤ CHẤM CÔNG ──────────────────────

def do_checkin(email, password, lat, lon, photo):
    token = get_token(email, password)["token"]
    att_id = upload_photo(token, photo)
    payload = {
        "attendanceType": ATTENDANCE_TYPE_OFFICE,
        "location": {"latitude": lat, "longitude": lon, "radius": 10000},
        "checkinImageAttachmentIds": [att_id],
    }
    res = http("/attendances/checkin", method="POST", body=payload, token=token)
    return res.get("message") or "Check-in thành công"


def do_checkout(email, password):
    token = get_token(email, password)["token"]
    res = http("/attendances/checkout", method="POST",
               body={"attendanceType": ATTENDANCE_TYPE_OFFICE}, token=token)
    return res.get("message") or "Check-out thành công"


def do_status(email, password):
    cache = get_token(email, password)
    res = http(f"/attendances/{cache['userId']}/attendance-today", token=cache["token"])
    rows = res.get("data") or []
    if not rows:
        return "Hôm nay: CHUA có dữ liệu chấm công."
    lines = []
    for r in (rows if isinstance(rows, list) else [rows]):
        lines.append("─" * 42)
        for k in ("attendanceType", "checkinAt", "checkoutAt"):
            if k in r:
                lines.append(f"  {k:14}: {r[k]}")
    return "\n".join(lines)


# ────────────────────── BATCH (NHIỀU TÀI KHOẢN) ──────────────────────

ACCOUNTS_FILE = os.path.join(DIR, "accounts.json")
STATE_FILE = os.path.join(DIR, "state.json")

PHOTO_EXTS = (".jpg", ".jpeg", ".png", ".webp")

ACCOUNTS_EXAMPLE = [
    {
        "email": "user1@gmail.com",
        "password": "matkhau1",
        "office": 0,
        "photoDir": os.path.join(DIR, "anh", "user1"),
    },
    {
        "email": "user2@gmail.com",
        "password": "matkhau2",
        "office": 1,
        "photoDir": os.path.join(DIR, "anh", "user2"),
    },
]


def load_accounts():
    if not os.path.exists(ACCOUNTS_FILE):
        with open(ACCOUNTS_FILE, "w", encoding="utf-8") as f:
            json.dump(ACCOUNTS_EXAMPLE, f, ensure_ascii=False, indent=1)
        raise RuntimeError(
            f"Chưa có {ACCOUNTS_FILE} — tool vừa tạo file mẫu, điền tài khoản thật vào rồi chạy lại.")
    accounts = json.load(open(ACCOUNTS_FILE, encoding="utf-8"))
    if not isinstance(accounts, list) or not accounts:
        raise RuntimeError("accounts.json phải là mảng tài khoản.")
    return accounts


def load_state():
    if os.path.exists(STATE_FILE):
        try:
            return json.load(open(STATE_FILE, encoding="utf-8"))
        except Exception:
            pass
    return {}


def save_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)


def pick_photo(email, photo_dir):
    """Chọn ngẫu nhiên 1 ảnh trong thư mục, tránh lặp ảnh vừa dùng lần trước.
    Nếu thư mục chỉ có 1 ảnh thì dùng ảnh đó."""
    if os.path.isfile(photo_dir):
        return photo_dir
    if not os.path.isdir(photo_dir):
        raise RuntimeError(f"Không tìm thấy thư mục ảnh: {photo_dir}")
    photos = [os.path.join(photo_dir, f) for f in sorted(os.listdir(photo_dir))
              if f.lower().endswith(PHOTO_EXTS)]
    if not photos:
        raise RuntimeError(f"Thư mục không có ảnh nào: {photo_dir}")
    if len(photos) == 1:
        return photos[0]
    import random
    state = load_state()
    last = state.get(email)
    candidates = [p for p in photos if p != last] or photos
    chosen = random.choice(candidates)
    state[email] = chosen
    save_state(state)
    return chosen


def do_batch(mode="checkin"):
    """Chạy checkin/checkout cho mọi tài khoản trong accounts.json (song song).
    Trả về list (email, kết_hoặc_lỗi)."""
    from concurrent.futures import ThreadPoolExecutor
    accounts = load_accounts()
    results = []

    def run_one(acc):
        email = acc["email"]
        try:
            if mode == "checkin":
                lat, lon = OFFICES[acc.get("office", 0)][1:]
                photo = pick_photo(email, acc.get("photoDir") or acc.get("photo") or "")
                msg = do_checkin(email, acc["password"], lat, lon, photo)
                return email, f"✔ {msg} (ảnh: {os.path.basename(photo)})"
            elif mode == "checkout":
                return email, f"✔ {do_checkout(email, acc['password'])}"
            else:  # status
                return email, do_status(email, acc["password"])
        except Exception as e:
            return email, "✘ LỖI: " + str(e)

    with ThreadPoolExecutor(max_workers=min(8, len(accounts))) as ex:
        for email, msg in ex.map(run_one, accounts):
            results.append((email, msg))
    return results

def run_gui():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    # ─────────────── DESIGN SYSTEM ───────────────
    BG = "#0B1020"        # deep navy
    SURF = "#151D30"      # surface
    SURF2 = "#0F1626"     # input field
    ACCENT = "#4F8CFF"    # electric blue
    GREEN = "#10B981"
    RED = "#EF4444"
    AMBER = "#F59E0B"
    FG = "#E6EAF2"
    SUB = "#8A94A8"
    BORDER = "#232C42"

    F_TITLE = ("Segoe UI", 17, "bold")
    F_H = ("Segoe UI", 9, "bold")
    F_N = ("Segoe UI", 10)
    F_S = ("Segoe UI", 8)
    F_MONO = ("Consolas", 9)

    cfg = load_config()
    offices = get_offices()   # mutable: 2 cơ sở + vị trí tùy chọn (nếu đã lưu)

    root = tk.Tk()
    root.title("MyVDCD — Auto Attendance System")
    root.geometry("780x900")
    root.minsize(720, 780)
    root.configure(bg=BG)

    # ─────────────── UI helpers ───────────────
    def card(parent, **kw):
        return tk.Frame(parent, bg=SURF, padx=14, pady=10,
                        highlightbackground=BORDER, highlightthickness=1, **kw)

    def section(parent, title, subtitle=""):
        c = card(parent)
        c.pack(fill="x", pady=(8, 0))
        top = tk.Frame(c, bg=SURF)
        top.pack(fill="x")
        tk.Label(top, text=title, font=F_H, bg=SURF, fg=ACCENT).pack(side="left")
        if subtitle:
            tk.Label(top, text="  " + subtitle, font=F_S, bg=SURF, fg=SUB).pack(side="left")
        return c

    def entry(parent, show="", width=24):
        e = tk.Entry(parent, show=show, width=width, bg=SURF2, fg=FG,
                     insertbackground=ACCENT, relief="flat",
                     highlightthickness=1, highlightbackground=BORDER,
                     highlightcolor=ACCENT, font=F_N, disabledforeground=SUB)
        e.bind("<FocusIn>", lambda ev: ev.widget.configure(highlightcolor=ACCENT))
        e.bind("<FocusOut>", lambda ev: ev.widget.configure(highlightcolor=BORDER))
        return e

    def button(parent, text, bg, cmd, fg="white", font=F_N, padx=14, pady=6):
        b = tk.Label(parent, text=text, bg=bg, fg=fg, font=font,
                     padx=padx, pady=pady, cursor="hand2")
        b.bind("<Enter>", lambda ev: b.configure(
            bg=_lighten(bg)))
        b.bind("<Leave>", lambda ev: b.configure(bg=bg))
        b.bind("<Button-1>", lambda ev: cmd())
        return b

    def _lighten(hex_color):
        r, g, b = int(hex_color[1:3], 16), int(hex_color[3:5], 16), int(hex_color[5:7], 16)
        f = lambda v: min(255, int(v + (255 - v) * 0.22))
        return f"#{f(r):02x}{f(g):02x}{f(b):02x}"

    # ─────────────── thread-safe UI queue ───────────────
    import queue as _q
    uiq = _q.Queue()

    def ui(fn):
        uiq.put(fn)

    def pump():
        try:
            alive = root.winfo_exists()
        except Exception:
            return
        if not alive:
            return
        try:
            while True:
                uiq.get_nowait()()
        except _q.Empty:
            pass
        root.after(80, pump)

    # ─────────────── HEADER ───────────────
    head = card(root)
    head.pack(fill="x", padx=16, pady=(14, 6))
    logo = tk.Canvas(head, width=44, height=44, bg=SURF, highlightthickness=0)
    logo.pack(side="left")
    logo.create_oval(4, 4, 40, 40, fill=ACCENT, outline="")
    logo.create_text(22, 21, text="M", fill="white", font=("Segoe UI", 17, "bold"))
    ttl = tk.Frame(head, bg=SURF)
    ttl.pack(side="left", padx=12)
    tk.Label(ttl, text="MyVDCD", font=F_TITLE, bg=SURF, fg=FG).pack(anchor="w")
    tk.Label(ttl, text="AUTO ATTENDANCE SYSTEM", font=("Segoe UI", 7, "bold"),
             bg=SURF, fg=SUB).pack(anchor="w")
    right = tk.Frame(head, bg=SURF)
    right.pack(side="right")

    sys_dot = tk.Canvas(right, width=10, height=10, bg=SURF, highlightthickness=0)
    sys_dot.pack(side="left", padx=(0, 5), pady=(4, 0))
    dot = sys_dot.create_oval(1, 1, 9, 9, fill=AMBER, outline="")
    sys_lbl = tk.Label(right, text="Đang kiểm tra…", font=F_S, bg=SURF, fg=SUB)
    sys_lbl.pack(side="left")
    clock = tk.Label(right, text="", font=("Consolas", 10), bg=SURF, fg=FG)
    clock.pack(side="left", padx=14)

    def tick():
        try:
            alive = root.winfo_exists()
        except Exception:
            return
        if not alive:
            return
        clock.configure(text=datetime.now().strftime("%H:%M:%S  ·  %d/%m/%Y"))
        root.after(1000, tick)
    tick()

    def check_online():
        try:
            urllib.request.urlopen(urllib.request.Request(BASE + "/authentication/jwt/info",
                                   method="POST", data=b"{}",
                                   headers={"Content-Type": "application/json"}), timeout=6)
            ok = True  # 2xx
        except urllib.error.HTTPError:
            ok = True   # 401/403 = server reachable, chua auth thoi
        except Exception:
            ok = False
        def apply():
            sys_dot.itemconfigure(dot, fill=GREEN if ok else RED)
            sys_lbl.configure(text="Online" if ok else "Offline",
                              fg=GREEN if ok else RED)
        ui(apply)
    threading.Thread(target=check_online, daemon=True).start()

    body = tk.Frame(root, bg=BG)
    body.pack(fill="both", expand=True, padx=16)
    footer = tk.Frame(root, bg=BG)
    footer.pack(fill="x", padx=16, pady=(4, 8))
    tk.Label(footer, text="MyVDCD Auto Attendance · hẹn giờ tự động bằng Windows Task Scheduler (xem README)",
             bg=BG, fg=SUB, font=F_S).pack(side="left")

    # ─────────────── STATUS DASHBOARD ───────────────
    stats_row = tk.Frame(body, bg=BG)
    stats_row.pack(fill="x", pady=(2, 0))
    stats = {}
    def stat_card(key, label, color, icon):
        c = card(stats_row)
        c.pack(side="left", expand=True, fill="x", padx=3)
        row = tk.Frame(c, bg=SURF); row.pack(fill="x")
        tk.Label(row, text=icon, font=("Segoe UI", 13), bg=SURF, fg=color).pack(side="left")
        val = tk.Label(row, text="—", font=("Segoe UI", 15, "bold"), bg=SURF, fg=FG)
        val.pack(side="left", padx=8)
        tk.Label(c, text=label, font=F_S, bg=SURF, fg=SUB).pack(anchor="w")
        stats[key] = val
        return val
    stat_card("total", "Total Accounts", ACCENT, "👥")
    stat_card("in", "Checked In", GREEN, "✔")
    stat_card("out", "Checked Out", ACCENT, "⏻")
    stat_card("fail", "Failed Tasks", RED, "⚠")

    def bump_stat(key, delta=1):
        cur = stats[key].cget("text")
        n = int(cur) if str(cur).isdigit() else 0
        stats[key].configure(text=str(n + delta))

    # ─────────────── ACTIVITY CONSOLE (declared early: log()) ───────────────
    log_card = section(body, "ACTIVITY CONSOLE", "terminal")
    log = tk.Text(log_card, height=8, bg="#080D1A", fg=SUB, relief="flat",
                  font=F_MONO, state="disabled", wrap="none", padx=8, pady=6,
                  highlightthickness=0)
    log.pack(fill="both", expand=True, pady=(6, 4))
    for tag, col in [("INFO", SUB), ("SUCCESS", GREEN), ("WARN", AMBER), ("ERROR", RED)]:
        log.tag_configure(tag, foreground=col)
        log.tag_configure("stamp_" + tag, foreground="#3A4459")

    def say(msg, level="INFO"):
        lv = {"INFO": "INFO", "SUCCESS": "SUCCESS", "WARN": "WARN",
              "ERROR": "ERROR"}.get(level, "INFO")
        stamp = datetime.now().strftime("%H:%M:%S")

        def apply():
            log.configure(state="normal")
            log.insert("end", f"[{stamp}] ", ("stamp_" + lv,))
            log.insert("end", f"{lv:<7} ", (lv,))
            log.insert("end", f"{msg}\n")
            log.see("end")
            log.configure(state="disabled")
        ui(apply)

    log_btns = tk.Frame(log_card, bg=SURF)
    log_btns.pack(fill="x")
    def clear_logs():
        log.configure(state="normal"); log.delete("1.0", "end"); log.configure(state="disabled")
    def copy_logs():
        root.clipboard_clear(); root.clipboard_append(log.get("1.0", "end"))
        toast("Đã copy log vào clipboard")
    button(log_btns, "🗑 Clear", "#253048", clear_logs, fg=SUB, font=F_S, padx=10, pady=3).pack(side="right")
    button(log_btns, "⧉ Copy", "#253048", copy_logs, fg=SUB, font=F_S, padx=10, pady=3).pack(side="right", padx=6)

    # ─────────────── TOAST ───────────────
    toast_lbl = None
    def toast(msg, color=GREEN):
        nonlocal_toast = tk.Label(root, text="  " + msg + "  ", bg=color, fg="white",
                                  font=("Segoe UI", 9, "bold"), padx=14, pady=8)
        nonlocal_toast.place(relx=1.0, x=-20, y=20, anchor="ne")
        def hide():
            nonlocal_toast.destroy()
        root.after(2600, hide)

    busy = {"on": False}
    prog = {"value": 0, "total": 0, "ok": 0, "fail": 0}

    def set_busy(b, note=""):
        busy["on"] = b
        action_row.set_state(not b)

    # ─────────────── ACCOUNTS (multi-row editor) ───────────────
    acc_card = section(body, "ACCOUNTS", "nhập nhiều tài khoản — dấu + để thêm")
    rows_wrap = tk.Frame(acc_card, bg=SURF)
    rows_wrap.pack(fill="x", pady=(6, 4))

    canvas_holder = tk.Frame(rows_wrap, bg=SURF, height=132)
    canvas_holder.pack(fill="x")
    canvas_holder.pack_propagate(False)
    acanvas = tk.Canvas(canvas_holder, bg=SURF, highlightthickness=0)
    acanvas.pack(side="left", fill="both", expand=True)
    ascroll = tk.Scrollbar(canvas_holder, command=acanvas.yview, width=10)
    ascroll.pack(side="right", fill="y")
    ainner = tk.Frame(acanvas, bg=SURF)
    awin = acanvas.create_window((0, 0), window=ainner, anchor="nw")
    ainner.bind("<Configure>", lambda ev: acanvas.configure(
        scrollregion=acanvas.bbox("all")))
    acanvas.bind("<Configure>", lambda ev: acanvas.itemconfigure(awin, width=ev.width))
    acanvas.bind_all("<MouseWheel>", lambda ev: acanvas.yview_scroll(-1 * (ev.delta // 120), "units"))

    acc_rows = []          # list of dicts per row
    eye = {"on": False}

    def add_row(email="", password="", office=0, photo_dir=""):
        r = tk.Frame(ainner, bg=SURF2, padx=8, pady=6,
                     highlightbackground=BORDER, highlightthickness=1)
        r.pack(fill="x", pady=3, padx=2)
        e = entry(r, width=20); e.insert(0, email)
        e.configure({"disabledforeground": SUB})
        p = entry(r, show="•", width=16); p.insert(0, password)
        ov = tk.StringVar(value=offices[office][0])
        ocb = ttk.Combobox(r, textvariable=ov, values=[o[0] for o in offices],
                           state="readonly", width=15, font=F_S)
        ocb.configure(cursor="hand2")
        ph = entry(r, width=16)
        if photo_dir:
            ph.insert(0, photo_dir)
        dot_cv = tk.Canvas(r, width=9, height=9, bg=SURF2, highlightthickness=0)
        vdot = dot_cv.create_oval(1, 1, 8, 8, fill="#3A4459", outline="")
        state = {"email": e, "pass": p, "office": ov, "photo": ph,
                 "dot": dot_cv, "vid": vdot, "verified": False, "office_cb": ocb}

        def eye_toggle():
            eye["on"] = not eye["on"]
            for row in acc_rows:
                row["pass"].configure(show="" if eye["on"] else "•")
        eye_b = tk.Label(r, text="👁", font=("Segoe UI", 9), bg=SURF2, fg=SUB, cursor="hand2")
        eye_b.bind("<Button-1>", lambda ev: eye_toggle())

        def pick_dir():
            d = filedialog.askdirectory(title="Chọn thư mục ảnh (hoặc 1 file ảnh)")
            if not d:
                pth = filedialog.askopenfilename(filetypes=[("Ảnh", "*.jpg *.jpeg *.png *.webp")])
                d = pth
            if d:
                ph.delete(0, "end"); ph.insert(0, d)

        ph_b = tk.Label(r, text="🖼", font=("Segoe UI", 10), bg=SURF2, fg=ACCENT, cursor="hand2")
        ph_b.bind("<Button-1>", lambda ev: pick_dir())
        del_b = tk.Label(r, text="✕", font=("Segoe UI", 10), bg=SURF2, fg=RED, cursor="hand2")
        del_b.bind("<Button-1>", lambda ev: remove_row(state))

        e.grid(row=0, column=0, padx=2, sticky="we")
        p.grid(row=0, column=1, padx=2)
        eye_b.grid(row=0, column=2, padx=(0, 2))
        ocb.grid(row=0, column=3, padx=2)
        ph.grid(row=0, column=4, padx=2)
        ph_b.grid(row=0, column=5, padx=(0, 2))
        dot_cv.grid(row=0, column=6, padx=(0, 2))
        del_b.grid(row=0, column=7)
        r.columnconfigure(0, weight=1)
        acc_rows.append(state)
        update_total_stat()
        return state

    def remove_row(state):
        if len(acc_rows) <= 1:
            toast("Cần tối thiểu 1 tài khoản", RED)
            return
        state["email"].master.destroy()
        acc_rows.remove(state)
        update_total_stat()

    def update_total_stat():
        stats["total"].configure(text=str(len(acc_rows)))

    add_row(cfg.get("email", ""), cfg.get("password", ""), cfg.get("office", 0), cfg.get("photo", ""))

    acc_btns = tk.Frame(acc_card, bg=SURF)
    acc_btns.pack(fill="x", pady=(2, 0))
    button(acc_btns, "＋ Thêm tài khoản", "#253048", lambda: add_row(),
           fg=ACCENT, font=F_N, padx=12, pady=5).pack(side="left")

    def collect_accounts(strict=True):
        accounts, bad = [], []
        for i, row in enumerate(acc_rows, 1):
            email = row["email"].get().strip()
            pwd = row["pass"].get()
            if not email or (strict and not pwd):
                bad.append(i)
                continue
            accounts.append({
                "email": email, "password": pwd,
                "office": [o[0] for o in offices].index(row["office"].get()),
                "photoDir": row["photo"].get().strip(),
            })
        if bad:
            toast(f"Dòng thiếu email/mật khẩu: {', '.join(map(str, bad))}", RED)
            say(f"Bỏ qua dòng thiếu thông tin: {bad}", "WARN")
        return accounts

    def save_accounts_to_file(accounts):
        with open(ACCOUNTS_FILE, "w", encoding="utf-8") as f:
            json.dump(accounts, f, ensure_ascii=False, indent=1)

    def set_row_dot(row, color):
        def apply():
            row["dot"].itemconfigure(row["vid"], fill=color)
        ui(apply)

    def verify_accounts():
        """Nút 'Kiểm tra': login + đọc trạng thái từng tài khoản trong bảng."""
        if busy["on"]:
            return
        accounts = collect_accounts(strict=False)
        if not accounts:
            return
        save_accounts_to_file(accounts)
        save_config({**cfg, "email": accounts[0]["email"], "password": accounts[0]["password"],
                     "office": accounts[0]["office"], "photo": accounts[0]["photoDir"]})
        set_busy(True)
        say(f"Kiểm tra {len(accounts)} tài khoản…", "INFO")
        stats["fail"].configure(text="0")

        def run():
            from concurrent.futures import ThreadPoolExecutor
            fail_count = {"n": 0}

            def one(item):
                idx, acc = item
                row = acc_rows[idx] if idx < len(acc_rows) else None
                try:
                    cache = get_token(acc["email"], acc["password"])
                    uid = cache["userId"]
                    res = http(f"/attendances/{uid}/attendance-today", token=cache["token"])
                    rows = res.get("data") or []
                    cin = cout = False
                    for r0 in (rows if isinstance(rows, list) else [rows]):
                        if r0.get("checkinAt"):
                            cin = True
                        if r0.get("checkoutAt"):
                            cout = True
                    txt = ("Đã check-in & check-out" if cin and cout
                           else "Đã check-in" if cin
                           else "Đã check-out" if cout
                           else "Chưa có dữ liệu chấm công")
                    if row:
                        set_row_dot(row, GREEN)
                    ui(lambda e=acc["email"], t=txt: say(f"[{e}] OK — {t}", "SUCCESS"))
                    return acc["email"], True, row
                except Exception as ex:
                    if row:
                        set_row_dot(row, RED)
                    ui(lambda e=acc["email"], m=str(ex): say(f"[{e}] LỖI: {m}", "ERROR"))
                    return acc["email"], False, row

            with ThreadPoolExecutor(max_workers=min(8, len(accounts))) as ex:
                for email, ok, row in ex.map(one, enumerate(accounts)):
                    if not ok:
                        fail_count["n"] += 1
                    stats["fail"].configure(text=str(fail_count["n"]))
            ui(lambda: (set_busy(False),
                        toast("Kiểm tra hoàn tất — "
                              f"{len(accounts) - fail_count['n']}/{len(accounts)} OK",
                              GREEN if not fail_count["n"] else AMBER)))
        threading.Thread(target=run, daemon=True).start()

    button(acc_btns, "🔍  KIỂM TRA", ACCENT, verify_accounts,
           font=("Segoe UI", 10, "bold"), padx=18, pady=5).pack(side="right")

    # ─────────────── GPS LOCATION ───────────────
    gps_card = section(body, "GPS LOCATION", "áp dụng cho toàn bộ tài khoản")
    gps_row = tk.Frame(gps_card, bg=SURF)
    gps_row.pack(fill="x", pady=4)
    tk.Label(gps_row, text="📍", font=("Segoe UI", 11), bg=SURF, fg=ACCENT).pack(side="left", padx=(0, 6))
    gps_var = tk.StringVar(value=offices[0][0])
    gps_cb = ttk.Combobox(gps_row, textvariable=gps_var, values=[o[0] for o in offices],
                          state="readonly", font=F_N)
    gps_cb.pack(side="left", fill="x", expand=True)
    gps_status = tk.Label(gps_row, text="", font=F_S, bg=SURF, fg=SUB)
    gps_status.pack(side="left", padx=8)

    def on_gps_change():
        name = gps_var.get()
        idx = [o[0] for o in offices].index(name)
        for row in acc_rows:
            row["office"].set(name)
        lat, lon = offices[idx][1:]
        gps_status.configure(text=f"✓ {lat:.6f}, {lon:.6f}", fg=GREEN)
        say(f"GPS áp dụng cho tất cả: {name} ({lat:.6f}, {lon:.6f})", "INFO")
    gps_cb.bind("<<ComboboxSelected>>", lambda ev: on_gps_change())
    gps_status.configure(text=f"✓ {offices[0][1]:.6f}, {offices[0][2]:.6f}", fg=GREEN)

    # ── Google-map picker: click trên bản đồ -> đọc tọa độ -> lưu làm vị trí tùy chọn ──
    map_state = {"win": None}

    def open_map_dialog():
        if map_state["win"] is not None and map_state["win"].winfo_exists():
            map_state["win"].lift()
            map_state["win"].focus_force()
            return
        try:
            from tkintermapview import TkinterMapView
        except Exception as ex:
            messagebox.showerror("Thiếu thư viện bản đồ",
                                 "Chưa cài tkintermapview/Pillow:\n" + str(ex))
            return
        cur = next((o for o in offices if o[0] == gps_var.get()), offices[0])
        win = tk.Toplevel(root)
        map_state["win"] = win
        win.title("Chọn vị trí trên bản đồ — MyVDCD")
        win.geometry("780x620")
        win.configure(bg=BG)
        win.transient(root)

        tk.Label(win, text="🗺  CHỌN VỊ TRÍ TRÊN BẢN ĐỒ", font=F_H, bg=BG, fg=ACCENT).pack(anchor="w", padx=14, pady=(12, 0))
        tk.Label(win, text="Click vào điểm muốn chấm công — tọa độ sẽ hiện bên dưới, bấm Lưu để dùng cho check-in",
                 font=F_S, bg=BG, fg=SUB).pack(anchor="w", padx=14, pady=(0, 6))

        mv = TkinterMapView(win, width=750, height=430, corner_radius=0)
        mv.pack(padx=14, pady=2)
        mv.set_position(cur[1], cur[2], zoom=16)
        picked = {"lat": cur[1], "lon": cur[2], "marker": None}

        def set_marker(lat, lon, text):
            if picked["marker"] is not None:
                try:
                    picked["marker"].delete()
                except Exception:
                    pass
            picked["marker"] = mv.set_marker(lat, lon, text=text)

        set_marker(cur[1], cur[2], cur[0])

        bottom = tk.Frame(win, bg=BG)
        bottom.pack(fill="x", padx=14, pady=8)
        coord_lbl = tk.Label(bottom, text=f"📍 {cur[1]:.6f}, {cur[2]:.6f}",
                             font=("Consolas", 12, "bold"), bg=BG, fg=FG)
        coord_lbl.pack(side="left")

        def on_map_click(coords):
            try:
                lat, lon = float(coords[0]), float(coords[1])
            except Exception:
                lat, lon = float(coords[1]), float(coords[0])
            picked["lat"], picked["lon"] = lat, lon
            set_marker(lat, lon, "Vị trí đã chọn")
            coord_lbl.configure(text=f"📍 {lat:.6f}, {lon:.6f}")
            win.clipboard_clear()
            win.clipboard_append(f"{lat:.6f},{lon:.6f}")

        mv.add_left_click_map_command(on_map_click)

        def save_loc():
            lat, lon = picked["lat"], picked["lon"]
            cfg["custom_lat"], cfg["custom_lon"] = lat, lon
            save_config(cfg)
            if len(offices) > 2:
                offices[2] = (CUSTOM_OFFICE_NAME, lat, lon)
            else:
                offices.append((CUSTOM_OFFICE_NAME, lat, lon))
            names = [o[0] for o in offices]
            gps_cb.configure(values=names)
            for row in acc_rows:
                row.get("office_cb") and row["office_cb"].configure(values=names)
                row["office"].set(CUSTOM_OFFICE_NAME)
            gps_var.set(CUSTOM_OFFICE_NAME)
            on_gps_change()
            say(f"Đã lưu vị trí bản đồ: {lat:.6f}, {lon:.6f}", "SUCCESS")
            toast(f"Đã lưu vị trí: {lat:.6f}, {lon:.6f}")
            win.destroy()

        def reset_cur():
            lat, lon = cur[1], cur[2]
            picked["lat"], picked["lon"] = lat, lon
            set_marker(lat, lon, cur[0])
            coord_lbl.configure(text=f"📍 {lat:.6f}, {lon:.6f}")

        button(bottom, "✓ Lưu vị trí này", GREEN, save_loc,
               font=("Segoe UI", 10, "bold"), padx=14, pady=6).pack(side="right")
        button(bottom, "⟲ Về vị trí cũ", "#253048", reset_cur, fg=FG, font=F_S,
               padx=10, pady=6).pack(side="right", padx=8)
        win.protocol("WM_DELETE_WINDOW", win.destroy)

    button(gps_row, "🗺  Chọn trên bản đồ", "#253048", open_map_dialog, fg=ACCENT,
           font=F_S, padx=10, pady=4).pack(side="right", padx=(6, 0))

    # ─────────────── ACTIONS (CHECK-IN / CHECK-OUT) ───────────────
    act_card = section(body, "ATTENDANCE", "check-in / check-out cho toàn bộ tài khoản")
    action_row = tk.Frame(act_card, bg=SURF)
    action_row.pack(fill="x", pady=6)

    def run_batch_ui(mode):
        """Chạy batch cho các account trong bảng; cập nhật progress + stats + log."""
        if busy["on"]:
            return
        accounts = collect_accounts(strict=False)
        if not accounts:
            return
        save_accounts_to_file(accounts)
        set_busy(True)
        prog.update({"value": 0, "total": len(accounts), "ok": 0, "fail": 0})
        progress.configure(value=0, maximum=len(accounts))
        stats["fail"].configure(text="0")
        say(f"Batch {mode.upper()} — {len(accounts)} tài khoản…", "INFO")

        def run():
            from concurrent.futures import ThreadPoolExecutor
            lat, lon = next(o for o in offices if o[0] == gps_var.get())[1:]
            results = {"ok": 0, "fail": 0}

            def one(acc):
                try:
                    if mode == "checkin":
                        photo = pick_photo(acc["email"], acc.get("photoDir") or "")
                        msg = f"✔ Check-in OK (ảnh: {os.path.basename(photo)})"
                        do_checkin(acc["email"], acc["password"], lat, lon, photo)
                    else:
                        msg = "✔ Check-out OK"
                        do_checkout(acc["email"], acc["password"])
                    return acc["email"], True, msg, mode
                except Exception as ex:
                    return acc["email"], False, "✘ " + str(ex), mode

            with ThreadPoolExecutor(max_workers=min(8, len(accounts))) as ex:
                for email, ok, msg, m in ex.map(one, accounts):
                    results["ok" if ok else "fail"] += 1
                    ui(lambda e=email, m2=msg, ok2=ok: say(f"[{e}] {m2}",
                       "SUCCESS" if ok2 else "ERROR"))
                    ui(lambda ok2=ok: (bump_stat("in" if mode == "checkin" else "out") if ok2 else bump_stat("fail"),
                                       stats["fail"].configure(text=str(results["fail"])),
                                       progress.configure(value=results["ok"] + results["fail"])))
            ui(lambda: (set_busy(False),
                        toast(f"Batch {mode}: {results['ok']} OK / {results['fail']} lỗi",
                              GREEN if results["fail"] == 0 else RED),
                        say(f"Hoàn tất batch {mode}: {results['ok']} thành công, {results['fail']} thất bại",
                            "SUCCESS" if results["fail"] == 0 else "WARN")))
        threading.Thread(target=run, daemon=True).start()

    def set_action_state(enabled):
        for b in (btn_in, btn_out, btn_st):
            b.configure(fg="white" if enabled else "#6B7690")

    def mk_action(mode):
        def go():
            run_batch_ui(mode)
        return go

    btn_in = button(action_row, "✔   CHECK-IN", GREEN, mk_action("checkin"),
                    font=("Segoe UI", 12, "bold"), padx=20, pady=10)
    btn_in.pack(side="left", expand=True, fill="x", padx=(0, 5))
    btn_out = button(action_row, "⏻   CHECK-OUT", RED, mk_action("checkout"),
                     font=("Segoe UI", 12, "bold"), padx=20, pady=10)
    btn_out.pack(side="left", expand=True, fill="x", padx=5)
    btn_st = button(action_row, "⟳   TRẠNG THÁI", "#253048",
                    lambda: (verify_accounts() if not busy["on"] else None), fg=FG,
                    font=("Segoe UI", 12, "bold"), padx=20, pady=10)
    btn_st.pack(side="left", expand=True, fill="x", padx=(5, 0))
    action_row.set_state = set_action_state

    # ─────────────── BATCH AUTOMATION ───────────────
    bat_card = section(body, "BATCH AUTOMATION", "chạy accounts.json — mỗi account 1 thư mục ảnh, tự tráo ảnh")
    progress = ttk.Progressbar(bat_card, mode="determinate", maximum=100, value=0)
    progress.pack(fill="x", pady=(8, 4))
    bat_info = tk.Frame(bat_card, bg=SURF)
    bat_info.pack(fill="x")
    bat_lbl = tk.Label(bat_info, text="Chưa chạy", font=F_S, bg=SURF, fg=SUB)
    bat_lbl.pack(side="left")
    counts = {"ok": 0, "fail": 0, "run": 0}

    def run_batch_file(mode):
        if busy["on"]:
            return
        set_busy(True)
        say(f"Batch {mode} từ accounts.json…", "INFO")
        counts.update({"ok": 0, "fail": 0, "run": 0})

        def run():
            try:
                accs = load_accounts()
            except Exception as e:
                ui(lambda: (say(str(e), "ERROR"), set_busy(False)))
                return
            total = len(accs)
            ui(lambda: (progress.configure(maximum=total, value=0),
                        bat_lbl.configure(text=f"Đang chạy {total} tài khoản…")))
            from concurrent.futures import ThreadPoolExecutor

            def one(acc):
                try:
                    if mode == "checkin":
                        lat, lon = get_offices()[acc.get("office", 0)][1:]
                        photo = pick_photo(acc["email"], acc.get("photoDir") or acc.get("photo") or "")
                        do_checkin(acc["email"], acc["password"], lat, lon, photo)
                        return acc["email"], True, f"✔ (ảnh: {os.path.basename(photo)})"
                    elif mode == "checkout":
                        do_checkout(acc["email"], acc["password"])
                        return acc["email"], True, "✔"
                    else:
                        return acc["email"], True, do_status(acc["email"], acc["password"]).splitlines()[0]
                except Exception as ex:
                    return acc["email"], False, "✘ " + str(ex)

            with ThreadPoolExecutor(max_workers=min(8, total)) as ex:
                for email, ok, msg in ex.map(one, accs):
                    counts["ok" if ok else "fail"] += 1
                    counts["run"] = counts["ok"] + counts["fail"]
                    ui(lambda e=email, m=msg, ok2=ok, c=counts["run"], t=total: (
                        say(f"[{e}] {m}", "SUCCESS" if ok2 else "ERROR"),
                        progress.configure(value=c),
                        bat_lbl.configure(
                            text=f"✔ {counts['ok']} thành công   ✘ {counts['fail']} lỗi   / {t}")))
            ui(lambda: (set_busy(False),
                        toast(f"Batch {mode}: {counts['ok']} OK / {counts['fail']} lỗi",
                              GREEN if counts["fail"] == 0 else RED)))
        threading.Thread(target=run, daemon=True).start()

    bat_row = tk.Frame(bat_card, bg=SURF)
    bat_row.pack(fill="x", pady=(6, 0))
    button(bat_row, "✔ BATCH CHECK-IN", GREEN, lambda: run_batch_file("checkin"),
           font=F_H, padx=12, pady=6).pack(side="left", expand=True, fill="x", padx=(0, 4))
    button(bat_row, "⏻ BATCH CHECK-OUT", RED, lambda: run_batch_file("checkout"),
           font=F_H, padx=12, pady=6).pack(side="left", expand=True, fill="x", padx=4)
    button(bat_row, "⟳ BATCH STATUS", "#253048", lambda: run_batch_file("status"),
           fg=FG, font=F_H, padx=12, pady=6).pack(side="left", expand=True, fill="x", padx=(4, 0))

    # ─────────────── boot ───────────────
    say("Sẵn sàng. Nhập tài khoản (＋ để thêm) rồi bấm KIỂM TRA.", "INFO")
    say("CHECK-IN / CHECK-OUT chạy cho toàn bộ tài khoản trong bảng.", "INFO")
    pump()
    root.mainloop()


# ─────────────────────────── CLI ───────────────────────────

def main():
    if len(sys.argv) < 2:
        run_gui()
        return
    cmd = sys.argv[1]
    cfg = load_config()
    lat, lon = get_offices()[cfg.get("office", 0)][1:]
    t0 = time.time()
    try:
        if cmd == "checkin":
            print("[OK]", do_checkin(cfg["email"], cfg["password"], lat, lon, cfg["photo"]))
        elif cmd == "checkout":
            print("[OK]", do_checkout(cfg["email"], cfg["password"]))
        elif cmd == "status":
            print(do_status(cfg["email"], cfg["password"]))
        elif cmd == "batch-checkin":
            for email, msg in do_batch("checkin"):
                print(f"[{email}] {msg}")
        elif cmd == "batch-checkout":
            for email, msg in do_batch("checkout"):
                print(f"[{email}] {msg}")
        elif cmd == "batch-status":
            for email, msg in do_batch("status"):
                print(f"[{email}]\n{msg}")
        elif cmd == "selftest-map":
            # kiem tra bundle map widget (dung cho exe)
            import tkinter as _tk
            _r = _tk.Tk(); _r.withdraw()
            from tkintermapview import TkinterMapView
            _mv = TkinterMapView(_r, width=300, height=200)
            _r.update_idletasks()
            _r.destroy()
            print("map widget OK")
        elif cmd == "accounts":
            print("Tài khoản trong", ACCOUNTS_FILE)
            for i, a in enumerate(load_accounts(), 1):
                print(f"  {i}. {a['email']} | cơ sở {a.get('office', 0)} | ảnh: {a.get('photoDir', '')}")
        else:
            print(__doc__)
    except RuntimeError as e:
        print("[LOI]", e)
        sys.exit(1)
    finally:
        print(f"({time.time() - t0:.1f}s)")


if __name__ == "__main__":
    main()
