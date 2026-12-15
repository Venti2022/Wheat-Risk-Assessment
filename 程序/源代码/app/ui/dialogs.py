"""手动录入对话框：产量按年填表，价格粘贴 CSV 文本。"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .theme import COLORS

PROD_HEADERS = ("年份", "产量（吨）", "五年均值（吨，可空）")


class _PasteTable(QTableWidget):
    """支持从 Excel 直接粘贴的表格。"""

    def keyPressEvent(self, event):  # noqa: N802
        if event.matches(QKeySequence.Paste):
            self._paste()
            return
        super().keyPressEvent(event)

    def _paste(self) -> None:
        text = QApplication.clipboard().text().strip("\n")
        if not text:
            return
        start_row = max(self.currentRow(), 0)
        start_col = max(self.currentColumn(), 0)
        lines = [line for line in text.replace("\r\n", "\n").split("\n") if line.strip()]
        for offset, line in enumerate(lines):
            cells = line.split("\t") if "\t" in line else line.split(",")
            row = start_row + offset
            if row >= self.rowCount():
                self.insertRow(self.rowCount())
            for index, cell in enumerate(cells):
                column = start_col + index
                if column >= self.columnCount():
                    break
                self.setItem(row, column, QTableWidgetItem(cell.strip()))


class ManualProductionDialog(QDialog):
    def __init__(self, parent: QWidget | None = None, country: str = "") -> None:
        super().__init__(parent)
        self.setWindowTitle("手动录入产量")
        self.setMinimumSize(520, 460)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(12)

        title = QLabel("按年填产量，或从 Excel 直接粘贴到表格")
        title.setObjectName("PageTitle")
        layout.addWidget(title)

        hint = QLabel(
            "至少 8 个年份；产量单位是吨（例如 40562000）。"
            "粘贴方法：在 Excel 里选中「年份 + 产量」两列复制，点表格左上角单元格后按 Ctrl+V。"
        )
        hint.setObjectName("Caption")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        name_row = QHBoxLayout()
        name_row.setSpacing(8)
        label = QLabel("国家名")
        label.setObjectName("FieldLabel")
        self.name_edit = QLineEdit(country)
        self.name_edit.setPlaceholderText("例如 加拿大")
        name_row.addWidget(label)
        name_row.addWidget(self.name_edit, 1)
        layout.addLayout(name_row)

        self.table = _PasteTable(15, len(PROD_HEADERS))
        self.table.setHorizontalHeaderLabels(list(PROD_HEADERS))
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionMode(QAbstractItemView.ContiguousSelection)
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 110)
        self.table.setColumnWidth(1, 180)
        layout.addWidget(self.table, 1)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton("取消")
        cancel.setObjectName("Ghost")
        cancel.clicked.connect(self.reject)
        save = QPushButton("保存并计算")
        save.setObjectName("Primary")
        save.clicked.connect(self._on_save)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        layout.addLayout(buttons)

        self.setStyleSheet(f"QDialog {{ background: {COLORS['BG']}; }}")

    def country_name(self) -> str:
        return self.name_edit.text().strip()

    def points(self) -> list[dict]:
        result = []
        for row in range(self.table.rowCount()):
            year_item = self.table.item(row, 0)
            value_item = self.table.item(row, 1)
            mean_item = self.table.item(row, 2)
            year_text = year_item.text().strip() if year_item else ""
            value_text = value_item.text().strip() if value_item else ""
            if not year_text and not value_text:
                continue
            try:
                year = int(float(year_text))
                production = float(value_text.replace(",", ""))
            except ValueError:
                raise ValueError(f"第 {row + 1} 行填得不对：年份要整数，产量要数字")
            mean5 = None
            if mean_item and mean_item.text().strip():
                try:
                    mean5 = float(mean_item.text().strip().replace(",", ""))
                except ValueError:
                    raise ValueError(f"第 {row + 1} 行的五年均值不是数字")
            result.append({"year": year, "production": production, "mean5": mean5})
        return result

    def _on_save(self) -> None:
        if not self.country_name():
            QMessageBox.warning(self, "还差一步", "请填一个国家名，例如「加拿大」。")
            return
        try:
            points = self.points()
        except ValueError as exc:
            QMessageBox.warning(self, "格式不对", str(exc))
            return
        if len(points) < 8:
            QMessageBox.warning(self, "年份太少", "至少填 8 个年份才能建模。")
            return
        self.accept()


class ManualPriceDialog(QDialog):
    def __init__(self, parent: QWidget | None = None, template: str = "") -> None:
        super().__init__(parent)
        self.setWindowTitle("手动录入价格")
        self.setMinimumSize(560, 480)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(12)

        title = QLabel("粘贴或手写价格表")
        title.setObjectName("PageTitle")
        layout.addWidget(title)

        hint = QLabel(
            "从 Excel 全选复制整张表（含表头）直接粘贴即可，列之间用制表符、英文/中文逗号或空格都行。"
            "必需列：月份、国家、出口单价、基准价（世界银行 HRW 月度价）；月份写 2023-01、2023/1、"
            "2023年1月 或 Excel 日期都可以，至少 18 个月。"
        )
        hint.setObjectName("Caption")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.edit = QPlainTextEdit(template)
        self.edit.setTabChangesFocus(False)
        layout.addWidget(self.edit, 1)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton("取消")
        cancel.setObjectName("Ghost")
        cancel.clicked.connect(self.reject)
        save = QPushButton("保存并计算")
        save.setObjectName("Primary")
        save.clicked.connect(self._on_save)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        layout.addLayout(buttons)

        self.setStyleSheet(
            f"QDialog {{ background: {COLORS['BG']}; }}"
            "QPlainTextEdit { font-family: Consolas, 'Microsoft YaHei UI'; }"
        )

    def text(self) -> str:
        return self.edit.toPlainText().strip()

    def _on_save(self) -> None:
        text = self.text()
        lines = [line for line in text.splitlines() if line.strip()]
        if len(lines) < 4:
            QMessageBox.warning(self, "内容太少", "至少要表头加三行数据。")
            return
        self.accept()
