"""产量预测页：三国候选模型对比 + 程序内基准复算。"""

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

from ...core import baselines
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
        self.computed = False
        self._build()
        self._refresh()

    # ------------------------------------------------------------------ 构建
    def _build(self) -> None:
        self.vbox.addWidget(self._build_toolbar())

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(14)
        self.kpi_pred = KpiCard("采用模型 · 2025/26 预测", "—", "")
        self.kpi_mae = KpiCard("历史 MAE", "—", "万吨 · 逐年回测平均绝对误差")
        self.kpi_err = KpiCard("2025 误差率", "—", "|预测 − 核验| ÷ 核验")
        self.kpi_calc = KpiCard("基准复算", "—", "同一份面板 · 点「开始复算」")
        for card in (self.kpi_pred, self.kpi_mae, self.kpi_err, self.kpi_calc):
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

        base_label = QLabel("基准")
        base_label.setObjectName("FieldLabel")
        self.model_box = QComboBox()
        for key, name in baselines.MODELS.items():
            self.model_box.addItem(name, key)
        self.model_box.currentIndexChanged.connect(self._on_model_changed)

        self.calc_btn = QPushButton("开始复算")
        self.calc_btn.setObjectName("Primary")
        self.calc_btn.clicked.connect(self._compute)

        row.addWidget(label)
        row.addWidget(self.country_box)
        row.addSpacing(10)
        row.addWidget(mode_label)
        row.addWidget(self.mode_box)
        row.addSpacing(10)
        row.addWidget(base_label)
        row.addWidget(self.model_box)
        row.addSpacing(8)
        row.addWidget(self.calc_btn)
        row.addStretch(1)
        row.addWidget(
            Pill("采用模型结果来自离线建模", "grey")
        )

        holder = QWidget()
        holder.setLayout(row)
        card.body.addWidget(holder)
        return card

    # ------------------------------------------------------------------ 刷新
    def _on_country_changed(self, _index: int) -> None:
        self.country = self.country_box.currentData()
        self._refresh()
        if self.computed:
            self._compute()

    def _on_model_changed(self, _index: int) -> None:
        if self.computed:
            self._compute()

    def _refresh(self) -> None:
        adopted = self.production.get("adopted", {}).get(self.country, {})
        actual = self.production.get("actual_mt", {}).get(self.country)

        pred = adopted.get("pred_mt")
        if pred is None:
            self.kpi_pred.set_value("—")
            self.kpi_pred.set_sub("暂无预测值")
        else:
            self.kpi_pred.set_value(f"{pred:.2f} Mt")
            sub = f"USDA 核验 {actual:.2f} Mt" if actual else "USDA 核验值待补"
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

    # ------------------------------------------------------------------ 复算
    def _compute(self) -> None:
        result = baselines.forecast(self.country, self.model_box.currentData())
        name = dict(COUNTRIES)[self.country]
        actual = self.production.get("actual_mt", {}).get(self.country)
        pred = result.get("pred_mt")
        self.computed = True

        if pred is None:
            self.kpi_calc.set_value("—")
            self.kpi_calc.set_sub("该基准模型无法给出预测值")
            return

        self.kpi_calc.set_value(f"{pred:.2f} Mt")
        parts = [result["label"]]
        if actual:
            diff = pred - actual
            parts.append(f"与核验差 {diff:+.2f} Mt（{abs(diff) / actual * 100:.2f}%）")
        self.kpi_calc.set_sub(" · ".join(parts))

        detail = [f"{name}：{result['label']}预测 2025 年 {pred:.2f} Mt"]
        if result.get("mae_wt") is not None:
            detail.append(
                f"2016–2024 滚动回测 MAE {result['mae_wt']:.0f} 万吨（{result['n_backtest']} 次）"
            )
        self.kpi_calc.setToolTip("；".join(detail))
