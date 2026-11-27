"""数据总览：关键指标 + 三国采用模型 + 出口单价走势。"""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ..widgets import KpiCard, LineChart, legend_item, make_table, set_rows
from .base import Page, make_card

COUNTRIES = [
    ("USA", "美国", "#C8862B"),
    ("CAN", "加拿大", "#2F7D5B"),
    ("AUS", "澳大利亚", "#3F6E8C"),
]


def _short_model(name: str) -> str:
    """“四源投入 · 上年产量锚定岭回归”在窄表里只显示后半段。"""
    if "·" in name:
        return name.split("·")[-1].strip()
    return name


class OverviewPage(Page):
    def __init__(self, summary: dict, parent: QWidget | None = None):
        super().__init__(parent)
        self.summary = summary
        self._build()

    def _build(self) -> None:
        production = self.summary.get("production", {})
        price = self.summary.get("price", {})

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(14)
        kpis = [
            ("覆盖国家", "3", "加拿大 · 美国 · 澳大利亚"),
            (
                "训练样本",
                str(self.summary.get("panel", {}).get("rows", 120)),
                "3 国 × 40 年（1986–2025）",
            ),
            (
                "特征变量",
                str(self.summary.get("panel", {}).get("features", 18)),
                "滞后异常项 + 五年产量均值",
            ),
            (
                "价格预测",
                f"{len(price.get('forecast', []))} 期",
                "2026-10 → 2027-09 逐月递推",
            ),
        ]
        for label, value, sub in kpis:
            card = KpiCard(label, value, sub)
            kpi_row.addWidget(card, 1)
        self.vbox.addLayout(kpi_row)

        middle = QHBoxLayout()
        middle.setSpacing(16)
        middle.addWidget(self._build_model_card(production), 5)
        middle.addWidget(self._build_chart_card(price), 6)
        self.vbox.addLayout(middle)

        self.vbox.addWidget(self._build_notes_card())
        self.vbox.addStretch(1)

    # ------------------------------------------------------------------ 模型一览
    def _build_model_card(self, production: dict) -> QWidget:
        card = make_card("三国采用模型", "按各国选型标准确定的 2025/26 预测方案")
        table = make_table(
            ["国家", "采用模型", "历史 MAE", "2025 误差率"],
            widths=[76, 0, 82, 86],
            stretch_col=1,
        )
        rows = []
        full_names = []
        adopted = production.get("adopted", {})
        for code, name, _color in COUNTRIES:
            item = adopted.get(code, {})
            full = item.get("model", "—")
            full_names.append(full)
            rows.append(
                [
                    name,
                    _short_model(full),
                    f"{item.get('mae_wt', 0):.2f}",
                    f"{item.get('err_pct', 0):.2f}%",
                ]
            )
        set_rows(table, rows, column_colors={2: "#43524B", 3: "#1E6B4F"}, bold_columns={1})
        for index, full in enumerate(full_names):
            table.item(index, 1).setToolTip(full)
        table.setFixedHeight(3 * 38 + 38)
        card.body.addWidget(table)

        hint = QLabel("MAE 单位为万吨；2025 误差率 = |预测 − USDA 核验| ÷ 核验。")
        hint.setObjectName("Caption")
        hint.setWordWrap(True)
        card.body.addWidget(hint)

        pairs = []
        actual = production.get("actual_mt", {})
        for code, name, _color in COUNTRIES:
            pred = adopted.get(code, {}).get("pred_mt")
            if pred is not None and code in actual:
                pairs.append(f"{name} {pred:.2f} / {actual[code]:.2f}")
        if pairs:
            compare = QLabel("预测/核验（Mt）：" + " · ".join(pairs))
            compare.setObjectName("Caption")
            compare.setWordWrap(True)
            card.body.addWidget(compare)

        card.body.addStretch(1)
        return card

    # ------------------------------------------------------------------ 价格走势
    def _build_chart_card(self, price: dict) -> QWidget:
        card = make_card("出口单价走势", "美元/吨 · 实际贸易数据截至 2026-09")

        legend = QHBoxLayout()
        legend.setSpacing(14)
        for _code, name, color in COUNTRIES:
            legend.addWidget(legend_item(color, name))
        legend.addWidget(legend_item("#9A8F78", "预测（虚线）", dashed=True))
        legend.addStretch(1)
        holder = QWidget()
        holder.setLayout(legend)
        card.body.addWidget(holder)

        chart = LineChart()
        chart.setMinimumHeight(238)
        chart.set_data(*self._chart_data(price))
        card.body.addWidget(chart, 1)
        return card

    @staticmethod
    def _chart_data(price: dict):
        history = price.get("history", [])
        forecast = price.get("forecast", [])
        labels = [h["month"] for h in history] + [f["month"] for f in forecast]
        total = len(labels)
        split = max(len(history) - 1, 0)

        series = []
        for code, name, color in COUNTRIES:
            actual = [
                (labels[i], history[i].get(code) if i < len(history) else None)
                for i in range(total)
            ]
            projected: list[tuple[str, float | None]] = [(labels[i], None) for i in range(total)]
            if history:
                projected[split] = (labels[split], history[-1].get(code))
            for offset, row in enumerate(forecast, start=1):
                if split + offset < total:
                    projected[split + offset] = (labels[split + offset], row.get(code))
            series.append({"name": name, "color": color, "points": actual})
            series.append(
                {"name": f"{name}预测", "color": color, "points": projected, "dashed": True}
            )

        ticks = [(i, labels[i][:4]) for i in range(total) if labels[i].endswith("-01")]
        if ticks and ticks[0][0] > 8:
            ticks.insert(0, (0, labels[0][:4]))
        return series, ticks, split

    # ------------------------------------------------------------------ 数据口径
    def _build_notes_card(self) -> QWidget:
        card = make_card("数据口径与特征来源", "全部为公开数据；预测 t 年只使用当时已公布的滞后信息")
        row = QHBoxLayout()
        row.setSpacing(28)

        notes = [
            (
                "产量数据",
                "USDA PSD 市场年 1961–2024（产量、面积、单产、库存、消费、贸易）"
                "与 FAOSTAT 收获年 1981–2023；标签取 USDA 市场年产量。",
            ),
            (
                "价格数据",
                "三国月度出口单价（出口金额 ÷ 出口量）与世界银行 HRW 月度基准价，"
                "样本 2016-03 至 2026-09，共 378 个国家—月观测。",
            ),
            (
                "特征口径",
                "预测 t 年用 t−1 的 USDA / NASA / NOAA / Pink Sheet、t−2 的 FAOSTAT / WDI，"
                "统一取滞后值并做异常标准化，避免信息泄漏。",
            ),
        ]
        for title, text in notes:
            column = QVBoxLayout()
            column.setSpacing(4)
            head = QLabel(title)
            head.setObjectName("H3")
            body = QLabel(text)
            body.setObjectName("Caption")
            body.setWordWrap(True)
            column.addWidget(head)
            column.addWidget(body)
            column.addStretch(1)
            row.addLayout(column, 1)

        holder = QWidget()
        holder.setLayout(row)
        card.body.addWidget(holder)
        return card
