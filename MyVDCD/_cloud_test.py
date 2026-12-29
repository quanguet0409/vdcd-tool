# Test bridge cloudAuto("checkin") end-to-end (dispatch -> poll -> toast) without GUI
import os, sys, time, json
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
BASE = r"C:\Users\Q\vdcd-checkin\MyVDCD"
os.chdir(BASE); sys.path.insert(0, BASE)
from PySide6.QtCore import QCoreApplication
from bridge.app_bridge import AppBridge

app = QCoreApplication(sys.argv)
b = AppBridge()
logs, toasts = [], []
b.logLine.connect(lambda lv, m: logs.append((lv, m)))
b.toast.connect(lambda m, k: toasts.append((k, m)))

b.cloudAuto("checkin")
end = time.time() + 150
while time.time() < end:
    app.processEvents()
    if any("xong trên cloud" in m or "thất bại trên cloud" in m or "chưa thấy run" in m for lv, m in logs):
        break
    time.sleep(0.05)

print("TOASTS:", json.dumps(toasts, ensure_ascii=False))
print("LOGS:")
for lv, m in logs:
    print("  ", lv, "|", m)
