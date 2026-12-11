"""账户设置页：账户信息、本地数据目录、危险操作与关于。"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ... import config
from ...core import auth, store
from ..widgets import Pill
from .base import Page, make_card


class _PasswordDialog(QDialog):
    """校验原密码后修改密码；新密码至少与注册时同样长。"""

    def __init__(self, user: dict, parent: QWidget | None = None):
        super().__init__(parent)
        self.user = user
        self.setWindowTitle("修改密码")
        self.setMinimumWidth(340)

        form = QFormLayout(self)
        self.old_edit = QLineEdit()
        self.old_edit.setEchoMode(QLineEdit.Password)
        self.new_edit = QLineEdit()
        self.new_edit.setEchoMode(QLineEdit.Password)
        self.confirm_edit = QLineEdit()
        self.confirm_edit.setEchoMode(QLineEdit.Password)
        form.addRow("原密码", self.old_edit)
        form.addRow("新密码", self.new_edit)
        form.addRow("确认新密码", self.confirm_edit)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("保存")
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def _save(self) -> None:
        new_password = self.new_edit.text()
        if new_password != self.confirm_edit.text():
            QMessageBox.warning(self, "修改密码", "两次输入的新密码不一致。")
            return
        try:
            auth.change_password(self.user["id"], self.old_edit.text(), new_password)
        except auth.AuthError as error:
            QMessageBox.warning(self, "修改密码", str(error))
            return
        QMessageBox.information(self, "修改密码", "密码已更新，下次登录请用新密码。")
        self.accept()


def _field_name(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("Caption")
    label.setMinimumWidth(76)
    return label


def _field_value(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("H3")
    label.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return label


class SettingsPage(Page):
    data_cleared = Signal()

    def __init__(self, user: dict, parent: QWidget | None = None):
        super().__init__(parent)
        self.user = user
        self._build()

    def _build(self) -> None:
        account = make_card("账户信息", "账户与数据只保存在这台电脑上")
        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(12)
        rows = [
            ("用户名", self.user.get("username", "—")),
            ("昵称", self.user.get("display_name", "—")),
            ("注册时间", self.user.get("created_at", "—")),
            ("最近登录", self.user.get("last_login_at") or "本次为首次登录"),
        ]
        for index, (name, value) in enumerate(rows):
            grid.addWidget(_field_name(name), index, 0)
            grid.addWidget(_field_value(value), index, 1)
        grid.setColumnStretch(1, 1)

        holder = QWidget()
        holder.setLayout(grid)
        account.body.addWidget(holder)

        actions = QHBoxLayout()
        change_pwd = QPushButton("修改密码")
        change_pwd.setObjectName("Ghost")
        change_pwd.clicked.connect(self._change_password)
        actions.addWidget(change_pwd)
        actions.addStretch(1)
        account.body.addLayout(actions)
        self.vbox.addWidget(account)

        storage = make_card("数据存储", "每个账户一个独立目录，互不可见")
        path_row = QHBoxLayout()
        path_label = QLabel(str(config.data_root()))
        path_label.setObjectName("Caption")
        path_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        path_row.addWidget(path_label, 1)
        open_btn = QPushButton("打开目录")
        open_btn.setObjectName("Ghost")
        open_btn.clicked.connect(self._open_data_dir)
        path_row.addWidget(open_btn)
        storage.body.addLayout(path_row)

        detail = QLabel(
            f"账户库：{Path(config.data_root()) / 'app.db'}；"
            f"个人工作目录：{Path(config.data_root()) / 'users' / ('u' + str(self.user.get('id', 0)))}"
        )
        detail.setObjectName("Caption")
        detail.setWordWrap(True)
        storage.body.addWidget(detail)
        self.vbox.addWidget(storage)

        danger = make_card("数据管理", "危险操作")
        row = QHBoxLayout()
        self.clear_btn = QPushButton("清空我的预测数据")
        self.clear_btn.setObjectName("Ghost")
        self.clear_btn.setToolTip("删除本账户导入的产量/价格数据、模型选择、导出文件与预测记录")
        self.clear_btn.clicked.connect(self._clear_data)
        row.addWidget(self.clear_btn)
        row.addStretch(1)
        row.addWidget(Pill("仅影响当前账户", "grey"))
        danger.body.addLayout(row)

        self.clear_status = QLabel("只清空本账户，其他账户与程序本身不受影响。")
        self.clear_status.setObjectName("Caption")
        self.clear_status.setWordWrap(True)
        danger.body.addWidget(self.clear_status)
        self.vbox.addWidget(danger)

        about = make_card("关于")
        text = QLabel(
            f"{config.APP_TITLE}  v{config.APP_VERSION}\n"
            f"{config.COURSE} · 课程设计 · 北京工业大学\n"
            "技术栈：Python 3.12 · PySide6 · SQLite · PyInstaller（桌面 exe）"
        )
        text.setObjectName("Caption")
        text.setWordWrap(True)
        about.body.addWidget(text)
        self.vbox.addWidget(about)
        self.vbox.addStretch(1)

    def _change_password(self) -> None:
        dialog = _PasswordDialog(self.user, self)
        dialog.exec()

    def _clear_data(self) -> None:
        uid = self.user.get("id", 0)
        datasets = store.list_production(uid)
        has_price = store.has_price(uid)
        if not datasets and not has_price:
            self.clear_status.setText("本账户目前没有可清空的数据。")
            return

        names = "、".join(datasets) or "无"
        price_text = "有" if has_price else "无"
        answer = QMessageBox.question(
            self,
            "清空本账户数据",
            "将删除本账户的：\n"
            f"· 产量数据：{names}\n"
            f"· 价格数据：{price_text}\n"
            "· 模型选择、导出文件、预测记录\n\n"
            "账户本身会保留，确定继续吗？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return

        info = store.clear_user_data(uid)
        self.clear_status.setText(
            f"已清空 {info['datasets']} 份导入数据、{info['exports']} 个导出文件；"
            "可以重新导入数据再算。"
        )
        self.data_cleared.emit()

    def _open_data_dir(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(config.data_root())))
