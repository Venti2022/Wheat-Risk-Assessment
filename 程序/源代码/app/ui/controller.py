"""应用控制器：登录窗口 ↔ 主窗口的生命周期与数据装载。"""

from __future__ import annotations

import json

from PySide6.QtCore import QObject
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from .. import config
from .login_window import LoginWindow
from .main_window import MainWindow


def load_summary() -> dict:
    path = config.resource_path("app", "data", "model_summary.json")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def center_on_screen(window) -> None:
    screen = QGuiApplication.primaryScreen()
    if screen is None:
        return
    available = screen.availableGeometry()
    geometry = window.frameGeometry()
    window.move(available.center() - geometry.center())


class AppController(QObject):
    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        self.summary = load_summary()
        self.main: MainWindow | None = None

        self.login = LoginWindow()
        self.login.login_succeeded.connect(self._on_login)

    def start(self) -> None:
        center_on_screen(self.login)
        self.login.show()

    def _on_login(self, user: dict) -> None:
        self.main = MainWindow(user, self.summary)
        self.main.logout_requested.connect(self._on_logout)
        center_on_screen(self.main)
        self.main.show()
        self.login.hide()

    def _on_logout(self) -> None:
        # 先亮出登录窗口，再关主窗口，避免"最后一个窗口关闭"触发退出
        self.login.reset()
        center_on_screen(self.login)
        self.login.show()
        if self.main is not None:
            self.main.close()
            self.main.deleteLater()
            self.main = None
