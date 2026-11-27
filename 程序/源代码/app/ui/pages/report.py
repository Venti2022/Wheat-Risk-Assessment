"""报告导出页：三次阶段汇报与数据导出（接口预留）。"""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..widgets import Pill
from .base import Page, make_card

STAGES = [
    (
        "开题报告",
        "背景与意义 · 研究目标 · 研究现状 · 研究内容 · 技术路线 · 进度与分工",
        "参考往年范例的 6 段式结构，重点讲清“为什么预测三国小麦”与数据口径。",
    ),
    (
        "中期报告",
        "数据处理 · 模型拟合 · 误差指标 · 软件界面 · 实践难点与解决方案",
        "展示候选模型对比、选型依据与当前软件截图，说明还剩哪些工作。",
    ),
    (
        "结题报告",
        "课题综述 · 软件功能 · 创新点 · 小组分工 · 误差结论与展望",
        "用回测与核验数字收口，给出可复现的结论与局限。",
    ),
]


class ReportPage(Page):
    def __init__(self, summary: dict, parent: QWidget | None = None):
        super().__init__(parent)
        self.summary = summary
        self._build()

    def _build(self) -> None:
        stage_row = QHBoxLayout()
        stage_row.setSpacing(16)
        for title, outline, note in STAGES:
            stage_row.addWidget(self._stage_card(title, outline, note), 1)
        self.vbox.addLayout(stage_row)

        export_card = make_card("数据导出", "把当前账户下的预测结果导出为表格或图片")
        row = QHBoxLayout()
        row.setSpacing(10)
        for text in ("导出预测结果 CSV", "导出图表 PNG", "导出误差报告"):
            button = QPushButton(text)
            button.setObjectName("Ghost")
            button.setEnabled(False)
            button.setToolTip("下一步接入：按当前账户与预测记录生成文件")
            row.addWidget(button)
        row.addStretch(1)
        export_card.body.addLayout(row)
        hint = QLabel("导出文件默认保存在本账户目录，不会混入其他账户的数据。")
        hint.setObjectName("Caption")
        hint.setWordWrap(True)
        export_card.body.addWidget(hint)
        self.vbox.addWidget(export_card)

        note_card = make_card("汇报素材清单")
        text = QLabel(
            "已有：三国建模面板（120 条）、39 套候选模型对比、2025/26 核验值、价格 12 步预测与 95% 区间。\n"
            "待补：MATLAB/Python 计算脚本归档、LabVIEW（或本程序）界面截图、误差分析六项的完成度更新。"
        )
        text.setObjectName("Caption")
        text.setWordWrap(True)
        note_card.body.addWidget(text)
        self.vbox.addWidget(note_card)
        self.vbox.addStretch(1)

    @staticmethod
    def _stage_card(title: str, outline: str, note: str) -> QWidget:
        card = make_card()
        head = QHBoxLayout()
        name = QLabel(title)
        name.setObjectName("H2")
        head.addWidget(name)
        head.addStretch(1)
        head.addWidget(Pill("未开始", "grey"))
        card.body.addLayout(head)

        body = QLabel(outline)
        body.setObjectName("Caption")
        body.setWordWrap(True)
        card.body.addWidget(body)

        detail = QLabel(note)
        detail.setObjectName("Caption")
        detail.setWordWrap(True)
        card.body.addWidget(detail)

        card.body.addStretch(1)
        button = QPushButton("生成 PPT")
        button.setObjectName("Ghost")
        button.setEnabled(False)
        button.setToolTip("下一步接入：按模板填充本账户的预测结果")
        card.body.addWidget(button)
        return card
