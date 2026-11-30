"""页面基类与少量排版辅助函数。"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..widgets import Card, card_head


class Page(QScrollArea):
    """带统一内边距、可纵向滚动的页面容器。"""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.viewport().setAutoFillBackground(False)

        self.body = QWidget()
        self.body.setAutoFillBackground(False)
        self.vbox = QVBoxLayout(self.body)
        self.vbox.setContentsMargins(26, 18, 26, 24)
        self.vbox.setSpacing(16)
        self.setWidget(self.body)


def make_card(
    title: str | None = None,
    desc: str = "",
    right: QWidget | None = None,
) -> Card:
    card = Card()
    if title:
        card.body.addWidget(card_head(title, desc, right))
    return card


def clear_layout(layout) -> None:
    """清空布局里的控件（用于整页重建）。"""
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()
            continue
        child = item.layout()
        if child is not None:
            clear_layout(child)


def muted_label(text: str, wrap: bool = False) -> QWidget:
    from PySide6.QtWidgets import QLabel

    label = QLabel(text)
    label.setObjectName("Caption")
    label.setWordWrap(wrap)
    return label
