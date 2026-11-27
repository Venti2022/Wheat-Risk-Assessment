"""误差分析页：回测误差明细 + 与课程方法论的对照清单。"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ..widgets import KpiCard, Pill, make_table, set_rows, stretch_columns
from .base import Page, make_card

COUNTRY_NAMES = {"USA": "美国", "CAN": "加拿大", "AUS": "澳大利亚"}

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
        "国别截距 αᵢ 吸收各国价格基准差异；HRW 基准价项刻画三国共同的系统性价格成分。",
    ),
    (
        "随机误差与残余标准差",
        "第二章 · 第六章",
        "已完成",
        "green",
        "用 2024-01 至 2026-09 的滚动回测残差估计 RMSE 与误差标准差，作为随机误差的度量。",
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
        "当前 95% 区间由同预测步数的经验误差分布得到，待改为 A 类 / B 类评定后合成。",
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
    def __init__(self, summary: dict, parent: QWidget | None = None):
        super().__init__(parent)
        self.summary = summary
        self.price = summary.get("price", {})
        self._build()

    def _build(self) -> None:
        backtest = self.price.get("backtest", [])
        step1 = [row for row in backtest if row.get("step") == 1]
        mean_mae = sum(row.get("mae", 0) for row in step1) / max(len(step1), 1)
        adopted = self.summary.get("production", {}).get("adopted", {})
        mean_err = sum(item.get("err_pct", 0) for item in adopted.values()) / max(len(adopted), 1)

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(14)
        kpi_row.addWidget(
            KpiCard("价格一步 MAE", f"{mean_mae:.2f}", "美元/吨 · 三国平均"), 1
        )
        kpi_row.addWidget(
            KpiCard("产量 2025 平均误差率", f"{mean_err:.2f}%", "三国采用模型平均"), 1
        )
        kpi_row.addWidget(
            KpiCard("价格回测跨度", "33 个月", "2024-01 → 2026-09 逐月滚动"), 1
        )
        kpi_row.addWidget(
            KpiCard("预测步数", "1–2 步", "第 3 步起为基准价不变情景"), 1
        )
        self.vbox.addLayout(kpi_row)

        table_card = make_card(
            "价格回测误差明细", "误差 = 预测值 − 实际值；区间半宽按该步 33 次误差计算"
        )
        table = make_table(
            ["步数", "国家", "MAE", "RMSE", "平均误差", "误差标准差", "区间半宽"],
            widths=[56, 78, 0, 0, 0, 0, 0],
        )
        stretch_columns(table, [2, 3, 4, 5, 6])
        rows = []
        for row in backtest:
            rows.append(
                [
                    str(row.get("step", "")),
                    COUNTRY_NAMES.get(row.get("country", ""), row.get("country", "")),
                    f"{row.get('mae', 0):.2f}",
                    f"{row.get('rmse', 0):.2f}",
                    f"{row.get('bias', 0):.2f}",
                    f"{row.get('sd', 0):.2f}",
                    f"{row.get('half', 0):.2f}",
                ]
            )
        set_rows(table, rows, column_colors={2: "#43524B"}, bold_columns={1})
        table.setFixedHeight(max(len(rows), 1) * 38 + 38)
        table_card.body.addWidget(table)
        self.vbox.addWidget(table_card)

        method_card = make_card("课程方法对照", "答辩时按这六项说明“误差理论”用在了哪里")
        for title, chapter, status, kind, detail in METHODS:
            method_card.body.addWidget(self._method_row(title, chapter, status, kind, detail))
        self.vbox.addWidget(method_card)
        self.vbox.addStretch(1)

    @staticmethod
    def _method_row(
        title: str, chapter: str, status: str, kind: str, detail: str
    ) -> QWidget:
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.setSpacing(14)

        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        head = QHBoxLayout()
        head.setSpacing(8)
        name = QLabel(title)
        name.setObjectName("H3")
        source = QLabel(chapter)
        source.setObjectName("Caption")
        head.addWidget(name)
        head.addWidget(source)
        head.addStretch(1)
        detail_label = QLabel(detail)
        detail_label.setObjectName("Caption")
        detail_label.setWordWrap(True)
        text_col.addLayout(head)
        text_col.addWidget(detail_label)

        layout.addLayout(text_col, 1)
        layout.addWidget(Pill(status, kind), 0, Qt.AlignTop)
        return row
