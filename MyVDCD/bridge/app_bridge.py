# -*- coding: utf-8 -*-
"""Qt bridge: exposes backend to QML via Properties / Slots / Signals.
All network work runs in background threads — the UI thread never blocks."""

import json
import os
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from PySide6.QtCore import QObject, QTimer, Property, Signal, Slot

from backend import core

MAX_LOGS = 2000
IC = {"INFO": "INFO", "SUCCESS": "SUCCESS", "WARN": "WARN", "ERROR": "ERROR"}


def _shrink_photo_bytes(path, max_side=480, quality=60):
    """Ảnh → JPEG nhỏ (PySide6 QImage) để vừa giới hạn secret GitHub 48 KB. Trả None nếu lỗi."""
    try:
        from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
        from PySide6.QtGui import QImage
        img = QImage(path)
        if img.isNull():
            return None
        if max(img.width(), img.height()) > max_side:
            img = img.scaled(max_side, max_side, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        ba = QByteArray()
        buf = QBuffer(ba)
        buf.open(QIODevice.WriteOnly)
        ok = img.save(buf, "JPG", quality)
        buf.close()
        return bytes(ba) if ok else None
    except Exception:
        return None


def _cloud_photos_zip(accounts):
    """Zip ảnh gửi cloud (photos/{email}/cloud-N.jpg), tự thu nhỏ dần cho vừa giới hạn
    secret GitHub 48 KB (base64 ≤ ~46.000 ký tự). Trả (zip_bytes, base64_str, count)."""
    import base64
    import io
    import zipfile
    items = []
    for a in accounts:
        for ph in core.list_photos(a.get("photoDir", ""))[:8]:
            items.append((a["email"], ph))
    if not items:
        return b"", "", 0
    emails = []
    for e, _ in items:
        if e not in emails:
            emails.append(e)
    cache = {}
    best = (b"", "", 0)
    combos = [(480, 60), (400, 55), (340, 50), (300, 45),
              (260, 40), (220, 35), (180, 30), (140, 28)]
    if len(items) <= 1:
        # chỉ 1 ảnh → ưu tiên giữ nguyên độ phân giải gốc nếu vẫn vừa 48 KB
        combos = [(1200, 65), (1200, 55)] + combos
    for max_side, q in combos:
        for cap in (8, 4, 2, 1):
            sub = []
            for e in emails:
                sub.extend([it for it in items if it[0] == e][:cap])
            zbuf = io.BytesIO()
            with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as zf:
                for i, (email, ph) in enumerate(sub):
                    key = (ph, max_side, q)
                    if key not in cache:
                        cache[key] = _shrink_photo_bytes(ph, max_side, q)
                    data = cache[key]
                    if data:
                        zf.writestr(f"photos/{email}/cloud-{i + 1}.jpg", data)
            raw = zbuf.getvalue()
            b64 = base64.b64encode(raw).decode()
            best = (raw, b64, len(sub))
            if len(b64) <= 46000:
                return best
    return best


class AppBridge(QObject):
    accountsChanged = Signal()
    officesChanged = Signal()
    statsChanged = Signal()
    logLine = Signal(str, str)          # level, message
    logsCleared = Signal()
    logsChanged = Signal()
    toast = Signal(str, str)            # message, kind: success|error|warn|info
    busyChanged = Signal()
    batchProgress = Signal(int, int, int, int, str)   # done,total,ok,fail,current
    batchRow = Signal(str, str, str, int)             # email, status, result, ms
    batchDone = Signal(str, int, int)                 # mode, ok, fail
    onlineChanged = Signal()
    settingsChanged = Signal()
    accountVerified = Signal(str, bool, str)          # email, ok, text
    autoTick = Signal()
    cloudState = Signal(str, str)      # phase: dispatch|queued|running|success|failed|error|idle ; text
    cloudInfoChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._accounts = core.load_accounts()
        self._offices = core.get_offices()
        self._cfg = core.load_config()
        self._status = {}       # email -> status dict from today_status
        self._failed = set()    # emails whose last operation failed
        self._busy = False
        self._online = False
        self._pool = ThreadPoolExecutor(max_workers=10)
        self._lock = __import__("threading").Lock()
        self._logs = []
        self._batch_running = False
        self._cloud_info = []       # kết quả kiểm tra cloud thật (workflow info)
        self._cloud_info_at = ""
        self._cloud_checking = False

        # auto scheduler: check every 30s
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._auto_tick)
        self._timer.start(30_000)
        QTimer.singleShot(800, self._auto_tick)
        QTimer.singleShot(400, self._check_online)
        self._online_timer = QTimer(self)
        self._online_timer.timeout.connect(self._check_online)
        self._online_timer.start(30_000)
        self._watch_timer = QTimer(self)
        self._watch_timer.timeout.connect(self._watch_tick)
        self._watch_timer.start(60_000)

    # ─────────────────── helpers ───────────────────

    def _log(self, level, msg):
        self._logs.append((level, msg, datetime.now().strftime("%H:%M:%S")))
        if len(self._logs) > MAX_LOGS:
            self._logs = self._logs[-MAX_LOGS:]
        self.logLine.emit(level, msg)
        self.logsChanged.emit()

    def _logs_list(self):
        return [{"level": l, "msg": m, "time": t} for l, m, t in self._logs]

    logs = Property("QVariantList", _logs_list, notify=logsChanged)

    def _emit_accounts(self):
        self.accountsChanged.emit()

    def _emit_stats(self):
        self.statsChanged.emit()

    def _set_busy(self, b):
        if self._busy != b:
            self._busy = b
            self.busyChanged.emit()

    def _emit_offices(self):
        self.officesChanged.emit()

    # ─────────────────── properties ───────────────────

    def _accounts_list(self):
        out = []
        for i, acc in enumerate(self._accounts):
            st = self._status.get(acc["email"]) or {}
            out.append({
                "index": i,
                "email": acc.get("email", ""),
                "password": acc.get("password", ""),
                "office": acc.get("office", 0),
                "photoDir": acc.get("photoDir", ""),
                "proxy": acc.get("proxy", ""),
                "checkinFrom": acc.get("checkinFrom", ""),
                "checkinTo": acc.get("checkinTo", ""),
                "checkoutFrom": acc.get("checkoutFrom", ""),
                "checkoutTo": acc.get("checkoutTo", ""),
                "days": acc.get("days", "1,2,3,4,5,6"),
                "auto": bool(acc.get("auto")),
                "cloud": bool(acc.get("cloud")),
                "onlineIfApproved": bool(acc.get("onlineIfApproved")),
                "photoCount": len(core.list_photos(acc.get("photoDir", ""))),
                "photos": core.list_photos(acc.get("photoDir", ""))[:6],
                "statusOk": (acc["email"] not in self._failed) and bool(st),
                "checkedIn": bool(st.get("checkedIn")),
                "checkedOut": bool(st.get("checkedOut")),
                "statusText": st.get("text", "Chưa kiểm tra"),
                "attendanceType": int(acc.get("attendanceType", 1) or 1),
                "typeName": core.ATTENDANCE_TYPE_NAMES.get(int(acc.get("attendanceType", 1) or 1), "Văn phòng"),
                "approvalHas": bool((st.get("approval") or {}).get("has")),
                "approvalText": st.get("approvalText", ""),
            })
        return out

    accounts = Property("QVariantList", _accounts_list, notify=accountsChanged)

    def _offices_list(self):
        return [{"name": o[0], "lat": o[1], "lon": o[2]} for o in self._offices]

    offices = Property("QVariantList", _offices_list, notify=officesChanged)

    def _sched_text(self, a):
        mp = {"1": "T2", "2": "T3", "3": "T4", "4": "T5", "5": "T6", "6": "T7", "7": "CN"}
        parts = [x.strip() for x in str(a.get("days") or "").split(",") if x.strip()]
        dtxt = " ".join(mp.get(x, x) for x in parts) or "Mọi ngày"
        return (f"{dtxt} · {a.get('checkinFrom')}–{a.get('checkinTo')} / "
                f"{a.get('checkoutFrom')}–{a.get('checkoutTo')}")

    def _cloud_accounts_list(self):
        """Tài khoản đang bật cờ ☁ (sẽ được đẩy lên GitHub Actions) + trạng thái đồng bộ."""
        synced = set(((self._cfg.get("cloudSynced") or {}).get("emails")) or [])
        out = []
        for i, acc in enumerate(self._accounts):
            if not acc.get("cloud"):
                continue
            out.append({
                "index": i,
                "email": acc.get("email", ""),
                "typeName": core.ATTENDANCE_TYPE_NAMES.get(int(acc.get("attendanceType", 1) or 1), "Văn phòng"),
                "scheduleText": self._sched_text(acc),
                "photoCount": len(core.list_photos(acc.get("photoDir", ""))),
                "synced": acc.get("email", "") in synced,
            })
        return out

    cloudAccounts = Property("QVariantList", _cloud_accounts_list, notify=accountsChanged)

    def _cloud_info_list(self):
        return list(self._cloud_info)

    cloudInfo = Property("QVariantList", _cloud_info_list, notify=cloudInfoChanged)

    def _stats_dict(self):
        in_ = sum(1 for s in self._status.values() if s.get("checkedIn"))
        out_ = sum(1 for s in self._status.values() if s.get("checkedOut"))
        return {"total": len(self._accounts), "checkedIn": in_,
                "checkedOut": out_, "failed": len(self._failed)}

    stats = Property("QVariantMap", _stats_dict, notify=statsChanged)

    def _settings_dict(self):
        return {"fontScale": float(self._cfg.get("fontScale", 1.0) or 1.0),
                "animations": bool(self._cfg.get("animations", True)),
                "customLat": self._cfg.get("custom_lat"),
                "customLon": self._cfg.get("custom_lon"),
                "dataDir": core.DATA_DIR,
                "ghTokenSet": bool((self._cfg.get("ghToken") or "").strip()),
                "ghRepo": self._cfg.get("ghRepo") or "quanguet0409/vdcd-tool",
                "nextAuto": self._next_auto_text(),
                "cloudScheduleText": self._cloud_schedule_text(),
                "tgSet": bool((self._cfg.get("tgToken") or "").strip()),
                "tgChat": str(self._cfg.get("tgChat") or ""),
                "cloudSyncedAt": str((self._cfg.get("cloudSynced") or {}).get("at") or ""),
                "cloudSyncedCount": len(((self._cfg.get("cloudSynced") or {}).get("emails")) or []),
                "cloudInfoAt": self._cloud_info_at,
                "cloudChecking": self._cloud_checking}

    settings = Property("QVariantMap", _settings_dict, notify=settingsChanged)

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    @Property(bool, notify=onlineChanged)
    def online(self):
        return self._online

    # ─────────────────── online check ───────────────────

    def _check_online(self):
        def run():
            try:
                core.http("/authentication/jwt/info", method="POST", body={})
                ok = True
            except RuntimeError:
                ok = True   # 401 = server alive
            except Exception:
                ok = False
            self._online = ok
            self.onlineChanged.emit()
        self._pool.submit(run)

    # ─────────────────── verify / status ───────────────────

    @Slot()
    def refreshStatus(self):
        accounts = list(self._accounts)
        if not accounts:
            self.toast.emit("Chưa có tài khoản nào", "warn")
            return
        if self._busy:
            return
        self._set_busy(True)
        self._log("INFO", f"Kiểm tra {len(accounts)} tài khoản…")

        def one(acc):
            email = acc["email"]
            try:
                st = core.today_status(email, acc["password"], proxy=acc.get("proxy", ""))
                return email, st, True, ""
            except Exception as e:
                return email, None, False, str(e)

        def run():
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=min(8, len(accounts))) as ex:
                results = list(ex.map(one, accounts))
            for email, st, ok, err in results:
                if ok:
                    self._status[email] = st
                    self._failed.discard(email)
                    self.accountVerified.emit(email, True, st["text"])
                    ap = (st.get("approval") or {})
                    apr = f" · Duyệt: {st.get('approvalText')}" if ap.get("has") else ""
                    self._log("SUCCESS", f"[{email}] {st['text']}{apr}")
                else:
                    self._failed.add(email)
                    self._status[email] = {"text": "Lỗi: " + err}
                    self.accountVerified.emit(email, False, "Lỗi: " + err)
                    self._log("ERROR", f"[{email}] {err}")
            self._emit_stats()
            self._emit_accounts()
            self._set_busy(False)
            okc = sum(1 for e, s, ok, _ in results if ok)
            self.toast.emit(f"Kiểm tra xong — {okc}/{len(results)} OK",
                            "success" if okc == len(results) else "warn")
        self._pool.submit(run)

    @Slot()
    def checkSummary(self):
        """CHỈ ĐỌC: kiểm tra trạng thái hôm nay + công tháng (ngày công, muộn, phép, ngày làm còn lại, online đã dùng)."""
        accounts = list(self._accounts)
        if not accounts:
            self.toast.emit("Chưa có tài khoản nào", "warn")
            return
        if self._busy:
            return
        self._set_busy(True)
        self._log("INFO", f"📋 Kiểm tra công {len(accounts)} tài khoản (chỉ đọc)…")

        def one(acc):
            email = acc["email"]
            try:
                st = core.today_status(email, acc["password"], proxy=acc.get("proxy", ""))
                wi = core.work_month_info(email, acc["password"], proxy=acc.get("proxy", ""))
                return email, st, wi, None
            except Exception as e:
                return email, None, None, str(e)

        def run():
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=min(8, len(accounts))) as ex:
                results = list(ex.map(one, accounts))
            for email, st, wi, err in results:
                if err:
                    self._failed.add(email)
                    self._log("ERROR", f"[{email}] {err}")
                    continue
                self._status[email] = st
                self._failed.discard(email)
                self.accountVerified.emit(email, True, st["text"])
                ap = st.get("approval") or {}
                l1 = f"[{email}] {st['text']}"
                if st.get("typeName"):
                    l1 += f" · {st['typeName']}"
                if ap.get("has"):
                    l1 += f" · Duyệt: {st.get('approvalText')}"
                self._log("SUCCESS" if st.get("checkedIn") else "INFO", l1)
                if wi:

                    def v(k):
                        x = wi.get(k)
                        return "?" if x is None else x
                    l2 = (f"[{email}] Tháng {wi.get('monthLabel')}: công {v('workingDaysWorked')} ngày · đúng giờ {v('onTimeDays')}"
                          f" · muộn {v('lateDays')} · phép {v('leaveDays')} · còn {v('workingDaysLeft')}/{v('workingDaysTotal')}"
                          f" ngày làm · online đã dùng {v('onlineDaysUsed')} ngày")
                    self._log("INFO", l2)
                    if wi.get("summaryError") or wi.get("workdayError") or wi.get("onlineError"):
                        self._log("WARN", f"[{email}] thiếu dữ liệu: {(wi.get('summaryError') or wi.get('workdayError') or wi.get('onlineError'))[:100]}")
            self._emit_stats()
            self._emit_accounts()
            self._set_busy(False)
            self.toast.emit("Kiểm tra công xong — xem Console", "success")
        self._pool.submit(run)

    # ─────────────────── batch actions ───────────────────

    @Slot(str)
    def runBatch(self, mode):
        """mode: checkin | checkout | status. Runs for all accounts, parallel (8)."""
        if self._busy:
            return
        accounts = list(self._accounts)
        if not accounts:
            self.toast.emit("Chưa có tài khoản nào", "warn")
            return
        self._set_busy(True)
        self._batch_running = True
        offices = core.get_offices()
        self._log("INFO", f"Batch {mode.upper()} — {len(accounts)} tài khoản…")
        self.batchProgress.emit(0, len(accounts), 0, 0, "")
        okc = failc = 0

        def one(acc):
            t0 = time.time()
            try:
                if mode == "checkin":
                    ok, already, msg, photo, note = core.checkin_account(acc, offices)
                    if ok:
                        text = ("Đã chấm công hôm nay" if already else "Check-in OK")
                        text += f" · ảnh {photo}"
                        if note and note != "cố định":
                            text += f" · {note}"
                        if not already:
                            st = core.today_status(acc["email"], acc["password"], proxy=acc.get("proxy", ""))
                            self._status[acc["email"]] = st
                            self._failed.discard(acc["email"])
                        return acc["email"], True, text, int((time.time() - t0) * 1000)
                elif mode == "checkout":
                    ok, already, msg = core.checkout_account(acc)
                    if ok:
                        self._status.setdefault(acc["email"], {})["checkedOut"] = True
                        self._status[acc["email"]]["text"] = "Đã check-out"
                        self._failed.discard(acc["email"])
                        return acc["email"], True, "Check-out OK", int((time.time() - t0) * 1000)
                    return acc["email"], False, msg, int((time.time() - t0) * 1000)
                else:  # status
                    st = core.today_status(acc["email"], acc["password"], proxy=acc.get("proxy", ""))
                    self._status[acc["email"]] = st
                    self._failed.discard(acc["email"])
                    return acc["email"], True, st["text"], int((time.time() - t0) * 1000)
                return acc["email"], False, msg, int((time.time() - t0) * 1000)
            except Exception as e:
                self._failed.add(acc["email"])
                self._status[acc["email"]] = {"text": "Lỗi: " + str(e)}
                return acc["email"], False, str(e), int((time.time() - t0) * 1000)

        def run():
            from concurrent.futures import ThreadPoolExecutor
            done = 0
            with ThreadPoolExecutor(max_workers=min(8, len(accounts))) as ex:
                for email, ok, msg, ms in ex.map(one, accounts):
                    done += 1
                    if ok:
                        okc += 1
                        self._log("SUCCESS", f"[{email}] {msg}")
                        self.batchRow.emit(email, "success", msg, ms)
                    else:
                        failc += 1
                        self._log("ERROR", f"[{email}] {msg}")
                        self.batchRow.emit(email, "failed", msg, ms)
                    self.batchProgress.emit(done, len(accounts), okc, failc, email)
            self._emit_stats()
            self._emit_accounts()
            self._set_busy(False)
            self._batch_running = False
            self.toast.emit(f"Batch {mode}: {okc} OK / {failc} lỗi",
                            "success" if failc == 0 else "error")
            self.batchDone.emit(mode, okc, failc)
            if mode == "checkin" and okc:
                pass
        self._pool.submit(run)

    # ─────────────────── account CRUD ───────────────────

    @Slot(int, "QVariantMap")
    def saveAccount(self, index, data):
        email = (data.get("email") or "").strip()
        pwd = data.get("password") or ""
        if not email or not pwd:
            self.toast.emit("Email và mật khẩu là bắt buộc", "error")
            return
        proxy = (data.get("proxy") or "").strip()
        if proxy and not (proxy.startswith("http://") or proxy.startswith("https://")
                          or proxy.startswith("socks5://") or proxy.startswith("socks5h://")
                          or proxy.startswith("socks4://")):
            self.toast.emit("Proxy phải bắt đầu bằng http://, https:// hoặc socks5://", "error")
            return
        acc = {
            "email": email, "password": pwd,
            "office": int(data.get("office", 0) or 0),
            "photoDir": data.get("photoDir", ""),
            "proxy": proxy,
            "checkinFrom": data.get("checkinFrom", "") or "07:30",
            "checkinTo": data.get("checkinTo", "") or "07:59",
            "checkoutFrom": data.get("checkoutFrom", "") or "18:00",
            "checkoutTo": data.get("checkoutTo", "") or "19:00",
            "days": (data.get("days") or "1,2,3,4,5,6").replace(" ", ""),
            "auto": bool(data.get("auto", False)),
            "attendanceType": int(data.get("attendanceType", 1) or 1),
            "cloud": bool(data.get("cloud", False)),
            "onlineIfApproved": bool(data.get("onlineIfApproved", False)),
        }
        if index < 0 or index >= len(self._accounts):
            # duplicate email check (same email can only exist once in accounts.json)
            if any(a["email"] == email for a in self._accounts):
                self.toast.emit("Email đã tồn tại trong danh sách", "error")
                return
            self._accounts.append(acc)
            self._log("INFO", f"Đã thêm tài khoản {email}")
            self.toast.emit(f"Đã thêm {email}", "success")
        else:
            self._accounts[index] = acc
            self._log("INFO", f"Đã cập nhật tài khoản {email}")
            self.toast.emit(f"Đã lưu {email}", "success")
        core.save_accounts(self._accounts)
        self._emit_accounts()
        self._emit_stats()

    @Slot(int)
    def removeAccount(self, index):
        if 0 <= index < len(self._accounts):
            email = self._accounts[index]["email"]
            self._accounts.pop(index)
            self._status.pop(email, None)
            self._failed.discard(email)
            core.save_accounts(self._accounts)
            self._log("WARN", f"Đã xoá tài khoản {email}")
            self.toast.emit(f"Đã xoá {email}", "info")
            self._emit_accounts()
            self._emit_stats()

    @Slot(int)
    def testAccount(self, index):
        """Login + đọc trạng thái 1 tài khoản (nút Test Account)."""
        if not (0 <= index < len(self._accounts)):
            return
        acc = self._accounts[index]
        email = acc["email"]
        self._log("INFO", f"Test tài khoản {email}…")

        def run():
            try:
                st = core.today_status(email, acc["password"], proxy=acc.get("proxy", ""))
                self._status[email] = st
                self._failed.discard(email)
                self.accountVerified.emit(email, True, st["text"])
                self._log("SUCCESS", f"[{email}] {st['text']}")
                try:
                    self._log("INFO", f"[{email}] {self._online_leave_note(acc)}")
                except Exception as e:
                    self._log("WARN", f"[{email}] Không kiểm tra được đơn online: {e}")
                self.toast.emit(f"{email}: OK", "success")
            except Exception as e:
                self._failed.add(email)
                self._status[email] = {"text": "Lỗi: " + str(e)}
                self.accountVerified.emit(email, False, "Lỗi: " + str(e))
                self._log("ERROR", f"[{email}] {e}")
                self.toast.emit(f"{email}: {e}", "error")
            self._emit_status_only()
        self._pool.submit(run)

    def _online_leave_note(self, acc):
        """Text ngắn về đơn 'Làm online' hôm nay — hiện ở Test / CHECK STATUS."""
        if not acc.get("onlineIfApproved"):
            at = int(acc.get("attendanceType", 1) or 1)
            return (f"📝 Online-theo-đơn: tắt → hình thức cố định "
                    f"{core.ATTENDANCE_TYPE_NAMES.get(at, 'Văn phòng')} ({at})")
        res = core.online_leave_today(acc["email"], acc["password"], proxy=acc.get("proxy", ""))
        if res.get("approved"):
            return f"📝 Đơn hôm nay: {res['text']} → check-in sẽ chọn Online (5)"
        return f"📝 Đơn hôm nay: {res['text']} → check-in sẽ chọn Văn phòng (1)"

    def _emit_status_only(self):
        self._emit_stats()
        self._emit_accounts()

    @Slot(int, int)
    def setAccountOffice(self, index, office):
        if 0 <= index < len(self._accounts) and 0 <= office < len(self._offices):
            self._accounts[index]["office"] = office
            core.save_accounts(self._accounts)
            self._log("INFO", f"{self._accounts[index]['email']}: GPS → {self._offices[office][0]}")
            self._emit_accounts()

    @Slot(int, str)
    def setAccountPhoto(self, index, photo_dir):
        if 0 <= index < len(self._accounts):
            self._accounts[index]["photoDir"] = photo_dir
            core.save_accounts(self._accounts)
            n = len(core.list_photos(photo_dir))
            self._log("INFO", f"{self._accounts[index]['email']}: ảnh → {photo_dir} ({n} ảnh)")
            self._emit_accounts()

    @Slot(int, str)
    def runAccount(self, index, mode):
        """checkin | checkout | status cho 1 tài khoản (Attendance Center)."""
        if self._busy or not (0 <= index < len(self._accounts)):
            return
        acc = self._accounts[index]
        accounts = [acc]
        self._set_busy(True)
        offices = core.get_offices()
        self._log("INFO", f"{mode.upper()} [{acc['email']}]…")

        def run():
            t0 = time.time()
            try:
                if mode == "checkin":
                    ok, already, msg, photo, note = core.checkin_account(acc, offices)
                    if ok:
                        st = core.today_status(acc["email"], acc["password"], proxy=acc.get("proxy", ""))
                        self._status[acc["email"]] = st
                        self._failed.discard(acc["email"])
                        text = (("Đã chấm công hôm nay" if already else "Check-in OK")
                                + f" · ảnh {photo}"
                                + (f" · {note}" if note and note != "cố định" else ""))
                        self._log("SUCCESS", f"[{acc['email']}] {text}")
                        self.toast.emit(text, "success" if not already else "info")
                    else:
                        self._failed.add(acc["email"])
                        self._log("ERROR", f"[{acc['email']}] {msg}")
                        self.toast.emit(msg, "error")
                elif mode == "checkout":
                    ok, already, msg = core.checkout_account(acc)
                    if ok:
                        st = core.today_status(acc["email"], acc["password"], proxy=acc.get("proxy", ""))
                        self._status[acc["email"]] = st
                        self._failed.discard(acc["email"])
                        self._log("SUCCESS", f"[{acc['email']}] Check-out OK")
                        self.toast.emit("Check-out OK", "success")
                    else:
                        self._failed.add(acc["email"])
                        self._log("ERROR", f"[{acc['email']}] {msg}")
                        self.toast.emit(msg, "error")
                else:
                    st = core.today_status(acc["email"], acc["password"], proxy=acc.get("proxy", ""))
                    self._status[acc["email"]] = st
                    self._failed.discard(acc["email"])
                    self._log("SUCCESS", f"[{acc['email']}] {st['text']}")
                    try:
                        self._log("INFO", f"[{acc['email']}] {self._online_leave_note(acc)}")
                    except Exception as e:
                        self._log("WARN", f"[{acc['email']}] Không kiểm tra được đơn online: {e}")
                    self.toast.emit(st["text"], "info")
            except Exception as e:
                self._failed.add(acc["email"])
                self._log("ERROR", f"[{acc['email']}] {e}")
                self.toast.emit(str(e), "error")
            self._emit_stats()
            self._emit_accounts()
            self._set_busy(False)
        self._pool.submit(run)

    def _next_auto_text(self):
        """Mô tả lịch auto kế tiếp (theo account đầu tiên) — cho Dashboard/Settings."""
        try:
            if not self._accounts:
                return "Chưa có tài khoản"
            acc = self._accounts[0]
            ci = core.next_window_time(acc, "checkin")
            co = core.next_window_time(acc, "checkout")
            fmt = lambda d: d.strftime("%d/%m %H:%M") if d else "—"
            return f"Kế tiếp: check-in {fmt(ci)} · check-out {fmt(co)}"
        except Exception:
            return ""

    def _cloud_schedule_text(self):
        try:
            if not self._accounts:
                return "Chưa có tài khoản"
            a = self._accounts[0]
            mp = {"1": "T2", "2": "T3", "3": "T4", "4": "T5", "5": "T6", "6": "T7", "7": "CN"}
            parts = [x.strip() for x in str(a.get("days") or "").split(",") if x.strip()]
            dtxt = " ".join(mp.get(x, x) for x in parts) or "Mọi ngày"
            return (f"{dtxt} · {a.get('checkinFrom')}–{a.get('checkinTo')} / {a.get('checkoutFrom')}–{a.get('checkoutTo')}")
        except Exception:
            return ""

    # ─────────────────── Telegram notify ───────────────────

    def _tg(self, text):
        """Gửi Telegram nếu đã cấu hình (không bao giờ ném lỗi ra ngoài)."""
        try:
            t = (self._cfg.get("tgToken") or "").strip()
            c = str(self._cfg.get("tgChat") or "").strip()
            if t and c:
                core.tg_send(t, c, text)
        except Exception:
            pass

    @Slot(str, str)
    def saveTelegram(self, token, chat):
        token = (token or "").strip()
        chat = (chat or "").strip()
        if not token or not chat:
            self.toast.emit("Nhập đủ Telegram bot token + chat id", "error")
            return
        ok = core.tg_send(token, chat, "✅ MyVDCD: kết nối Telegram OK — thông báo auto sẽ gửi về đây")
        if not ok:
            self._log("ERROR", "Telegram: gửi thử thất bại — kiểm tra token/chat id (đã /start bot chưa?)")
            self.toast.emit("Telegram gửi thử thất bại — kiểm tra token/chat id", "error")
            return
        self._cfg["tgToken"] = token
        self._cfg["tgChat"] = chat
        core.save_config(self._cfg)
        self.settingsChanged.emit()
        self._log("SUCCESS", "Đã lưu Telegram bot + gửi tin thử ✓")
        self.toast.emit("Telegram OK ✓ — đã gửi tin thử", "success")

    # ─────────────────── watch: miss-window + quên checkout hôm qua ───────────────────

    def _watch_tick(self):
        try:
            now = datetime.now()
            hm = now.strftime("%H:%M")
            day = now.strftime("%Y-%m-%d")
            if not self._accounts or self._busy:
                return
            st_all = core.load_json(core.STATE_FILE, {})
            warned = st_all.get("warned") or {}
            todo = []
            for acc in self._accounts:
                email = acc.get("email", "")
                if not core.day_ok(acc.get("days", ""), now):
                    continue       # ngày nghỉ (vd Chủ nhật) — không cảnh báo oan
                w = warned.get(email) or {}
                if w.get("date") != day:
                    w = {"date": day}
                hm_min = core.hm_to_min(hm)
                if hm_min is not None and hm_min > (core.hm_to_min(acc.get("checkinTo")) or 0) and not w.get("ci"):
                    todo.append((acc, "ci"))
                if hm_min is not None and hm_min > (core.hm_to_min(acc.get("checkoutTo")) or 0) and not w.get("co"):
                    todo.append((acc, "co"))
                if hm_min is not None and hm_min >= 7 * 60 and not w.get("y"):
                    todo.append((acc, "y"))
                warned[email] = w
            if not todo:
                return
            if getattr(self, "_watch_running", False):
                return
            self._watch_running = True

            def run():
                msgs = []
                try:
                    for acc, kind in todo:
                        email = acc.get("email", "")
                        try:
                            if kind in ("ci", "co"):
                                st = core.today_status(email, acc["password"], proxy=acc.get("proxy", ""))
                                if kind == "ci" and not st.get("checkedIn"):
                                    msgs.append(f"⚠ {email}: CHƯA CHECK-IN hôm nay (khung {acc.get('checkinFrom')}–{acc.get('checkinTo')})")
                                if kind == "co" and st.get("checkedIn") and not st.get("checkedOut"):
                                    msgs.append(f"⚠ {email}: CHƯA CHECK-OUT hôm nay (khung {acc.get('checkoutFrom')}–{acc.get('checkoutTo')})")
                            else:
                                for d in core.yesterday_open_records(email, acc["password"], proxy=acc.get("proxy", "")):
                                    msgs.append(f"⚠ {email}: hôm qua ({d}) QUÊN CHECK-OUT — kiểm tra HRIS/giải trình")
                        except Exception:
                            pass
                    for acc, kind in todo:
                        st_all.setdefault("warned", {}).setdefault(acc.get("email", ""), {})[kind] = True
                    core.save_json(core.STATE_FILE, st_all)
                    if msgs:
                        for m in msgs:
                            self._log("WARN", m)
                        self.toast.emit(msgs[0] + (" …" if len(msgs) > 1 else ""), "warn")
                        self._tg("MyVDCD cảnh báo " + now.strftime("%H:%M %d/%m") + "\n" + "\n".join(msgs))
                finally:
                    self._watch_running = False

            self._pool.submit(run)
        except Exception:
            pass

    def _put_gh_secret(self, token, name, value):
        """PUT GitHub Actions secret (sealed box — cần pynacl)."""
        from nacl import public as _pub
        import base64 as _b64
        repo = self._cfg.get("ghRepo") or "quanguet0409/vdcd-tool"
        st, key = core.gh_request("GET", f"/repos/{repo}/actions/secrets/public-key", token)
        sealed = _pub.SealedBox(_pub.PublicKey(_b64.b64decode(key["key"]))).encrypt(value.encode("utf-8"))
        body = {"encrypted_value": _b64.b64encode(sealed).decode(), "key_id": key["key_id"]}
        core.gh_request("PUT", f"/repos/{repo}/actions/secrets/{name}", token, body)

    def _delete_gh_secret(self, token, name):
        """DELETE GitHub Actions secret (bỏ qua nếu secret chưa tồn tại)."""
        repo = self._cfg.get("ghRepo") or "quanguet0409/vdcd-tool"
        try:
            core.gh_request("DELETE", f"/repos/{repo}/actions/secrets/{name}", token)
        except RuntimeError as e:
            if "GitHub 404" not in str(e):
                raise

    def _cloud_push(self, token, accounts):
        """Đẩy danh sách accounts (đã lọc cờ ☁) lên GitHub secrets.
        Rỗng -> VDCD_ACCOUNTS_JSON = [] và xoá secret ảnh (cloud trống hẳn).
        Ảnh được thu nhỏ (≤480px, JPEG) để vừa giới hạn secret GitHub 48 KB."""
        gh = []
        for a in accounts:
            email = a["email"]
            gh.append({
                "email": email, "password": a.get("password", ""),
                "office": a.get("office", 0),
                "photoDir": f"MyVDCD/data/photos/{email}",
                "checkinFrom": a.get("checkinFrom", "07:30"),
                "checkinTo": a.get("checkinTo", "07:59"),
                "checkoutFrom": a.get("checkoutFrom", "18:00"),
                "checkoutTo": a.get("checkoutTo", "19:00"),
                "days": a.get("days", "1,2,3,4,5,6"),
                "auto": bool(a.get("auto", False)), "proxy": a.get("proxy", ""),
                "attendanceType": int(a.get("attendanceType", 1) or 1),
                "onlineIfApproved": bool(a.get("onlineIfApproved", False)),
            })
        self._put_gh_secret(token, "VDCD_ACCOUNTS_JSON", json.dumps(gh, ensure_ascii=False))
        nphotos = 0
        if gh:
            zraw, zb64, nphotos = _cloud_photos_zip(accounts)
            if zb64:
                self._put_gh_secret(token, "VDCD_PHOTOS_ZIP_B64", zb64)
            else:
                self._delete_gh_secret(token, "VDCD_PHOTOS_ZIP_B64")
        else:
            for name in ("VDCD_PHOTOS_ZIP_B64", "VDCD_PHOTO_B64"):
                self._delete_gh_secret(token, name)
        return gh, nphotos

    @Slot()
    def syncCloudAccounts(self):
        """Đẩy các tài khoản có cờ ☁ (cloud=True) + ảnh lên GitHub secrets.
        Không có tài khoản nào bật ☁ -> ghi đè VDCD_ACCOUNTS_JSON = [] (cloud trống)."""
        token = (self._cfg.get("ghToken") or "").strip()
        if not token:
            self.toast.emit("Chưa có GitHub token — Settings → GitHub Actions", "error")
            return
        accounts = [a for a in self._accounts if a.get("cloud")]
        self._log("INFO", f"☁ Đồng bộ lên cloud: {len(accounts)} tài khoản có cờ ☁" +
                  ("" if accounts else " — cloud sẽ trống (không tài khoản nào)"))

        def run():
            try:
                gh, nphotos = self._cloud_push(token, accounts)
                self._cfg["cloudSynced"] = {
                    "at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "emails": [a.get("email", "") for a in accounts],
                }
                core.save_config(self._cfg)
                if gh:
                    self._log("SUCCESS", f"☁ Đã đồng bộ {len(gh)} tài khoản + {nphotos} ảnh lên cloud ✓")
                    self.toast.emit(f"Đã đồng bộ {len(gh)} nick + {nphotos} ảnh lên cloud ✓", "success")
                else:
                    self._log("SUCCESS", "☁ Cloud đã trống — không tài khoản nào trên cloud ✓")
                    self.toast.emit("Đã xoá toàn bộ tài khoản trên cloud ✓", "success")
                self.settingsChanged.emit()
                self._emit_accounts()
            except Exception as e:
                self._log("ERROR", f"☁ Đồng bộ tài khoản lên cloud lỗi: {e}")
                self.toast.emit(f"Đồng bộ lỗi: {e}", "error")
        self._pool.submit(run)

    @Slot(str)
    def removeFromCloud(self, email):
        """Gỡ 1 tài khoản khỏi cloud: tắt cờ ☁ rồi đồng bộ lại ngay (secret + ảnh)."""
        email = (email or "").strip()
        idx = next((i for i, a in enumerate(self._accounts) if a.get("email") == email), -1)
        if idx < 0:
            self.toast.emit("Không tìm thấy tài khoản trong danh sách local", "error")
            return
        self._accounts[idx]["cloud"] = False
        core.save_accounts(self._accounts)
        self._emit_accounts()
        self._log("INFO", f"☁ Gỡ {email} khỏi cloud — đang đồng bộ lại…")
        self.toast.emit(f"Đã tắt cờ ☁ của {email} — đang đồng bộ lại cloud…", "info")
        self.syncCloudAccounts()

    @Slot()
    def checkCloud(self):
        """Kiểm tra THẬT xem cloud đang có tài khoản nào: dispatch workflow `attendance-info.yml`
        (chỉ đọc, không chấm công) rồi đọc log CLOUD_INFO / CLOUD_ACCOUNT trả về."""
        token = (self._cfg.get("ghToken") or "").strip()
        repo = self._cfg.get("ghRepo") or "quanguet0409/vdcd-tool"
        if not token:
            self.toast.emit("Chưa có GitHub token — Settings → GitHub Actions", "error")
            return
        if self._cloud_checking:
            return
        self._cloud_checking = True
        self.settingsChanged.emit()
        self._log("INFO", "☁ Kiểm tra tài khoản trên cloud (chỉ đọc)…")
        wf = "attendance-info.yml"

        def run():
            try:
                before = core.gh_latest_run(token, repo, wf)
                before_id = (before or {}).get("id")
                core.gh_dispatch(token, repo, wf, "main")
                new_run = None
                for _ in range(25):
                    time.sleep(3)
                    latest = core.gh_latest_run(token, repo, wf)
                    if latest and latest.get("id") != before_id:
                        new_run = latest
                        break
                if not new_run:
                    raise RuntimeError("đã dispatch nhưng chưa thấy run mới — thử lại hoặc mở tab Actions")
                rid = new_run["id"]
                done = False
                for _ in range(40):
                    time.sleep(3)
                    if core.gh_run(token, repo, rid).get("status") == "completed":
                        done = True
                        break
                if not done:
                    raise RuntimeError(f"run #{rid} chưa xong — thử lại sau")
                text = ""
                for _ in range(5):
                    try:
                        text = core.gh_run_logs(token, repo, rid)
                        if "CLOUD_INFO " in text:
                            break
                    except Exception:
                        pass
                    time.sleep(3)
                accounts = []
                seen_emails = set()
                for line in text.splitlines():
                    if "CLOUD_ACCOUNT " in line:
                        try:
                            item = json.loads(line.split("CLOUD_ACCOUNT ", 1)[1].strip())
                            em = item.get("email", "")
                            if em not in seen_emails:
                                seen_emails.add(em)
                                accounts.append(item)
                        except Exception:
                            pass
                self._cloud_info = accounts
                self._cloud_info_at = datetime.now().strftime("%H:%M %d/%m")
                self.cloudInfoChanged.emit()
                if accounts:
                    names = ", ".join(a.get("email", "?") for a in accounts)
                    self._log("SUCCESS", f"☁ Cloud THẬT đang có {len(accounts)} tài khoản: {names}")
                    self.toast.emit(f"Cloud đang có {len(accounts)} tài khoản", "success")
                else:
                    self._log("SUCCESS", "☁ Cloud THẬT đang trống — 0 tài khoản")
                    self.toast.emit("Cloud đang trống — không có tài khoản nào", "info")
            except Exception as e:
                self._log("ERROR", f"☁ Kiểm tra cloud lỗi: {e}")
                self.toast.emit(f"Kiểm tra cloud lỗi: {e}", "error")
            finally:
                self._cloud_checking = False
                self.settingsChanged.emit()
        self._pool.submit(run)

    @Slot()
    def cancelCloudRuns(self):
        """Hủy các tác vụ cloud đang chạy / đang xếp hàng (workflow attendance-*)."""
        token = (self._cfg.get("ghToken") or "").strip()
        repo = self._cfg.get("ghRepo") or "quanguet0409/vdcd-tool"
        if not token:
            self.toast.emit("Chưa có GitHub token — Settings → GitHub Actions", "error")
            return
        self._log("INFO", "☁ Tìm tác vụ cloud đang chạy…")

        def run():
            try:
                runs = core.gh_active_runs(token, repo)
                mine = [r for r in runs
                        if "attendance" in str(r.get("path") or "") or "MyVDCD" in str(r.get("name") or "")]
                if not mine:
                    self._log("INFO", "☁ Không có tác vụ cloud nào đang chạy")
                    self.toast.emit("Không có tác vụ cloud nào đang chạy", "info")
                    return
                n = 0
                for r in mine:
                    try:
                        core.gh_request("POST", f"/repos/{repo}/actions/runs/{r.get('id')}/cancel", token)
                        n += 1
                        self._log("WARN", f"☁ Đã hủy run #{r.get('id')} · {r.get('name', '')} · {r.get('status')}")
                    except Exception as e:
                        self._log("ERROR", f"☁ Không hủy được run #{r.get('id')}: {e}")
                self.toast.emit(f"Đã gửi lệnh hủy {n}/{len(mine)} tác vụ cloud",
                                "success" if n else "warn")
            except Exception as e:
                self._log("ERROR", f"☁ Hủy tác vụ cloud lỗi: {e}")
                self.toast.emit(f"Hủy tác vụ lỗi: {e}", "error")
        self._pool.submit(run)

    @Slot()
    def syncScheduleToCloud(self):
        """Đẩy khung giờ/ngày auto của account đầu lên repo (schedule.json) cho lịch cloud dùng."""
        token = (self._cfg.get("ghToken") or "").strip()
        repo = self._cfg.get("ghRepo") or "quanguet0409/vdcd-tool"
        if not token:
            self.toast.emit("Chưa có GitHub token — Settings → GitHub Actions", "error")
            return
        if not self._accounts:
            self.toast.emit("Chưa có tài khoản", "warn")
            return
        a = self._accounts[0]
        sch = {"days": a.get("days") or "1,2,3,4,5,6",
               "checkinFrom": a.get("checkinFrom") or "07:30",
               "checkinTo": a.get("checkinTo") or "07:59",
               "checkoutFrom": a.get("checkoutFrom") or "18:00",
               "checkoutTo": a.get("checkoutTo") or "19:00"}
        self._log("INFO", f"☁ Đẩy lịch lên cloud: {sch}")

        def run():
            import base64
            try:
                path = "schedule.json"
                sha = None
                try:
                    st, cur = core.gh_request("GET", f"/repos/{repo}/contents/{path}?ref=main", token)
                    sha = (cur or {}).get("sha")
                except Exception:
                    sha = None
                content = json.dumps(sch, ensure_ascii=False, indent=1)
                body = {"message": "schedule.json: cập nhật từ app",
                        "content": base64.b64encode(content.encode("utf-8")).decode(),
                        "branch": "main"}
                if sha:
                    body["sha"] = sha
                core.gh_request("PUT", f"/repos/{repo}/contents/{path}", token, body)
                self._log("SUCCESS", "☁ Đã đẩy lịch auto lên cloud (schedule.json) ✓")
                self.toast.emit("Đã đẩy lịch auto lên cloud ✓", "success")
                self.settingsChanged.emit()
            except Exception as e:
                self._log("ERROR", f"☁ Đẩy lịch lên cloud lỗi: {e}")
                self.toast.emit(f"Đẩy lịch lỗi: {e}", "error")
        self._pool.submit(run)

    # ─────────────────── GitHub Actions (cloud auto) ───────────────────

    @Slot(str, str)
    def saveGitHub(self, token, repo):
        """Lưu GitHub token + repo (token không bao giờ ghi log)."""
        token = (token or "").strip()
        repo = (repo or "").strip() or "quanguet0409/vdcd-tool"
        if not token:
            self.toast.emit("Chưa nhập GitHub token", "error")
            return
        try:
            core.gh_request("GET", f"/repos/{repo}", token)
        except Exception as e:
            self._log("ERROR", f"GitHub token/repo lỗi: {e}")
            self.toast.emit(f"Token/repo lỗi: {e}", "error")
            return
        self._cfg["ghToken"] = token
        self._cfg["ghRepo"] = repo
        core.save_config(self._cfg)
        self.settingsChanged.emit()
        self._log("SUCCESS", f"Đã lưu GitHub token · repo {repo}")
        self.toast.emit("Đã lưu GitHub token ✓", "success")

    @Slot(str)
    def cloudAuto(self, mode):
        """Mode: checkin | checkout — bấm 1 nút là chạy AUTO trên GitHub Actions (server miễn phí).
        Phát cloudState(phase, text) để UI hiện progress; lỗi ghi rõ step bị fail."""
        if mode not in ("checkin", "checkout"):
            return
        token = (self._cfg.get("ghToken") or "").strip()
        repo = self._cfg.get("ghRepo") or "quanguet0409/vdcd-tool"
        if not token:
            self.toast.emit("Chưa cấu hình GitHub token — vào Settings nhập trước", "error")
            self._log("WARN", "Cloud auto: chưa có GitHub token (Settings → GitHub Actions)")
            self.cloudState.emit("error", "Chưa có GitHub token — Settings → GitHub Actions")
            return
        wf = f"attendance-{mode}.yml"
        label = "AUTO CHECK-IN" if mode == "checkin" else "AUTO CHECK-OUT"
        self._log("INFO", f"☁ {label}: gửi lệnh lên GitHub Actions ({repo})…")
        self.cloudState.emit("dispatch", f"☁ {label}: đang gửi lệnh lên cloud…")

        def run():
            try:
                before = core.gh_latest_run(token, repo, wf)
                before_id = (before or {}).get("id")
                core.gh_dispatch(token, repo, wf, "main", {"force": "1"})
                self.toast.emit(f"Đã gửi lệnh {label} lên cloud (GitHub)", "info")
                self.cloudState.emit("queued", f"☁ {label}: đã dispatch — chờ GitHub nhận job…")
                new_run = None
                for _ in range(24):
                    time.sleep(4)
                    latest = core.gh_latest_run(token, repo, wf)
                    if latest and latest.get("id") != before_id:
                        new_run = latest
                        break
                if not new_run:
                    self._log("WARN", f"☁ {label}: đã dispatch nhưng chưa thấy run mới (mở trang Actions để xem)")
                    self.toast.emit("Đã dispatch — chưa thấy run mới, mở Actions để xem", "warn")
                    self.cloudState.emit("error", f"☁ {label}: đã dispatch nhưng chưa thấy run mới — mở Actions")
                    return
                rid = new_run["id"]
                url = new_run.get("html_url", "")
                self._log("INFO", f"☁ {label}: run #{rid} đang chạy trên GitHub…")
                self.cloudState.emit("running", f"☁ {label}: run #{rid} đang chạy trên cloud…")
                for _ in range(60):
                    r = core.gh_run(token, repo, rid)
                    st = r.get("status")
                    if st == "completed":
                        concl = r.get("conclusion")
                        if concl == "success":
                            self._log("SUCCESS", f"☁ {label} xong trên cloud ✓ {url}")
                            self.toast.emit(f"{label} xong trên cloud ✓", "success")
                            self.cloudState.emit("success", f"✓ {label} xong trên cloud · run #{rid}")
                            self._tg(f"✓ {label} xong trên cloud {datetime.now().strftime('%H:%M %d/%m')}\n{url}")
                        else:
                            # lấy step bị fail để "báo bug" rõ ràng
                            steps = []
                            try:
                                for job in core.gh_run_jobs(token, repo, rid):
                                    for stp in job.get("steps") or []:
                                        if stp.get("conclusion") == "failure":
                                            steps.append(stp.get("name", "?"))
                            except Exception:
                                pass
                            detail = (" · step lỗi: " + ", ".join(steps)) if steps else ""
                            self._log("ERROR", f"☁ {label} thất bại trên cloud ({concl}){detail} {url}")
                            self.toast.emit(f"{label} lỗi trên cloud ({concl}){detail}", "error")
                            self.cloudState.emit("failed",
                                f"✘ {label} lỗi trên cloud ({concl}){detail} — xem {url}")
                            self._tg(f"✘ {label} lỗi trên cloud ({concl}){detail} {datetime.now().strftime('%H:%M %d/%m')}\n{url}")
                        self._emit_stats()
                        self._emit_accounts()
                        self.settingsChanged.emit()
                        return
                    time.sleep(5)
                self._log("WARN", f"☁ {label}: run #{rid} chưa xong sau chờ — mở {url}")
                self.toast.emit("Run cloud vẫn đang chạy — mở Actions để xem", "warn")
                self.cloudState.emit("running", f"☁ {label}: run #{rid} vẫn đang chạy — mở Actions")
            except Exception as e:
                self._log("ERROR", f"☁ {label}: {e}")
                self.toast.emit(str(e), "error")
                self.cloudState.emit("error", f"✘ {label}: {e}")

        self._pool.submit(run)

    # ─────────────────── settings ───────────────────

    @Slot("QVariantMap")
    def saveSettings(self, data):
        if "fontScale" in data:
            try:
                self._cfg["fontScale"] = max(0.8, min(1.4, float(data["fontScale"])))
            except Exception:
                pass
        if "animations" in data:
            self._cfg["animations"] = bool(data["animations"])
        core.save_config(self._cfg)
        self.settingsChanged.emit()
        self._log("INFO", "Đã lưu settings")
        self.toast.emit("Đã lưu cài đặt", "success")

    @Slot(float, float)
    def saveCustomLocation(self, lat, lon):
        self._cfg["custom_lat"], self._cfg["custom_lon"] = float(lat), float(lon)
        core.save_config(self._cfg)
        self._offices = core.get_offices()
        self._emit_offices()
        self._log("SUCCESS", f"Đã lưu vị trí tùy chọn: {lat:.6f}, {lon:.6f}")
        self.toast.emit(f"Đã lưu vị trí {lat:.6f}, {lon:.6f}", "success")
        self.settingsChanged.emit()

    # ─────────────────── logs ───────────────────

    @Slot()
    def clearLogs(self):
        self._logs = []
        self.logsCleared.emit()
        self.logsChanged.emit()

    @Slot(result=str)
    def exportLogs(self):
        os.makedirs(core.DATA_DIR, exist_ok=True)
        path = os.path.join(core.DATA_DIR,
                            "logs-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".txt")
        with open(path, "w", encoding="utf-8") as f:
            for level, msg, ts in self._logs:
                f.write(f"[{ts}] {level:<7} {msg}\n")
        self.toast.emit("Đã export log: " + os.path.basename(path), "success")
        return path

    # ─────────────────── auto scheduler ───────────────────

    def _auto_tick(self):
        if self._batch_running:
            return
        try:
            offices = core.get_offices()
            due = []
            for acc in self._accounts:
                for kind in core.auto_pending(acc, offices):
                    due.append((acc, kind))
            if due:
                self._run_auto(due, offices)
            self.autoTick.emit()
        except Exception:
            self._log("ERROR", "auto tick: " + traceback.format_exc(limit=1))

    def _run_auto(self, due, offices):
        if self._busy:
            return
        self._set_busy(True)
        hm = datetime.now().strftime("%H:%M")
        self._log("INFO", f"AUTO {hm}: {len(due)} tác vụ đến giờ")

        def run():
            from concurrent.futures import ThreadPoolExecutor
            def one(item):
                acc, kind = item
                try:
                    if kind == "checkin":
                        ok, already, msg, photo, _note = core.checkin_account(acc, offices)
                    else:
                        ok, already, msg = core.checkout_account(acc)
                        photo = ""
                    if ok:
                        core.mark_auto_done(acc["email"], kind)
                        try:
                            self._status[acc["email"]] = core.today_status(acc["email"], acc["password"], proxy=acc.get("proxy", ""))
                        except Exception:
                            pass
                        self._failed.discard(acc["email"])
                        return acc["email"], True, f"AUTO {kind} OK" + (f" · {photo}" if photo else ""), 0
                    return acc["email"], False, msg, 0
                except Exception as e:
                    return acc["email"], False, str(e), 0

            auto_res = []
            with ThreadPoolExecutor(max_workers=min(4, len(due))) as ex:
                for email, ok, msg, ms in ex.map(one, due):
                    self.batchRow.emit(email, "success" if ok else "failed", msg, ms)
                    self._log("SUCCESS" if ok else "ERROR", f"[{email}] {msg}")
                    auto_res.append(("✓" if ok else "✘") + f" {email}: {msg}")
            if auto_res:
                self._tg(f"AUTO (app) {datetime.now().strftime('%H:%M %d/%m')}\n" + "\n".join(auto_res))
            self._emit_stats()
            self._emit_accounts()
            self._set_busy(False)
            okc = sum(1 for d in due if d)
            self.toast.emit("Auto chạy xong", "success")
        self._pool.submit(run)
