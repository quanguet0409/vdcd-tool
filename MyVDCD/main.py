#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MyVDCD 2.0 — Premium Enterprise Desktop UI (PySide6 + Qt Quick/QML)."""

import os
import sys

from PySide6.QtCore import QUrl, Qt
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

BASE_DIR = os.path.dirname(os.path.abspath(sys.argv[0] if getattr(sys, "frozen", False) else __file__))
if getattr(sys, "frozen", False):
    BASE_DIR = getattr(sys, "_MEIPASS", BASE_DIR)
sys.path.insert(0, BASE_DIR)

from bridge.app_bridge import AppBridge  # noqa: E402


def main():
    if "--selftest-nacl" in sys.argv:
        from nacl import public  # noqa
        print("nacl OK")
        return
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QGuiApplication(sys.argv)
    app.setApplicationName("MyVDCD")
    app.setOrganizationName("MyVDCD")
    app.setFont(QFont("Segoe UI", 10))

    engine = QQmlApplicationEngine()
    bridge = AppBridge()
    engine.rootContext().setContextProperty("bridge", bridge)
    engine.load(QUrl.fromLocalFile(os.path.join(BASE_DIR, "qml", "Main.qml")))
    if not engine.rootObjects():
        sys.exit(1)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
