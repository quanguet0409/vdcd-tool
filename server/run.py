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
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "MyVDCD"))

from backend import core  # noqa: E402

log_lines = []


def log(level, msg):
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {level:<7} {msg}"
    print(line, flush=True)
    log_lines.append(line)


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
            ok, already, msg, photo = core.checkin_account(acc, offices)
            if ok:
                return email, True, ("Đã chấm công hôm nay" if already else "Check-in OK") + f" · ảnh {photo}", time.time() - t0
            return email, False, msg, time.time() - t0
        if mode == "checkout":
            ok, already, msg = core.checkout_account(acc)
            return email, ok, ("Check-out OK" if ok else msg), time.time() - t0
        st = core.today_status(email, acc["password"], proxy=proxy)
        return email, True, st["text"], time.time() - t0
    except Exception as e:
        return email, False, str(e), time.time() - t0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["checkin", "checkout", "status"])
    ap.add_argument("--email", default="", help="chỉ chạy cho 1 email")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--window", action="store_true",
                    help="chỉ chạy account đang trong khung giờ check-in/check-out của nó (dùng cho cron nhiều lần)")
    args = ap.parse_args()

    accounts = core.load_accounts()
    if args.email:
        accounts = [a for a in accounts if a.get("email", "").lower() == args.email.lower()]
    if args.window:
        now = datetime.now()
        hm = now.strftime("%H:%M")
        wd = now.isoweekday()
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
        due = [a for a in accounts if core.due_window(a, args.mode, now)]
        if not due:
            log("INFO", f"SKIP — {hm} (thứ {wd}) ngoài khung giờ/{core.parse_days(accounts[0].get('days'))} của {len(accounts)} tài khoản")
            write_log()
            return 0
        log("INFO", f"Trong khung {hm} (thứ {wd}): {len(due)}/{len(accounts)} tài khoản")
        accounts = due
    if not accounts:
        log("WARN", "Không có tài khoản nào trong accounts.json")
        write_log()
        return 1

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
    write_log()
    return 0 if failc == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
