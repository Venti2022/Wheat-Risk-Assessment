"""三国小麦产量与价格预测系统 —— 程序入口。

Windows 桌面程序：本地 SQLite 账户体系 + 每用户独立数据目录。
开发阶段用 `python run.py` 启动；交付时用 PyInstaller 打包为单个 exe。
"""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import QApplication

from app import config
from app.core import db
from app.ui.controller import AppController
from app.ui.theme import apply_theme


def _build_app() -> QApplication:
    # 高分屏缩放：保留小数倍，避免 125% 缩放下 UI 发糊
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName(config.APP_TITLE)
    app.setOrganizationName(config.ORG)
    app.setApplicationVersion(config.APP_VERSION)
    app.setStyle("Fusion")
    app.setFont(QFont("Microsoft YaHei UI", 10))
    apply_theme(app)
    return app


def main() -> int:
    # 自检模式：验证数据库、内置数据与依赖是否随 exe 正常打包（不建窗口）
    if "--selftest" in sys.argv:
        from app.ui.controller import load_summary

        db.init_db()
        summary = load_summary()
        countries = sum(1 for _ in config.data_root().glob("users"))
        print(
            "selftest ok",
            config.APP_VERSION,
            "price_forecast=", len(summary.get("price", {}).get("forecast", [])),
            "user_dirs=", countries,
            "data_root=", config.data_root(),
        )
        return 0

    app = _build_app()
    db.init_db()

    # 界面自检：验证 Qt 平台插件与字体可用（窗口不显示，秒退）
    if "--selftest-gui" in sys.argv:
        from app.ui.login_window import LoginWindow

        window = LoginWindow()
        window.resize(900, 560)
        app.processEvents()
        print("gui selftest ok", window.width(), "x", window.height())
        return 0

    controller = AppController(app)
    controller.start()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
