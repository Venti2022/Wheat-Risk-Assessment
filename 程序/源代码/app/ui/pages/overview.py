"""数据总览：本账户数据状态 + 价格走势。"""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ...core import models, store
from ..widgets import KpiCard, LineChart, legend_item, make_table, set_rows
from .base import Page, clear_layout, make_card

COUNTRIES = [
    ("USA", "美国", "#C8862B"),
    ("CAN", "加拿大", "#2F7D5B"),
    ("AUS", "澳大利亚", "#3F6E8C"),
]


def _short_model(name: str) -> str:
    """“多源特征 · 岭回归”在窄表里只显示后半段。"""
    if "·" in name:
        return name.split("·")[-1].strip()
    return name


class OverviewPage(Page):
    def __init__(self, user: dict, summary: dict, parent: QWidget | None = None):
        super().__init__(parent)
        self.user = user
        self.uid = user["id"]
        self.summary = summary
        self._build()

    def reload(self) -> None:
        """重新读账户数据并整页重建（切换页面时调用）。"""
        clear_layout(self.vbox)
        self._build()

    def _build(self) -> None:
        price = self.summary.get("price", {})
        datasets = store.list_datasets(self.uid)
        total_rows = sum(item["rows"] for item in datasets.values())
        chosen = sum(1 for code in datasets if store.get_choice(self.uid, code))

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(14)
        kpis = [
            ("已导入国家", f"{len(datasets)}/3", "加拿大 · 美国 · 澳大利亚"),
            ("已导入记录", str(total_rows), "保存在本账户 datasets 目录"),
            ("已选定模型", f"{chosen}/{len(datasets)}" if datasets else "0/0", "到产量页点「采用」"),
            (
                "价格预测",
                f"{len(price.get('forecast', []))} 期",
                "2026-10 → 2027-09 逐月递推",
            ),
        ]
        for label, value, sub in kpis:
            kpi_row.addWidget(KpiCard(label, value, sub), 1)
        self.vbox.addLayout(kpi_row)

        middle = QHBoxLayout()
        middle.setSpacing(16)
        middle.addWidget(self._build_model_card(datasets), 5)
        middle.addWidget(self._build_chart_card(price), 6)
        self.vbox.addLayout(middle)

        self.vbox.addWidget(self._build_notes_card())
        self.vbox.addStretch(1)

    # ------------------------------------------------------------------ 数据状态
    def _build_model_card(self, datasets: dict[str, dict]) -> QWidget:
        card = make_card("本账户产量数据", "每个账户只看自己导入的数据，互不可见")

        if not datasets:
            hint = QLabel(
                "还没有导入任何国家。到「产量预测」点「导入数据…」，"
                "或在程序目录的「示例数据」里取加拿大 / 美国 / 澳大利亚三份 CSV。"
            )
            hint.setObjectName("Caption")
            hint.setWordWrap(True)
            card.body.addWidget(hint)
            card.body.addStretch(1)
            return card

        table = make_table(
            ["国家", "状态", "记录数", "采用模型"],
            widths=[76, 62, 62, 0],
            stretch_col=3,
        )
        rows = []
        for code in store.COUNTRY_ORDER:
            meta = datasets.get(code)
            if not meta:
                rows.append([store.COUNTRY_NAMES[code], "未导入", "—", "—"])
                continue
            choice = store.get_choice(self.uid, code)
            rows.append(
                [
                    store.COUNTRY_NAMES[code],
                    "已导入",
                    str(meta["rows"]),
                    _short_model(models.MODEL_LABELS.get(choice, "")) if choice else "未选定",
                ]
            )
        set_rows(
            table,
            rows,
            column_colors={1: "#1E6B4F", 2: "#43524B", 3: "#43524B"},
            bold_columns={0},
        )
        table.setFixedHeight(3 * 38 + 38)
        card.body.addWidget(table)

        hint = QLabel("记录数为导入的年度行数；采用模型可在「产量预测」页随时改选。")
        hint.setObjectName("Caption")
        hint.setWordWrap(True)
        card.body.addWidget(hint)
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
        card = make_card("数据口径与来源", "产量数据由各账户自行导入；价格与误差结果随程序内置")
        row = QHBoxLayout()
        row.setSpacing(28)

        notes = [
            (
                "产量数据",
                "本账户导入的年度 CSV（年份 + 产量，可带五年均值与 18 项特征）。"
                "程序不带内置国家数据，示例文件在「示例数据」目录。",
            ),
            (
                "价格数据",
                "三国月度出口单价（出口金额 ÷ 出口量）与世界银行 HRW 月度基准价，"
                "样本 2016-03 至 2026-09，共 378 个国家—月观测。",
            ),
            (
                "预测口径",
                "产量用导入数据现场拟合与滚动回测；价格用 t−1 滞后项递推，"
                "12 月起的年份按基准价不变情景外推。",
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
