"""数据总览：本账户导入了什么、选了什么、价格走势。"""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ...core import models, store
from ..widgets import KpiCard, LineChart, legend_item, make_table, set_rows
from .base import Page, clear_layout, make_card

PALETTE = ["#C8862B", "#2F7D5B", "#3F6E8C", "#8B5A9E", "#B65B4E", "#6B7F3A"]


class OverviewPage(Page):
    def __init__(self, user: dict, parent: QWidget | None = None):
        super().__init__(parent)
        self.user = user
        self.uid = user["id"]
        self.price = None
        self._build()

    def reload(self) -> None:
        clear_layout(self.vbox)
        self.price = None
        self._build()

    def _build(self) -> None:
        datasets = store.list_production(self.uid)
        total_rows = sum(item["rows"] for item in datasets.values())
        chosen = sum(1 for name in datasets if store.get_choice(self.uid, name))
        price_parsed = store.load_price(self.uid)
        if price_parsed is not None:
            try:
                self.price = models.evaluate_price(price_parsed)
            except ValueError:
                self.price = None

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(14)
        price_value = (
            f"{len(self.price['months'])} 月 · {len(self.price['countries'])} 国"
            if self.price
            else "未导入"
        )
        kpis = [
            ("已导入国家", str(len(datasets)), "程序不预设，导入几个算几个"),
            ("产量记录", str(total_rows), "保存在本账户 datasets 目录"),
            ("价格数据", price_value, "月度出口单价与国家—月样本"),
            (
                "已选定模型",
                str(chosen) if datasets else "0",
                "每个国家在产量页各自「采用」",
            ),
        ]
        for label, value, sub in kpis:
            kpi_row.addWidget(KpiCard(label, value, sub), 1)
        self.vbox.addLayout(kpi_row)

        middle = QHBoxLayout()
        middle.setSpacing(16)
        middle.addWidget(self._build_model_card(datasets), 5)
        middle.addWidget(self._build_chart_card(), 6)
        self.vbox.addLayout(middle)

        self.vbox.addWidget(self._build_notes_card())
        self.vbox.addStretch(1)

    # ------------------------------------------------------------------ 数据状态
    def _build_model_card(self, datasets: dict[str, dict]) -> QWidget:
        card = make_card("本账户产量数据", "每个账户只看自己导入的数据，互不可见")

        if not datasets:
            hint = QLabel(
                "还没有导入任何国家。到「产量预测」点「导入数据…」，"
                "或在程序目录的「示例数据」里取 CSV（文件名就是国家名）。"
            )
            hint.setObjectName("Caption")
            hint.setWordWrap(True)
            card.body.addWidget(hint)
            card.body.addStretch(1)
            return card

        table = make_table(
            ["国家", "记录数", "导入日期", "采用模型"],
            widths=[84, 56, 92, 0],
            stretch_col=3,
        )
        rows = []
        for name, meta in datasets.items():
            choice = store.get_choice(self.uid, name)
            rows.append(
                [
                    name,
                    str(meta["rows"]),
                    meta["created_at"][:10],
                    models.MODEL_LABELS.get(choice, "未选定"),
                ]
            )
        set_rows(table, rows, column_colors={1: "#43524B"}, bold_columns={0})
        table.setFixedHeight(max(len(rows), 1) * 38 + 38)
        card.body.addWidget(table)

        hint = QLabel("表格按导入顺序列出；采用模型可在「产量预测」页随时改选。")
        hint.setObjectName("Caption")
        hint.setWordWrap(True)
        card.body.addWidget(hint)
        card.body.addStretch(1)
        return card

    # ------------------------------------------------------------------ 价格走势
    def _build_chart_card(self) -> QWidget:
        card = make_card("出口单价走势", "美元/吨 · 实线历史，虚线预测")
        if not self.price:
            hint = QLabel(
                "还没有导入价格数据。到「价格预测」导入一份带 月份 / 国家 / 出口单价 列的 CSV，"
                "这里会显示各国历史价与 12 步预测。"
            )
            hint.setObjectName("Caption")
            hint.setWordWrap(True)
            card.body.addWidget(hint)
            card.body.addStretch(1)
            return card

        legend = QHBoxLayout()
        legend.setSpacing(14)
        for index, name in enumerate(self.price["countries"]):
            legend.addWidget(legend_item(PALETTE[index % len(PALETTE)], name))
        legend.addWidget(legend_item("#9A8F78", "预测（虚线）", dashed=True))
        legend.addStretch(1)
        holder = QWidget()
        holder.setLayout(legend)
        card.body.addWidget(holder)

        chart = LineChart()
        chart.setMinimumHeight(238)
        chart.set_data(*self._chart_data())
        card.body.addWidget(chart, 1)
        return card

    def _chart_data(self):
        price = self.price
        history = price["history"]
        forecast = price["forecast"]
        labels = [item["month"] for item in history] + [item["month"] for item in forecast]
        split = len(history) - 1
        series = []
        for index, name in enumerate(price["countries"]):
            color = PALETTE[index % len(PALETTE)]
            actual = [
                (labels[i], history[i]["countries"].get(name)) if i < len(history) else (labels[i], None)
                for i in range(len(labels))
            ]
            projected: list[tuple[str, float | None]] = [(label, None) for label in labels]
            projected[split] = (labels[split], history[-1]["countries"].get(name))
            for offset, item in enumerate(forecast, start=1):
                projected[split + offset] = (labels[split + offset], item["prices"].get(name))
            series.append({"name": name, "color": color, "points": actual})
            series.append(
                {"name": f"{name}预测", "color": color, "points": projected, "dashed": True}
            )
        ticks = [(i, label[:4]) for i, label in enumerate(labels) if label.endswith("-01")]
        if ticks and ticks[0][0] > 6:
            ticks.insert(0, (0, labels[0][:4]))
        return series, ticks, split

    # ------------------------------------------------------------------ 数据口径
    def _build_notes_card(self) -> QWidget:
        card = make_card("数据口径与来源", "产量与价格都由账户自己导入，程序不内置任何国家数据")
        row = QHBoxLayout()
        row.setSpacing(28)

        notes = [
            (
                "产量数据",
                "年度 CSV：年份 + 产量，可带五年均值与特征列；文件名或「国家」列给国家名，"
                "最后一个有产量的年份决定目标年。",
            ),
            (
                "价格数据",
                "月度 CSV：月份 + 国家 + 出口单价，可带基准价；程序按共用斜率、各国截距现场回归，"
                "递推 12 步并给出区间。",
            ),
            (
                "存放位置",
                "导入的文件复制到用户数据\\users\\u<id>\\datasets\\，数据库只记元信息；"
                "换机器把整个「程序」目录拷走即可。",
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
