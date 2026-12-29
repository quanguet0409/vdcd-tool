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

    cfg = load_config()

    root = tk.Tk()
    root.title("MyVDCD Auto Check-in/out")
    root.geometry("520x660")
    root.resizable(False, False)
    root.configure(bg="#0f172a")

    FG, SUB, CARD = "#e2e8f0", "#94a3b8", "#1e293b"
    GREEN, RED, AMBER = "#10b981", "#ef4444", "#f59e0b"

    def card(parent):
        f = tk.Frame(parent, bg=CARD, padx=14, pady=10, highlightbackground="#334155", highlightthickness=1)
        return f

    head = tk.Frame(root, bg="#0f172a")
    head.pack(fill="x", padx=16, pady=(14, 4))
    tk.Label(head, text="🐴 MyVDCD", font=("Segoe UI", 17, "bold"), bg="#0f172a", fg=FG).pack(side="left")
    tk.Label(head, text="chấm công tự động", font=("Segoe UI", 10), bg="#0f172a", fg=SUB).pack(side="left", padx=8, pady=(6, 0))

    body = tk.Frame(root, bg="#0f172a")
    body.pack(fill="both", expand=True, padx=16, pady=6)

    # ---- Tài khoản ----
    c1 = card(body); c1.pack(fill="x", pady=4)
    tk.Label(c1, text="TÀI KHOẢN", font=("Segoe UI", 8, "bold"), bg=CARD, fg=SUB).grid(row=0, column=0, columnspan=3, sticky="w")
    tk.Label(c1, text="Email", bg=CARD, fg=FG).grid(row=1, column=0, sticky="w", pady=2)
    e_email = tk.Entry(c1, width=28, bg="#0f172a", fg=FG, insertbackground=FG, relief="flat")
    e_email.insert(0, cfg["email"]); e_email.grid(row=1, column=1, columnspan=2, sticky="we", pady=2, padx=8)
    tk.Label(c1, text="Mật khẩu", bg=CARD, fg=FG).grid(row=2, column=0, sticky="w", pady=2)
    e_pass = tk.Entry(c1, width=28, show="•", bg="#0f172a", fg=FG, insertbackground=FG, relief="flat")
    e_pass.insert(0, cfg["password"]); e_pass.grid(row=2, column=1, columnspan=2, sticky="we", pady=2, padx=8)
    c1.columnconfigure(1, weight=1)

    # ---- Cơ sở ----
    c2 = card(body); c2.pack(fill="x", pady=4)
    tk.Label(c2, text="ĐỊA CHỈ GPS", font=("Segoe UI", 8, "bold"), bg=CARD, fg=SUB).pack(anchor="w")
    office_var = tk.StringVar(value=OFFICES[cfg.get("office", 0)][0])
    ttk.Combobox(c2, textvariable=office_var, values=[o[0] for o in OFFICES],
                 state="readonly", width=40).pack(anchor="w", pady=3)

    # ---- Ảnh ----
    c3 = card(body); c3.pack(fill="x", pady=4)
    tk.Label(c3, text="ẢNH XÁC THỰC (ảnh thẻ)", font=("Segoe UI", 8, "bold"), bg=CARD, fg=SUB).pack(anchor="w")
    photo_row = tk.Frame(c3, bg=CARD); photo_row.pack(fill="x", pady=3)
    e_photo = tk.Entry(photo_row, bg="#0f172a", fg=FG, insertbackground=FG, relief="flat")
    e_photo.insert(0, cfg["photo"]); e_photo.pack(side="left", fill="x", expand=True)

    def pick():
        p = filedialog.askopenfilename(filetypes=[("Ảnh", "*.jpg *.jpeg *.png")])
        if p:
            e_photo.delete(0, "end"); e_photo.insert(0, p)

    tk.Button(photo_row, text="Chọn ảnh…", command=pick, bg="#334155", fg=FG,
              relief="flat", padx=10).pack(side="left", padx=6)

    # ---- Nút thao tác ----
    c4 = card(body); c4.pack(fill="x", pady=4)
    btn_row = tk.Frame(c4, bg=CARD); btn_row.pack(fill="x")
    log = tk.Text(body, height=9, bg="#0b1120", fg=SUB, relief="flat",
                  font=("Consolas", 9), state="disabled")
    log.pack(fill="both", expand=True, pady=6)

    def say(msg, color=SUB):
        log.configure(state="normal")
        log.insert("end", f"[{datetime.now().strftime('%H:%M:%S')}] {msg}\n")
        log.see("end"); log.configure(state="disabled")

    busy = {"on": False}

    def worker(fn, ok_prefix=""):
        def run():
            try:
                msg = fn()
                say(ok_prefix + msg, GREEN)
            except Exception as e:
                say("LỖI: " + str(e), RED)
            finally:
                busy["on"] = False
        threading.Thread(target=run, daemon=True).start()

    def grab():
        email, pwd = e_email.get().strip(), e_pass.get()
        lat, lon = next(o for o in OFFICES if o[0] == office_var.get())[1:]
        photo = e_photo.get().strip()
        if not email or not pwd:
            messagebox.showwarning("Thiếu thông tin", "Nhập email và mật khẩu đã.")
            return None
        cfg.update({"email": email, "password": pwd, "office": [o[0] for o in OFFICES].index(office_var.get()), "photo": photo})
        save_config(cfg)
        return email, pwd, lat, lon, photo

    def mk(fn, prefix):
        def go():
            if busy["on"]:
                return
            g = grab()
            if not g:
                return
            busy["on"] = True
            say("Đang xử lý…", AMBER)
            worker(lambda: fn(*g), prefix)
        return go

    def mk_status():
        def go():
            if busy["on"]:
                return
            g = grab()
            if not g:
                return
            busy["on"] = True
            say("Đang kiểm tra…", AMBER)
            worker(lambda: do_status(g[0], g[1]), "")
        return go

    tk.Button(btn_row, text="✔ CHECK-IN", command=mk(do_checkin, "✔ "),
              bg=GREEN, fg="white", relief="flat", font=("Segoe UI", 10, "bold"),
              padx=14, pady=6).pack(side="left", expand=True, fill="x", padx=(0, 4))
    tk.Button(btn_row, text="⏻ CHECK-OUT", command=mk(do_checkout, "⏻ "),
              bg=RED, fg="white", relief="flat", font=("Segoe UI", 10, "bold"),
              padx=14, pady=6).pack(side="left", expand=True, fill="x", padx=4)
    tk.Button(btn_row, text="⟳ Trạng thái", command=mk_status(),
              bg="#334155", fg=FG, relief="flat", padx=14, pady=6).pack(side="left", expand=True, fill="x", padx=(4, 0))

    # ---- Batch ----
    c5 = card(body); c5.pack(fill="x", pady=4)
    tk.Label(c5, text="BATCH — chạy mọi tài khoản trong accounts.json (mỗi account 1 thư mục ảnh, tự tráo ảnh)",
             font=("Segoe UI", 8, "bold"), bg=CARD, fg=SUB).pack(anchor="w")
    batch_row = tk.Frame(c5, bg=CARD); batch_row.pack(fill="x", pady=2)

    def mk_batch(mode):
        def go():
            if busy["on"]:
                return
            busy["on"] = True
            say(f"Batch {mode}: đang chạy…", AMBER)

            def run():
                for email, msg in do_batch(mode):
                    say(f"[{email}] {msg}", GREEN if msg.startswith("✔") else RED)
            threading.Thread(target=run, daemon=True).start()
        return go

    tk.Button(batch_row, text="✔ Batch CHECK-IN", command=mk_batch("checkin"),
              bg=GREEN, fg="white", relief="flat", font=("Segoe UI", 9, "bold"),
              padx=10, pady=5).pack(side="left", expand=True, fill="x", padx=(0, 4))
    tk.Button(batch_row, text="⏻ Batch CHECK-OUT", command=mk_batch("checkout"),
              bg=RED, fg="white", relief="flat", font=("Segoe UI", 9, "bold"),
              padx=10, pady=5).pack(side="left", expand=True, fill="x", padx=4)
    tk.Button(batch_row, text="⟳ Batch trạng thái", command=mk_batch("status"),
              bg="#334155", fg=FG, relief="flat", padx=10, pady=5).pack(side="left", expand=True, fill="x", padx=(4, 0))

    tk.Label(root, text="Lên lịch tự động bằng Windows Task Scheduler (xem README)",
             bg="#0f172a", fg=SUB, font=("Segoe UI", 8)).pack(pady=(0, 8))

    say("Sẵn sàng. Điền tài khoản rồi bấm nút.")
    root.mainloop()


# ─────────────────────────── CLI ───────────────────────────

def main():
    if len(sys.argv) < 2:
        run_gui()
        return
    cmd = sys.argv[1]
    cfg = load_config()
    lat, lon = OFFICES[cfg.get("office", 0)][1:]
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
