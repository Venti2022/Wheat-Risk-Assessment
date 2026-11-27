"""产量预测页：三国候选模型对比与 2025/26 预测结果。"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..widgets import KpiCard, Pill, make_table, set_rows
from .base import Page, make_card

COUNTRIES = [
    ("CAN", "加拿大"),
    ("USA", "美国"),
    ("AUS", "澳大利亚"),
]


class ProductionPage(Page):
    def __init__(self, summary: dict, parent: QWidget | None = None):
        super().__init__(parent)
        self.summary = summary
        self.production = summary.get("production", {})
        self.country = "CAN"
        self._build()
        self._refresh()

    # ------------------------------------------------------------------ 构建
    def _build(self) -> None:
        self.vbox.addWidget(self._build_toolbar())

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(14)
        self.kpi_pred = KpiCard("2025/26 预测产量", "—", "")
        self.kpi_pred.set_value("—")
        self.kpi_mae = KpiCard("历史 MAE", "—", "万吨 · 逐年回测平均绝对误差")
        self.kpi_err = KpiCard("2025 误差率", "—", "|预测 − 核验| ÷ 核验")
        for card in (self.kpi_pred, self.kpi_mae, self.kpi_err):
            kpi_row.addWidget(card, 1)
        self.vbox.addLayout(kpi_row)

        self.table_card = make_card("候选模型对比", "同一国家按统一口径回测，误差越小越优")
        self.table = make_table(
            ["模型", "历史 MAE（万吨）", "2025 误差率", "结论"],
            widths=[0, 128, 108, 76],
            stretch_col=0,
        )
        self.table_card.body.addWidget(self.table)
        self.vbox.addWidget(self.table_card)

        self.note_card = make_card("选型说明")
        self.note_label = QLabel("")
        self.note_label.setObjectName("Caption")
        self.note_label.setWordWrap(True)
        self.note_card.body.addWidget(self.note_label)
        self.vbox.addWidget(self.note_card)
        self.vbox.addStretch(1)

    def _build_toolbar(self) -> QWidget:
        card = make_card()
        row = QHBoxLayout()
        row.setSpacing(10)

        label = QLabel("国家")
        label.setObjectName("FieldLabel")
        self.country_box = QComboBox()
        for code, name in COUNTRIES:
            self.country_box.addItem(name, code)
        self.country_box.currentIndexChanged.connect(self._on_country_changed)

        mode_label = QLabel("方案")
        mode_label.setObjectName("FieldLabel")
        self.mode_box = QComboBox()
        self.mode_box.addItem("全部候选", "all")
        self.mode_box.addItem("采用模型", "adopted")
        self.mode_box.currentIndexChanged.connect(lambda _i: self._refresh())

        row.addWidget(label)
        row.addWidget(self.country_box)
        row.addSpacing(12)
        row.addWidget(mode_label)
        row.addWidget(self.mode_box)
        row.addStretch(1)
        row.addWidget(Pill("计算模块待接入", "amber"))
        row.addSpacing(6)

        import_btn = QPushButton("导入数据…")
        import_btn.setObjectName("Ghost")
        import_btn.setEnabled(False)
        import_btn.setToolTip("下一步接入：读取 Excel/CSV，校验列名与年份范围")
        forecast_btn = QPushButton("开始预测")
        forecast_btn.setObjectName("Primary")
        forecast_btn.setEnabled(False)
        forecast_btn.setToolTip("下一步接入：按所选模型计算 2025/26 产量")
        row.addWidget(import_btn)
        row.addWidget(forecast_btn)

        holder = QWidget()
        holder.setLayout(row)
        card.body.addWidget(holder)
        return card

    # ------------------------------------------------------------------ 刷新
    def _on_country_changed(self, _index: int) -> None:
        self.country = self.country_box.currentData()
        self._refresh()

    def _refresh(self) -> None:
        adopted = self.production.get("adopted", {}).get(self.country, {})
        actual = self.production.get("actual_mt", {}).get(self.country)

        pred = adopted.get("pred_mt")
        if pred is None:
            self.kpi_pred.set_value("—")
            self.kpi_pred.set_sub("暂无预测值")
        else:
            self.kpi_pred.set_value(f"{pred:.2f} Mt")
            sub = f"2025/26 核验值 {actual:.2f} Mt" if actual else "USDA 核验值待补"
            self.kpi_pred.set_sub(sub)

        self.kpi_mae.set_value(f"{adopted.get('mae_wt', 0):.2f}")
        self.kpi_err.set_value(f"{adopted.get('err_pct', 0):.2f}%")
        self.kpi_err.set_sub(
            f"比核验值{'高' if (pred or 0) >= (actual or 0) else '低'} "
            f"{abs((pred or 0) - (actual or 0)):.2f} Mt"
        )

        candidates = self.production.get("candidates", {}).get(self.country, [])
        if self.mode_box.currentData() == "adopted":
            rows_source = [c for c in candidates if c.get("adopted")]
        else:
            rows_source = candidates

        rows = []
        for item in rows_source:
            rows.append(
                [
                    item.get("model", "—"),
                    f"{item.get('mae_wt', 0):.2f}",
                    f"{item.get('err_pct', 0):.2f}%",
                    "采用" if item.get("adopted") else "备选",
                ]
            )
        set_rows(
            self.table,
            rows,
            column_colors={1: "#43524B", 2: "#43524B", 3: "#7D8C85"},
            bold_columns={0},
        )
        self.table.setFixedHeight(max(len(rows), 1) * 38 + 38)
        self.table_card.body.setStretch(1, 1)

        notes = self.production.get("notes", {})
        self.note_label.setText(notes.get(self.country, ""))
