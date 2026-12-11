"""通用界面组件：无边框窗口、卡片、指标卡、表格、折线图等。"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QPainter,
    QPen,
    QPolygonF,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from . import icons

SHADOW = 22


# --------------------------------------------------------------------------- 窗口
class FramelessWindow(QWidget):
    """无系统标题栏的圆角窗口；子类把内容放进 self.frame。"""

    def __init__(self, frame_size: tuple[int, int], parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        width, height = frame_size
        self.setFixedSize(width + SHADOW * 2, height + SHADOW * 2 + 6)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(SHADOW, SHADOW, SHADOW, SHADOW + 6)
        outer.setSpacing(0)

        self.frame = QFrame(self)
        self.frame.setObjectName("WindowFrame")
        self.frame.setAttribute(Qt.WA_StyledBackground, True)
        shadow = QGraphicsDropShadowEffect(self.frame)
        shadow.setBlurRadius(40)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(15, 30, 24, 95))
        self.frame.setGraphicsEffect(shadow)
        outer.addWidget(self.frame)


class DragArea(QWidget):
    """按住可拖动整个窗口（用于自绘标题栏/页头）。"""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._offset: QPointF | None = None

    def mousePressEvent(self, event):  # noqa: N802
        if event.button() == Qt.LeftButton:
            self._offset = event.globalPosition() - QPointF(self.window().frameGeometry().topLeft())

    def mouseMoveEvent(self, event):  # noqa: N802
        if self._offset is not None and event.buttons() & Qt.LeftButton:
            self.window().move((event.globalPosition() - self._offset).toPoint())

    def mouseReleaseEvent(self, event):  # noqa: N802
        self._offset = None


def window_button(text: str, name: str = "WindowBtn") -> QPushButton:
    button = QPushButton(text)
    button.setObjectName(name)
    button.setFixedSize(30, 30)
    button.setCursor(Qt.PointingHandCursor)
    button.setFocusPolicy(Qt.NoFocus)
    return button


# --------------------------------------------------------------------------- 基础件
class Card(QFrame):
    def __init__(self, parent: QWidget | None = None, flat: bool = False):
        super().__init__(parent)
        self.setObjectName("CardFlat" if flat else "Card")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(18, 16, 18, 16)
        self.body.setSpacing(10)


class KpiCard(Card):
    def __init__(self, label: str, value: str, sub: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        self.setMinimumHeight(96)
        self.body.setContentsMargins(16, 14, 16, 14)
        self.body.setSpacing(3)

        caption = QLabel(label)
        caption.setObjectName("KpiLabel")
        self.caption_label = caption
        self.value_label = QLabel(value)
        self.value_label.setObjectName("KpiValue")
        self.value_label.setMinimumWidth(10)
        self.sub_label = QLabel(sub)
        self.sub_label.setObjectName("Caption")
        self.sub_label.setWordWrap(True)

        self.body.addWidget(caption)
        self.body.addWidget(self.value_label)
        self.body.addWidget(self.sub_label)

    def set_value(self, value: str) -> None:
        self.value_label.setText(value)

    def set_label(self, text: str) -> None:
        self.caption_label.setText(text)

    def set_sub(self, text: str) -> None:
        self.sub_label.setText(text)


class Pill(QLabel):
    """小徽章：neutral / green / amber / grey。"""

    def __init__(self, text: str, kind: str = "neutral", parent: QWidget | None = None):
        super().__init__(text, parent)
        self.setObjectName(
            {
                "green": "ChipGreen",
                "amber": "ChipAmber",
                "grey": "ChipGrey",
            }.get(kind, "Chip")
        )
        self.setAlignment(Qt.AlignCenter)
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)


def hline() -> QFrame:
    line = QFrame()
    line.setObjectName("Divider")
    line.setFixedHeight(1)
    return line


def card_head(title: str, desc: str = "", right: QWidget | None = None) -> QWidget:
    holder = QWidget()
    row = QHBoxLayout(holder)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(10)
    text_col = QVBoxLayout()
    text_col.setContentsMargins(0, 0, 0, 0)
    text_col.setSpacing(2)
    head = QLabel(title)
    head.setObjectName("H2")
    text_col.addWidget(head)
    if desc:
        sub = QLabel(desc)
        sub.setObjectName("Caption")
        text_col.addWidget(sub)
    row.addLayout(text_col, 1)
    if right is not None:
        row.addWidget(right, 0, Qt.AlignVCenter)
    return holder


def formula_panel(detail: dict, parent: QWidget | None = None) -> QWidget:
    """模型公式卡：符号公式 + 代入本账户系数的结果 + 参数与选用提示。"""
    frame = QFrame(parent)
    frame.setObjectName("FormulaPanel")
    box = QVBoxLayout(frame)
    box.setContentsMargins(14, 10, 14, 10)
    box.setSpacing(5)

    head = QHBoxLayout()
    head.setSpacing(8)
    title = QLabel("计算公式")
    title.setObjectName("FormulaTitle")
    head.addWidget(title)
    name = QLabel(detail.get("label", ""))
    name.setObjectName("Caption")
    head.addWidget(name)
    head.addStretch(1)
    box.addLayout(head)

    symbolic = QLabel(detail.get("symbolic", ""))
    symbolic.setObjectName("Formula")
    symbolic.setTextFormat(Qt.RichText)
    symbolic.setWordWrap(True)
    box.addWidget(symbolic)

    fitted = QLabel(detail.get("fitted", ""))
    fitted.setObjectName("FormulaFit")
    fitted.setTextFormat(Qt.RichText)
    fitted.setWordWrap(True)
    box.addWidget(fitted)

    params = detail.get("params") or []
    if params:
        text = "　·　".join(f"{key} = {value}" for key, value in params)
        label = QLabel(text)
        label.setObjectName("Caption")
        label.setWordWrap(True)
        box.addWidget(label)

    note = detail.get("note")
    if note:
        label = QLabel(f"适用性：{note}")
        label.setObjectName("Caption")
        label.setWordWrap(True)
        box.addWidget(label)
    return frame


def legend_item(color: str, text: str, dashed: bool = False) -> QWidget:
    holder = QWidget()
    row = QHBoxLayout(holder)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(6)
    dash = QLabel()
    dash.setFixedSize(16, 3)
    if dashed:
        dash.setStyleSheet(
            f"background: transparent; border-top: 2px dashed {color};"
        )
    else:
        dash.setStyleSheet(f"background: {color}; border-radius: 1px;")
    label = QLabel(text)
    label.setObjectName("Caption")
    row.addWidget(dash, 0, Qt.AlignVCenter)
    row.addWidget(label)
    return holder


# --------------------------------------------------------------------------- 表格
def make_table(
    headers: list[str],
    widths: list[int] | None = None,
    stretch_col: int | None = None,
) -> QTableWidget:
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(38)
    table.setShowGrid(False)
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    table.setSelectionMode(QAbstractItemView.NoSelection)
    table.setFocusPolicy(Qt.NoFocus)
    table.setAlternatingRowColors(False)
    table.horizontalHeader().setHighlightSections(False)
    table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    if stretch_col is not None:
        table.horizontalHeader().setStretchLastSection(False)
        table.horizontalHeader().setSectionResizeMode(stretch_col, QHeaderView.Stretch)
    else:
        table.horizontalHeader().setStretchLastSection(True)
    table.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    if widths:
        for index, width in enumerate(widths):
            if width:
                table.setColumnWidth(index, width)
    return table


def set_rows(
    table: QTableWidget,
    rows: list[list[str]],
    column_colors: dict[int, str] | None = None,
    bold_columns: set[int] | None = None,
) -> None:
    column_colors = column_colors or {}
    bold_columns = bold_columns or set()
    table.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, text in enumerate(row):
            item = QTableWidgetItem(str(text))
            item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            if c in column_colors:
                item.setForeground(QColor(column_colors[c]))
            font = item.font()
            if c in bold_columns:
                font.setBold(True)
            item.setFont(font)
            table.setItem(r, c, item)
    table.resizeRowsToContents()


def stretch_columns(table: QTableWidget, columns: list[int]) -> None:
    """把若干列设为等比例拉伸，用来让数字列均匀铺满表格。"""
    header = table.horizontalHeader()
    header.setStretchLastSection(False)
    for column in columns:
        header.setSectionResizeMode(column, QHeaderView.Stretch)


def fit_table(table: QTableWidget) -> None:
    """按行数收紧表格高度，避免固定高度里冒出滚动条、把后几行藏起来。"""
    table.setWordWrap(False)
    table.resizeRowsToContents()
    header = max(table.horizontalHeader().height(), 34)
    body = sum(max(table.rowHeight(row), 34) for row in range(table.rowCount()))
    table.setFixedHeight(header + body + 8)
    table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)


# --------------------------------------------------------------------------- 折线图
class LineChart(QWidget):
    """轻量折线图：支持多序列、虚线（预测段）、预测分段底色与刻度。"""

    PAD_L, PAD_R, PAD_T, PAD_B = 52, 12, 14, 26

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setMinimumHeight(220)
        self._series: list[dict] = []
        self._ticks: list[tuple[int, str]] = []
        self._split: int | None = None
        self._decimals = 0

    def set_data(
        self,
        series: list[dict],
        ticks: list[tuple[int, str]],
        split_index: int | None = None,
        decimals: int = 0,
    ) -> None:
        self._series = series
        self._ticks = ticks
        self._split = split_index
        self._decimals = decimals
        self.update()

    def paintEvent(self, event):  # noqa: N802
        if not self._series:
            return
        values = [v for s in self._series for _, v in s["points"] if v is not None]
        if not values:
            return

        lo, hi = min(values), max(values)
        span = hi - lo
        if span <= 0:
            span = max(abs(hi), 1.0)
        lo -= span * 0.12
        hi += span * 0.14

        rect = QRectF(
            self.PAD_L,
            self.PAD_T,
            max(self.width() - self.PAD_L - self.PAD_R, 10),
            max(self.height() - self.PAD_T - self.PAD_B, 10),
        )
        count = max(len(self._series[0]["points"]), 2)

        def x_at(index: int) -> float:
            return rect.left() + rect.width() * index / (count - 1)

        def y_at(value: float) -> float:
            return rect.bottom() - (value - lo) / (hi - lo) * rect.height()

        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        font = QFont(self.font())
        font.setPointSizeF(8.2)
        painter.setFont(font)

        # 预测段底色
        if self._split is not None and 0 <= self._split < count:
            split_x = x_at(self._split)
            painter.fillRect(
                QRectF(split_x, rect.top(), rect.right() - split_x, rect.height()),
                QColor(217, 160, 60, 16),
            )

        # 横向网格 + 纵轴刻度
        steps = 4
        for i in range(steps + 1):
            value = lo + (hi - lo) * i / steps
            y = y_at(value)
            painter.setPen(QPen(QColor("#EFEBE0"), 1))
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
            painter.setPen(QColor("#8A9791"))
            painter.drawText(
                QRectF(rect.left() - 46, y - 8, 40, 16),
                Qt.AlignRight | Qt.AlignVCenter,
                f"{value:.{self._decimals}f}",
            )

        # 预测分界竖线
        if self._split is not None and 0 <= self._split < count:
            split_x = x_at(self._split)
            pen = QPen(QColor(201, 162, 39, 150))
            pen.setStyle(Qt.DashLine)
            pen.setWidthF(1.2)
            painter.setPen(pen)
            painter.drawLine(QPointF(split_x, rect.top()), QPointF(split_x, rect.bottom()))

        # 序列
        for series in self._series:
            color = QColor(series.get("color", "#1E6B4F"))
            pen = QPen(color)
            pen.setWidthF(series.get("width", 1.8))
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            if series.get("dashed"):
                pen.setStyle(Qt.DashLine)
                pen.setDashPattern([4.0, 3.2])
            painter.setPen(pen)
            points = [
                QPointF(x_at(i), y_at(v))
                for i, (_, v) in enumerate(series["points"])
                if v is not None
            ]
            if len(points) >= 2:
                painter.drawPolyline(QPolygonF(points))
            elif points:
                painter.drawPoint(points[0])

            for index in series.get("markers", []):
                if 0 <= index < len(series["points"]):
                    value = series["points"][index][1]
                    if value is None:
                        continue
                    painter.setBrush(QColor("#FFFFFF"))
                    painter.setPen(QPen(color, 1.6))
                    painter.drawEllipse(QPointF(x_at(index), y_at(value)), 2.6, 2.6)

        # 横轴刻度
        painter.setPen(QColor("#8A9791"))
        last_right = -1e9
        for index, text in self._ticks:
            if not (0 <= index < count):
                continue
            x = x_at(index)
            width = painter.fontMetrics().horizontalAdvance(text)
            if x - width / 2 < last_right + 6:
                continue
            if x - width / 2 < rect.left() - 6 or x + width / 2 > rect.right() + 6:
                continue
            painter.drawText(
                QRectF(x - width / 2 - 2, rect.bottom() + 6, width + 4, 16),
                Qt.AlignCenter,
                text,
            )
            last_right = x + width / 2
        painter.end()


class NavButton(QPushButton):
    def __init__(self, text: str, icon_name: str, parent: QWidget | None = None):
        super().__init__(text, parent)
        self.setObjectName("Nav")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.setIconSize(QSize(18, 18))
        self._icon_name = icon_name
        self.toggled.connect(self._sync_icon)
        self._sync_icon(False)

    def _sync_icon(self, checked: bool) -> None:
        color = "#FFFFFF" if checked else "#9FB9AB"
        self.setIcon(icons.nav_icon(self._icon_name, color))
