"""主窗口：左侧导航 + 顶部页头 + 六个功能页。"""

from __future__ import annotations

import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .. import config
from . import icons
from .pages.errors import ErrorsPage
from .pages.overview import OverviewPage
from .pages.price import PricePage
from .pages.production import ProductionPage
from .pages.report import ReportPage
from .pages.settings import SettingsPage
from .widgets import DragArea, FramelessWindow, NavButton, Pill, window_button


def _fit_window_size() -> tuple[int, int]:
    width, height = 1260, 800
    if os.environ.get("WHEATAPP_SHOT") == "1":
        return width, height
    screen = QGuiApplication.primaryScreen()
    if screen is not None:
        available = screen.availableGeometry()
        width = min(width, max(1080, available.width() - 60))
        height = min(height, max(660, available.height() - 60))
    return width, height


class MainWindow(FramelessWindow):
    logout_requested = Signal()

    NAV_ITEMS = [
        ("overview", "数据总览", "grid", "本账户数据与价格预测"),
        ("production", "产量预测", "bars", "导入本账户数据 · 候选模型对比与采用"),
        ("price", "价格预测", "line", "月度出口单价 · 12 步递推与预测区间"),
        ("errors", "误差分析", "target", "六项检验 · 不确定度 · 供给风险"),
        ("report", "数据导出", "doc", "把当前结果导出为 CSV"),
        ("settings", "账户设置", "gear", "账户信息与本地数据存储"),
    ]

    def __init__(self, user: dict, summary: dict):
        super().__init__(_fit_window_size())
        self.user = user
        self.summary = summary
        self.setWindowTitle(f"{config.APP_TITLE} — {user['display_name']}")
        self.setWindowIcon(icons.app_icon())

        layout = QHBoxLayout(self.frame)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._build_sidebar(), 0)

        right = QWidget()
        right_column = QVBoxLayout(right)
        right_column.setContentsMargins(0, 0, 0, 0)
        right_column.setSpacing(0)
        right_column.addWidget(self._build_header())
        right_column.addWidget(self._build_pages(), 1)
        layout.addWidget(right, 1)

        self._select("overview")

    # ------------------------------------------------------------------ 侧边栏
    def _build_sidebar(self) -> QWidget:
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(226)

        column = QVBoxLayout(sidebar)
        column.setContentsMargins(14, 22, 14, 18)
        column.setSpacing(0)

        brand = QHBoxLayout()
        brand.setSpacing(10)
        mark = QLabel("麦")
        mark.setObjectName("BrandMarkSmall")
        mark.setFixedSize(32, 32)
        mark.setAlignment(Qt.AlignCenter)
        text_col = QVBoxLayout()
        text_col.setSpacing(0)
        title = QLabel("小麦预测系统")
        title.setObjectName("SidebarName")
        title.setStyleSheet("")  # 使用 QSS 中的 SidebarName
        sub = QLabel("WHEAT FORECAST")
        sub.setObjectName("BrandEng")
        text_col.addWidget(title)
        text_col.addWidget(sub)
        brand.addWidget(mark, 0, Qt.AlignVCenter)
        brand.addLayout(text_col, 1)
        column.addLayout(brand)

        column.addSpacing(26)
        section = QLabel("工作台")
        section.setObjectName("SidebarSection")
        column.addWidget(section)
        column.addSpacing(8)

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        self._nav_buttons: dict[str, NavButton] = {}
        for key, text, icon, _subtitle in self.NAV_ITEMS:
            button = NavButton(text, icon)
            button.clicked.connect(lambda _checked=False, k=key: self._select(k))
            self._nav_group.addButton(button)
            self._nav_buttons[key] = button
            column.addWidget(button)
            column.addSpacing(2)

        column.addStretch(1)
        divider = QFrame()
        divider.setObjectName("SidebarDivider")
        divider.setFixedHeight(1)
        column.addWidget(divider)
        column.addSpacing(12)

        user_row = QHBoxLayout()
        user_row.setSpacing(9)
        avatar = QLabel((self.user["display_name"] or self.user["username"])[:1])
        avatar.setObjectName("Avatar")
        avatar.setFixedSize(32, 32)
        avatar.setAlignment(Qt.AlignCenter)
        user_text = QVBoxLayout()
        user_text.setSpacing(1)
        name = QLabel(self.user["display_name"])
        name.setObjectName("SidebarName")
        account = QLabel(f"@{self.user['username']}")
        account.setObjectName("SidebarSub")
        user_text.addWidget(name)
        user_text.addWidget(account)
        logout = QPushButton()
        logout.setObjectName("WindowBtn")
        logout.setIcon(icons.nav_icon("exit", "#9FB9AB", 16))
        logout.setFixedSize(28, 28)
        logout.setCursor(Qt.PointingHandCursor)
        logout.setToolTip("退出登录")
        logout.clicked.connect(self._logout)
        user_row.addWidget(avatar, 0, Qt.AlignVCenter)
        user_row.addLayout(user_text, 1)
        user_row.addWidget(logout, 0, Qt.AlignVCenter)
        column.addLayout(user_row)
        return sidebar

    # ------------------------------------------------------------------ 页头
    def _build_header(self) -> QWidget:
        header = DragArea()
        header.setFixedHeight(66)
        row = QHBoxLayout(header)
        row.setContentsMargins(26, 10, 18, 6)
        row.setSpacing(12)

        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        self.header_title = QLabel("数据总览")
        self.header_title.setObjectName("H1")
        self.header_subtitle = QLabel("三国模型与预测结果一览")
        self.header_subtitle.setObjectName("Sub")
        title_col.addWidget(self.header_title)
        title_col.addWidget(self.header_subtitle)
        row.addLayout(title_col, 1)

        row.addWidget(Pill("数据截至 2026-10", "neutral"), 0, Qt.AlignVCenter)
        row.addSpacing(4)

        minimize = window_button("—")
        minimize.setToolTip("最小化")
        minimize.clicked.connect(self.showMinimized)
        close = window_button("✕", "CloseBtn")
        close.setToolTip("关闭")
        close.clicked.connect(self.close)
        row.addWidget(minimize)
        row.addWidget(close)
        return header

    # ------------------------------------------------------------------ 页面
    def _build_pages(self) -> QWidget:
        self.stack = QStackedWidget()
        self.pages = {
            "overview": OverviewPage(self.user),
            "production": ProductionPage(self.user, self.summary),
            "price": PricePage(self.user, self.summary),
            "errors": ErrorsPage(self.user, self.summary),
            "report": ReportPage(self.user, self.summary),
            "settings": SettingsPage(self.user),
        }
        for key, _text, _icon, _sub in self.NAV_ITEMS:
            self.stack.addWidget(self.pages[key])
        self.pages["settings"].data_cleared.connect(self._on_data_cleared)
        return self.stack

    def _on_data_cleared(self) -> None:
        for key, page in self.pages.items():
            if key == "settings":
                continue
            reload = getattr(page, "reload", None)
            if callable(reload):
                reload()

    def _select(self, key: str) -> None:
        page = self.pages[key]
        reload = getattr(page, "reload", None)
        if callable(reload):
            reload()
        self.stack.setCurrentWidget(page)
        self._nav_buttons[key].setChecked(True)
        for nav_key, _text, _icon, subtitle in self.NAV_ITEMS:
            if nav_key == key:
                self.header_title.setText(_text)
                self.header_subtitle.setText(subtitle)
                break

    def _logout(self) -> None:
        self.logout_requested.emit()
