"""登录 / 注册窗口（同一窗口内切换两种表单）。"""

from __future__ import annotations

import json

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .. import config
from ..core import auth
from . import icons
from .widgets import FramelessWindow, window_button

WINDOW_SIZE = (900, 560)


def _read_prefs() -> dict:
    try:
        return json.loads(config.prefs_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _write_prefs(data: dict) -> None:
    try:
        config.prefs_path().write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except OSError:
        pass


def _label(text: str, name: str = "") -> QLabel:
    label = QLabel(text)
    if name:
        label.setObjectName(name)
    return label


class LoginWindow(FramelessWindow):
    login_succeeded = Signal(dict)

    def __init__(self) -> None:
        super().__init__(WINDOW_SIZE)
        self.setWindowTitle(config.APP_TITLE)
        self.setWindowIcon(icons.app_icon())

        layout = QHBoxLayout(self.frame)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._build_brand(), 0)
        layout.addWidget(self._build_form_side(), 1)

        self._restore_username()

    # ------------------------------------------------------------------ 左侧品牌区
    def _build_brand(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("BrandPanel")
        panel.setFixedWidth(348)

        column = QVBoxLayout(panel)
        column.setContentsMargins(34, 32, 30, 26)
        column.setSpacing(0)

        top = QHBoxLayout()
        top.setSpacing(10)
        mark = _label("麦", "BrandMark")
        mark.setFixedSize(38, 38)
        mark.setAlignment(Qt.AlignCenter)
        name_col = QVBoxLayout()
        name_col.setSpacing(1)
        eng = _label("WHEAT FORECAST", "BrandEng")
        eng.setFont(self._spaced_font(eng.font(), 1.4))
        cn = _label("三国小麦预测", "BrandSmall")
        name_col.addWidget(eng)
        name_col.addWidget(cn)
        top.addWidget(mark, 0, Qt.AlignVCenter)
        top.addLayout(name_col, 1)
        column.addLayout(top)

        column.addSpacing(56)
        column.addWidget(_label("三国小麦", "BrandTitle"))
        column.addWidget(_label("产量与价格预测", "BrandTitle"))
        column.addSpacing(12)
        subtitle = _label("误差理论与数据处理 · 课程设计", "BrandSub")
        column.addWidget(subtitle)

        column.addSpacing(46)
        for text in (
            "三国面板数据 · 1986–2025",
            "最小二乘回归 · 误差分析",
            "本地账户 · 数据互不干扰",
        ):
            row = QHBoxLayout()
            row.setSpacing(9)
            dot = _label("", "BrandDot")
            dot.setFixedSize(5, 5)
            row.addWidget(dot, 0, Qt.AlignVCenter)
            row.addWidget(_label(text, "BrandBullet"), 1)
            column.addLayout(row)
            column.addSpacing(11)

        column.addStretch(1)
        column.addWidget(_label("北京工业大学 · 信息科学与技术学院", "BrandFoot"))
        column.addSpacing(4)
        column.addWidget(_label(f"本地版 v{config.APP_VERSION}", "BrandFoot"))
        return panel

    # ------------------------------------------------------------------ 右侧表单区
    def _build_form_side(self) -> QWidget:
        side = QWidget()
        column = QVBoxLayout(side)
        column.setContentsMargins(48, 18, 48, 28)
        column.setSpacing(0)

        top = QHBoxLayout()
        top.addStretch(1)
        close = window_button("✕", "CloseBtn")
        close.clicked.connect(self.close)
        top.addWidget(close)
        column.addLayout(top)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_login_page())
        self.stack.addWidget(self._build_register_page())
        column.addWidget(self.stack, 1)
        return side

    def _build_login_page(self) -> QWidget:
        page = QWidget()
        column = QVBoxLayout(page)
        column.setContentsMargins(0, 30, 0, 0)
        column.setSpacing(0)

        column.addWidget(_label("欢迎回来", "LoginTitle"))
        column.addSpacing(7)
        column.addWidget(_label("登录本地账户，继续你的预测工作", "Sub"))
        column.addSpacing(28)

        self.login_user, user_box = self._field("账号", "请输入用户名")
        self.login_pwd, pwd_box = self._field("密码", "请输入密码", password=True)
        column.addWidget(user_box)
        column.addSpacing(14)
        column.addWidget(pwd_box)

        options = QHBoxLayout()
        options.setContentsMargins(0, 12, 0, 0)
        self.remember = QCheckBox("记住账号")
        self.remember.setChecked(True)
        options.addWidget(self.remember)
        options.addStretch(1)
        column.addLayout(options)

        column.addSpacing(8)
        self.login_msg = _label("", "Error")
        self.login_msg.setMinimumHeight(18)
        column.addWidget(self.login_msg)

        self.login_btn = QPushButton("登 录")
        self.login_btn.setObjectName("Primary")
        self.login_btn.setFixedHeight(44)
        self.login_btn.setCursor(Qt.PointingHandCursor)
        self.login_btn.clicked.connect(self._do_login)
        column.addWidget(self.login_btn)

        column.addStretch(1)
        bottom = QHBoxLayout()
        bottom.setSpacing(2)
        bottom.addStretch(1)
        bottom.addWidget(_label("还没有账户？", "Sub"))
        register_link = QPushButton("立即注册")
        register_link.setObjectName("Link")
        register_link.setCursor(Qt.PointingHandCursor)
        register_link.clicked.connect(self.show_register)
        bottom.addWidget(register_link)
        bottom.addStretch(1)
        column.addLayout(bottom)

        self.login_pwd.returnPressed.connect(self._do_login)
        self.login_user.returnPressed.connect(lambda: self.login_pwd.setFocus())
        return page

    def _build_register_page(self) -> QWidget:
        page = QWidget()
        column = QVBoxLayout(page)
        column.setContentsMargins(0, 30, 0, 0)
        column.setSpacing(0)

        column.addWidget(_label("创建本地账户", "LoginTitle"))
        column.addSpacing(7)
        column.addWidget(_label("账户与预测记录只保存在这台电脑上", "Sub"))
        column.addSpacing(24)

        self.reg_user, user_box = self._field("用户名", "3–20 位字母、数字、下划线或中文")
        self.reg_name, name_box = self._field("昵称（可选）", "用于界面显示")
        self.reg_pwd, pwd_box = self._field("密码", "至少 6 位", password=True)
        self.reg_pwd2, pwd2_box = self._field("确认密码", "再输入一次")
        column.addWidget(user_box)
        column.addSpacing(11)
        column.addWidget(name_box)
        column.addSpacing(11)
        column.addWidget(pwd_box)
        column.addSpacing(11)
        column.addWidget(pwd2_box)

        column.addSpacing(8)
        self.reg_msg = _label("", "Error")
        self.reg_msg.setMinimumHeight(18)
        column.addWidget(self.reg_msg)

        self.reg_btn = QPushButton("注 册")
        self.reg_btn.setObjectName("Primary")
        self.reg_btn.setFixedHeight(44)
        self.reg_btn.setCursor(Qt.PointingHandCursor)
        self.reg_btn.clicked.connect(self._do_register)
        column.addWidget(self.reg_btn)

        column.addStretch(1)
        bottom = QHBoxLayout()
        bottom.setSpacing(2)
        bottom.addStretch(1)
        bottom.addWidget(_label("已有账户？", "Sub"))
        back_link = QPushButton("返回登录")
        back_link.setObjectName("Link")
        back_link.setCursor(Qt.PointingHandCursor)
        back_link.clicked.connect(self.show_login)
        bottom.addWidget(back_link)
        bottom.addStretch(1)
        column.addLayout(bottom)

        self.reg_pwd2.returnPressed.connect(self._do_register)
        return page

    # ------------------------------------------------------------------ 工具
    @staticmethod
    def _spaced_font(font: QFont, spacing: float) -> QFont:
        result = QFont(font)
        result.setLetterSpacing(QFont.AbsoluteSpacing, spacing)
        return result

    @staticmethod
    def _field(
        title: str, placeholder: str, password: bool = False
    ) -> tuple[QLineEdit, QWidget]:
        box = QWidget()
        column = QVBoxLayout(box)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(6)
        label = QLabel(title)
        label.setObjectName("FieldLabel")
        edit = QLineEdit()
        edit.setPlaceholderText(placeholder)
        edit.setMinimumHeight(42)
        if password:
            edit.setEchoMode(QLineEdit.Password)
        column.addWidget(label)
        column.addWidget(edit)
        return edit, box

    def _set_msg(self, label: QLabel, text: str, ok: bool = False) -> None:
        label.setObjectName("Success" if ok else "Error")
        label.setText(text)
        # 对象名变化后需要重新套用样式
        label.style().unpolish(label)
        label.style().polish(label)

    # ------------------------------------------------------------------ 行为
    def _restore_username(self) -> None:
        prefs = _read_prefs()
        self.remember.setChecked(bool(prefs.get("remember", True)))
        username = str(prefs.get("last_username", "") or "")
        if username and prefs.get("remember", True):
            self.login_user.setText(username)
            self.login_pwd.setFocus()
        else:
            self.login_user.setFocus()

    def reset(self) -> None:
        self.login_pwd.clear()
        self.login_msg.clear()
        self.reg_msg.clear()
        self.reg_pwd.clear()
        self.reg_pwd2.clear()
        self.stack.setCurrentIndex(0)
        self._restore_username()

    def show_register(self) -> None:
        self.reg_msg.clear()
        self.stack.setCurrentIndex(1)
        self.reg_user.setFocus()

    def show_login(self) -> None:
        self.login_msg.clear()
        self.stack.setCurrentIndex(0)
        self._restore_username()

    def _do_login(self) -> None:
        username = self.login_user.text().strip()
        password = self.login_pwd.text()
        try:
            user = auth.login(username, password)
        except auth.AuthError as exc:
            self._set_msg(self.login_msg, str(exc))
            self.login_pwd.selectAll()
            self.login_pwd.setFocus()
            return
        except Exception as exc:  # 数据库异常等
            self._set_msg(self.login_msg, f"登录失败：{exc}")
            return

        if self.remember.isChecked():
            _write_prefs({"remember": True, "last_username": user["username"]})
        else:
            _write_prefs({"remember": False})
        self.login_msg.clear()
        self.login_pwd.clear()
        self.login_succeeded.emit(user)

    def _do_register(self) -> None:
        username = self.reg_user.text().strip()
        display_name = self.reg_name.text().strip()
        password = self.reg_pwd.text()
        confirm = self.reg_pwd2.text()

        if password != confirm:
            self._set_msg(self.reg_msg, "两次输入的密码不一致")
            return
        try:
            user = auth.register(username, password, display_name)
        except auth.AuthError as exc:
            self._set_msg(self.reg_msg, str(exc))
            return
        except Exception as exc:
            self._set_msg(self.reg_msg, f"注册失败：{exc}")
            return

        self.reg_pwd.clear()
        self.reg_pwd2.clear()
        self.login_user.setText(user["username"])
        self.stack.setCurrentIndex(0)
        self._set_msg(self.login_msg, "注册成功，请使用新账户登录", ok=True)
        self.login_pwd.setFocus()
