"""误差分析页：用本账户数据的回测误差 + 课程方法对照。"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ...core import models, store
from ..widgets import KpiCard, Pill, make_table, set_rows, stretch_columns
from .base import Page, clear_layout, make_card

METHODS = [
    (
        "粗大误差判别",
        "第二章",
        "待补充",
        "grey",
        "对产量与价格序列用格罗布斯 / 罗曼诺夫斯基准则识别异常年，写清剔除依据与对模型的影响。",
    ),
    (
        "系统误差识别",
        "第二章",
        "部分完成",
        "amber",
        "国别截距 αᵢ 吸收各国价格基准差异；基准价项刻画共同系统性成分。",
    ),
    (
        "随机误差与残余标准差",
        "第二章 · 第六章",
        "已完成",
        "green",
        "用滚动回测残差估计 RMSE 与误差标准差，作为随机误差的度量。",
    ),
    (
        "误差合成",
        "第三章",
        "待补充",
        "grey",
        "按误差传递公式把产量误差与价格误差合成为综合不确定度，用于区间宽度校核。",
    ),
    (
        "测量不确定度",
        "第四章",
        "部分完成",
        "amber",
        "当前区间由回测误差按步数放大，待改为 A 类 / B 类评定后合成。",
    ),
    (
        "回归显著性检验",
        "第六章",
        "待补充",
        "grey",
        "补 F 检验、t 检验与 R²，说明 β₁、β₂ 与各国截距的显著性，避免“看起来能拟合”。",
    ),
]


class ErrorsPage(Page):
    def __init__(self, user: dict, summary: dict, parent: QWidget | None = None):
        super().__init__(parent)
        self.user = user
        self.uid = user["id"]
        self.summary = summary
        self._build()

    def reload(self) -> None:
        clear_layout(self.vbox)
        self._build()

    def _build(self) -> None:
        datasets = store.list_production(self.uid)
        parsed = store.load_price(self.uid)
        price = None
        if parsed is not None:
            try:
                price = models.evaluate_price(parsed)
            except ValueError:
                price = None

        recent_errors = []
        for country in datasets:
            result = models.evaluate(store.load_production(self.uid, country))
            picked = next(
                (r for r in result["results"] if r["key"] == store.get_choice(self.uid, country)),
                None,
            )
            if picked and picked.get("recent_err_pct") is not None:
                recent_errors.append(picked["recent_err_pct"])

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(14)
        if price:
            mean_mae = sum(stat["mae"] for stat in price["backtest"].values()) / len(
                price["backtest"]
            )
            months = next(iter(price["backtest"].values())).get("n", 0)
            kpi_row.addWidget(KpiCard("价格一步 MAE", f"{mean_mae:.2f}", "美元/吨 · 各国平均"), 1)
            kpi_row.addWidget(KpiCard("回测月数", str(months), "逐月滚动，只用当月之前数据"), 1)
        else:
            kpi_row.addWidget(KpiCard("价格一步 MAE", "—", "还没有导入价格数据"), 1)
            kpi_row.addWidget(KpiCard("回测月数", "—", "导入价格后自动计算"), 1)
        mean_recent = (
            sum(recent_errors) / len(recent_errors) if recent_errors else None
        )
        kpi_row.addWidget(
            KpiCard(
                "产量最近一年误差",
                f"{mean_recent:.2f}%" if mean_recent is not None else "—",
                "已采用模型的平均绝对百分比误差",
            ),
            1,
        )
        kpi_row.addWidget(
            KpiCard("已导入国家", str(len(datasets)), "来自本账户导入"), 1
        )
        self.vbox.addLayout(kpi_row)

        if price:
            table_card = make_card(
                "价格回测误差明细", "误差 = 实际 − 预测；区间半宽 = 1.96σ"
            )
            table = make_table(
                ["国家", "MAE", "RMSE", "平均误差", "σ", "区间半宽"],
                widths=[96, 0, 0, 0, 0, 0],
            )
            stretch_columns(table, [1, 2, 3, 4, 5])
            rows = [
                [
                    country,
                    f"{stat['mae']:.2f}",
                    f"{stat['rmse']:.2f}",
                    f"{stat['bias']:+.2f}",
                    f"{stat['sd']:.2f}",
                    f"{stat['half']:.2f}",
                ]
                for country, stat in price["backtest"].items()
            ]
            set_rows(table, rows, column_colors={2: "#43524B"}, bold_columns={0})
            table.setFixedHeight(max(len(rows), 1) * 38 + 38)
            table_card.body.addWidget(table)
            self.vbox.addWidget(table_card)
        else:
            hint_card = make_card("价格回测误差明细")
            hint = QLabel("还没有导入价格数据：到「价格预测」导入后，这里会显示各国的回测误差。")
            hint.setObjectName("Caption")
            hint.setWordWrap(True)
            hint_card.body.addWidget(hint)
            self.vbox.addWidget(hint_card)

        method_card = make_card("课程方法对照", "答辩时按这六项说明“误差理论”用在了哪里")
        for title, chapter, status, kind, detail in METHODS:
            method_card.body.addWidget(self._method_row(title, chapter, status, kind, detail))
        self.vbox.addWidget(method_card)
        self.vbox.addStretch(1)

    def _method_row(
        self, title: str, chapter: str, status: str, kind: str, detail: str
    ) -> QWidget:
        holder = QWidget()
        row = QHBoxLayout(holder)
        row.setContentsMargins(0, 4, 0, 4)
        row.setSpacing(10)
        column = QVBoxLayout()
        column.setSpacing(2)
        head = QHBoxLayout()
        head.setSpacing(8)
        name = QLabel(title)
        name.setObjectName("H3")
        tag = QLabel(chapter)
        tag.setObjectName("Caption")
        head.addWidget(name)
        head.addWidget(tag)
        head.addStretch(1)
        text = QLabel(detail)
        text.setObjectName("Caption")
        text.setWordWrap(True)
        column.addLayout(head)
        column.addWidget(text)
        row.addLayout(column, 1)
        row.addWidget(Pill(status, kind), 0, Qt.AlignTop)
        return holder
