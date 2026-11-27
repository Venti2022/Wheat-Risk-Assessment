"""价格预测页：三国共用回归的 12 步递推与名义 95% 区间。"""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ..widgets import KpiCard, make_table, set_rows, stretch_columns
from .base import Page, make_card

COUNTRY_NAMES = {"USA": "美国", "CAN": "加拿大", "AUS": "澳大利亚"}


class PricePage(Page):
    def __init__(self, summary: dict, parent: QWidget | None = None):
        super().__init__(parent)
        self.summary = summary
        self.price = summary.get("price", {})
        self._build()

    def _build(self) -> None:
        model = self.price.get("model", {})
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(14)
        kpis = [
            ("模型形式", "共用回归", "带国家截距，β₁、β₂ 三国共用"),
            ("β₁ 上月本国单价", f"{model.get('beta1', 0):.4f}", "本国出口单价滞后项"),
            ("β₂ 上月 HRW", f"{model.get('beta2', 0):.4f}", "世界银行硬红冬麦基准价"),
            ("回测样本", str(model.get("samples", 378)), "2016-04 → 2026-09 国家—月观测"),
        ]
        for label, value, sub in kpis:
            kpi_row.addWidget(KpiCard(label, value, sub), 1)
        self.vbox.addLayout(kpi_row)

        row = QHBoxLayout()
        row.setSpacing(16)
        row.addWidget(self._build_forecast_card(), 7)
        row.addWidget(self._build_side_column(), 5)
        self.vbox.addLayout(row)
        self.vbox.addStretch(1)

    # ------------------------------------------------------------------ 逐月预测
    def _build_forecast_card(self) -> QWidget:
        card = make_card("逐月预测", "美元/吨 · 2026-10 为补估，11 月起为当月预测")
        table = make_table(
            ["目标月", "步数", "结果类型", "美国", "加拿大", "澳大利亚"],
            widths=[96, 44, 150, 0, 0, 0],
        )
        stretch_columns(table, [3, 4, 5])
        rows = []
        for item in self.price.get("forecast", []):
            rows.append(
                [
                    item.get("month", ""),
                    str(item.get("step", "")),
                    item.get("kind", ""),
                    f"{item.get('USA', 0):.1f}",
                    f"{item.get('CAN', 0):.1f}",
                    f"{item.get('AUS', 0):.1f}",
                ]
            )
        set_rows(
            table,
            rows,
            column_colors={3: "#C8862B", 4: "#2F7D5B", 5: "#3F6E8C"},
            bold_columns={0},
        )
        table.setFixedHeight(len(rows) * 38 + 38)
        card.body.addWidget(table)
        return card

    # ------------------------------------------------------------------ 右侧栏
    def _build_side_column(self) -> QWidget:
        holder = QWidget()
        column = QVBoxLayout(holder)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(16)

        interval_card = make_card(
            "名义 95% 区间", "按同预测步数的回测误差计算"
        )
        interval = make_table(
            ["目标月", "国家", "点预测", "下限", "上限"],
            widths=[84, 84, 0, 0, 0],
        )
        stretch_columns(interval, [2, 3, 4])
        rows = []
        for item in self.price.get("intervals", []):
            rows.append(
                [
                    item.get("month", ""),
                    COUNTRY_NAMES.get(item.get("country", ""), item.get("country", "")),
                    f"{item.get('point', 0):.1f}",
                    f"{item.get('low', 0):.1f}",
                    f"{item.get('high', 0):.1f}",
                ]
            )
        set_rows(interval, rows, column_colors={2: "#43524B"}, bold_columns={0})
        interval.setFixedHeight(max(len(rows), 1) * 38 + 38)
        interval_card.body.addWidget(interval)
        column.addWidget(interval_card)

        note_card = make_card("口径说明")
        note = QLabel(
            "P̂ᵢ,ₜ = αᵢ + β₁·Pᵢ,ₜ₋₁ + β₂·Wₜ₋₁。2026-12 起假定世界银行基准价维持 317 美元/吨，"
            "属于情景推演，不是无条件预测；步数越大，误差累积越明显。"
        )
        note.setObjectName("Caption")
        note.setWordWrap(True)
        note_card.body.addWidget(note)
        note_card.body.addStretch(1)
        column.addWidget(note_card, 1)
        return holder
