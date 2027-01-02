#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MyVDCD headless runner — dùng cho VPS / cron / GitHub Actions / server bất kỳ.

Chỉ dùng thư viện chuẩn (không cần PySide6, không cần tkinter).
Đọc accounts.json (cùng schema với app) và gọi API thật, per-account proxy,
photo shuffle, time windows — y nguyên logic của MyVDCD 2.x.

Cách dùng:
    python server/run.py checkin
    python server/run.py checkout
    python server/run.py status
    python server/run.py checkin --email d2@gmail.com
    VDCD_DATA_DIR=/opt/vdcd/data python server/run.py checkin

Exit code: 0 = tất cả OK, 1 = có ít nhất 1 lỗi (để cron/monitoring biết).
"""

import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "MyVDCD"))

from backend import core  # noqa: E402

log_lines = []


def log(level, msg):
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {level:<7} {msg}"
    print(line, flush=True)
    log_lines.append(line)


TG_TOKEN = os.environ.get("VDCD_TG_TOKEN", "").strip()
TG_CHAT = os.environ.get("VDCD_TG_CHAT", "").strip()


def tg(text):
    """Gửi Telegram nếu có cấu hình (env VDCD_TG_TOKEN / VDCD_TG_CHAT)."""
    if not TG_TOKEN or not TG_CHAT:
        return False
    try:
        ok = core.tg_send(TG_TOKEN, TG_CHAT, text)
        if ok:
            log("INFO", "Đã gửi Telegram")
        return ok
    except Exception as e:
        log("WARN", f"Telegram lỗi: {e}")
        return False


def write_log():
    try:
        logs_dir = os.path.join(core.DATA_DIR, "logs")
        os.makedirs(logs_dir, exist_ok=True)
        path = os.path.join(logs_dir, "server-" + datetime.now().strftime("%Y%m%d") + ".log")
        with open(path, "a", encoding="utf-8") as f:
            f.write("\n".join(log_lines) + "\n")
    except Exception as e:
        print("log write failed:", e)


def one(acc, mode, offices):
    last = None
    for attempt in range(3):
        last = one_once(acc, mode, offices)
        if last[1]:
            return last
        err = str(last[2]).lower()
        if attempt < 2 and ("timed out" in err or "timeout" in err or "connection" in err or "reset" in err):
            time.sleep(4)
            continue
        return last
    return last


def one_once(acc, mode, offices):
    email = acc.get("email", "")
    proxy = acc.get("proxy", "")
    t0 = time.time()
    try:
        if mode == "checkin":
            ok, already, msg, photo, note = core.checkin_account(acc, offices)
            if ok:
                txt = ("Đã chấm công hôm nay" if already else "Check-in OK") + f" · ảnh {photo}"
                if note and note != "cố định":
                    txt += f" · {note}"
                return email, True, txt, time.time() - t0
            return email, False, msg, time.time() - t0
        if mode == "checkout":
            ok, already, msg = core.checkout_account(acc)
            return email, ok, ("Check-out OK" if ok else msg), time.time() - t0
        st = core.today_status(email, acc["password"], proxy=proxy)
        return email, True, st["text"], time.time() - t0
    except Exception as e:
        return email, False, str(e), time.time() - t0


def watch():
    """Cảnh báo miss-window: chưa check-in/check-out sau khung giờ, và quên checkout hôm qua."""
    accounts = core.load_accounts()
    now = datetime.now()
    hm = now.strftime("%H:%M")
    warns = []
    for acc in accounts:
        email = acc.get("email", "")
        if not core.day_ok(acc.get("days", "1,2,3,4,5,6"), now):
            log("INFO", f"WATCH: {email} nghỉ hôm nay (days={acc.get('days')}) — bỏ qua")
            continue
        try:
            st = core.today_status(email, acc["password"], proxy=acc.get("proxy", ""))
        except Exception as e:
            warns.append(f"⚠ {email}: không đọc được trạng thái — {e}")
            continue
        if not st.get("checkedIn") and core.hm_to_min(hm) is not None and core.hm_to_min(hm) > (core.hm_to_min(acc.get("checkinTo")) or 0):
            warns.append(f"⚠ {email}: CHƯA CHECK-IN hôm nay (khung {acc.get('checkinFrom')}–{acc.get('checkinTo')})")
        if st.get("checkedIn") and not st.get("checkedOut") and core.hm_to_min(hm) is not None and core.hm_to_min(hm) > (core.hm_to_min(acc.get("checkoutTo")) or 0):
            warns.append(f"⚠ {email}: CHƯA CHECK-OUT hôm nay (khung {acc.get('checkoutFrom')}–{acc.get('checkoutTo')})")
        for d in core.yesterday_open_records(email, acc["password"], proxy=acc.get("proxy", "")):
            warns.append(f"⚠ {email}: hôm qua ({d}) QUÊN CHECK-OUT — kiểm tra HRIS/giải trình")
    if warns:
        for w in warns:
            log("WARN", w)
        tg("⚠ MyVDCD cảnh báo " + now.strftime("%H:%M %d/%m") + "\n" + "\n".join(warns))
    else:
        log("INFO", f"WATCH {hm}: không có cảnh báo")
    write_log()
    return 0


def info():
    """CHỈ ĐỌC (cloud): in ra danh sách tài khoản đang nằm trong secret + lịch schedule.json."""
    accounts = core.load_accounts()
    sch = {}
    try:
        sch = json.load(open(os.path.join(ROOT, "schedule.json"), encoding="utf-8"))
    except Exception:
        pass
    log("INFO", "CLOUD_INFO " + json.dumps({
        "accounts": len(accounts),
        "schedule": sch,
        "checkedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }, ensure_ascii=False))
    for a in accounts:
        photos = core.list_photos(a.get("photoDir", ""))
        at = int(a.get("attendanceType", 1) or 1)
        log("INFO", "CLOUD_ACCOUNT " + json.dumps({
            "email": a.get("email", ""),
            "attendanceType": at,
            "typeName": core.ATTENDANCE_TYPE_NAMES.get(at, "Văn phòng"),
            "days": a.get("days", "1,2,3,4,5,6"),
            "checkinFrom": a.get("checkinFrom"), "checkinTo": a.get("checkinTo"),
            "checkoutFrom": a.get("checkoutFrom"), "checkoutTo": a.get("checkoutTo"),
            "photoCount": len(photos),
            "onlineIfApproved": bool(a.get("onlineIfApproved", False)),
        }, ensure_ascii=False))
    write_log()
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["checkin", "checkout", "status", "watch", "info"])
    ap.add_argument("--email", default="", help="chỉ chạy cho 1 email")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--window", action="store_true",
                    help="chỉ chạy account đang trong khung giờ check-in/check-out của nó (dùng cho cron nhiều lần)")
    ap.add_argument("--wait", action="store_true",
                    help="dùng cùng --window: nếu đang trước khung giờ (≤90 phút) thì ngủ chờ tới đầu khung rồi chạy "
                         "(cho trigger ngoài như Cloudflare Worker 07:30 khi khung bắt đầu 07:40)")
    args = ap.parse_args()

    if args.mode == "info":
        return info()
    if args.mode == "watch":
        return watch()

    accounts = core.load_accounts()
    if args.email:
        accounts = [a for a in accounts if a.get("email", "").lower() == args.email.lower()]
    if args.window:
        now = datetime.now()
        hm = now.strftime("%H:%M")
        wd = {1: "thứ 2", 2: "thứ 3", 3: "thứ 4", 4: "thứ 5", 5: "thứ 6",
              6: "thứ 7", 7: "CN"}.get(now.isoweekday(), str(now.isoweekday()))
        # lịch cloud: đọc schedule.json ở repo root (nếu có) -> ghi đè khung giờ/ngày cho mọi account
        sch_path = os.path.join(ROOT, "schedule.json")
        if os.path.exists(sch_path):
            try:
                sch = json.load(open(sch_path, encoding="utf-8"))
                for a in accounts:
                    for k in ("days", "checkinFrom", "checkinTo", "checkoutFrom", "checkoutTo"):
                        if sch.get(k):
                            a[k] = sch[k]
                log("INFO", f"schedule.json: days={sch.get('days')} ci={sch.get('checkinFrom')}-{sch.get('checkinTo')} co={sch.get('checkoutFrom')}-{sch.get('checkoutTo')}")
            except Exception as e:
                log("WARN", f"schedule.json lỗi: {e}")
        if not accounts:
            log("INFO", f"SKIP — {hm} ({wd}): cloud không có tài khoản nào")
            write_log()
            return 0
        if args.wait:
            frm_key = "checkinFrom" if args.mode == "checkin" else "checkoutFrom"
            starts = [core.hm_to_min(a.get(frm_key)) for a in accounts]
            starts = [s for s in starts if s is not None]
            now_m = core.hm_to_min(hm)
            if starts and now_m is not None and now_m < min(starts) \
                    and min(starts) - now_m <= 90 and core.day_ok(accounts[0].get("days", ""), now):
                diff_min = min(starts) - now_m
                target = now.replace(second=0, microsecond=0) + timedelta(minutes=diff_min)
                log("INFO", f"--wait: {hm} trước khung — chờ đến {target.strftime('%H:%M')} ({diff_min} phút)…")
                write_log()
                while datetime.now() < target:
                    time.sleep(min(20, max(0.2, (target - datetime.now()).total_seconds())))
                now = datetime.now()
                hm = now.strftime("%H:%M")
                wd = {1: "thứ 2", 2: "thứ 3", 3: "thứ 4", 4: "thứ 5", 5: "thứ 6",
                      6: "thứ 7", 7: "CN"}.get(now.isoweekday(), str(now.isoweekday()))
                log("INFO", f"--wait: thức lúc {hm} ({wd})")
        due = [a for a in accounts if core.due_window(a, args.mode, now)]
        if not due:
            log("INFO", f"SKIP — {hm} ({wd}) ngoài khung giờ/{core.parse_days(accounts[0].get('days'))} của {len(accounts)} tài khoản")
            write_log()
            return 0
        log("INFO", f"Trong khung {hm} ({wd}): {len(due)}/{len(accounts)} tài khoản")
        accounts = due
    if not accounts:
        log("INFO", "Không có tài khoản nào trong accounts.json — bỏ qua")
        write_log()
        return 0

    offices = core.get_offices()
    log("INFO", f"RUN {args.mode.upper()} · {len(accounts)} tài khoản · data={core.DATA_DIR}")
    okc = failc = 0
    with ThreadPoolExecutor(max_workers=min(args.workers, len(accounts))) as ex:
        for email, ok, msg, dur in ex.map(lambda a: one(a, args.mode, offices), accounts):
            if ok:
                okc += 1
                log("SUCCESS", f"[{email}] {msg} ({dur:.1f}s)")
            else:
                failc += 1
                log("ERROR", f"[{email}] {msg} ({dur:.1f}s)")
    log("INFO", f"DONE {args.mode}: {okc} OK / {failc} lỗi")
    icon = "✓" if args.mode == "checkin" else ("⏻" if args.mode == "checkout" else "ℹ")
    head = f"{icon} MyVDCD {args.mode.upper()} {datetime.now().strftime('%H:%M %d/%m')} — {okc} OK / {failc} lỗi"
    body = "\n".join(l for l in log_lines if ("SUCCESS" in l or "ERROR" in l))
    if body:
        tg(head + "\n" + "\n".join(x.split("] ", 1)[-1] for x in body.splitlines()[:25]))
    write_log()
    return 0 if failc == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
