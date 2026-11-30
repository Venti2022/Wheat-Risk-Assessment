"""数据导出页：把当前账户下的预测结果导出为 CSV。"""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from ... import config
from .base import Page, make_card

COUNTRIES = {"CAN": "加拿大", "USA": "美国", "AUS": "澳大利亚"}


class ReportPage(Page):
    def __init__(self, user: dict, summary: dict, parent: QWidget | None = None):
        super().__init__(parent)
        self.user = user
        self.summary = summary
        self._build()

    # ------------------------------------------------------------------ 构建
    def _build(self) -> None:
        export_card = make_card(
            "导出当前结果", "生成 CSV 文件，写到本账户的个人目录，不与其他账户混用"
        )
        row = QHBoxLayout()
        row.setSpacing(10)
        entries = (
            ("导出价格预测", self._export_price),
            ("导出产量选型", self._export_production),
            ("导出回测误差", self._export_backtest),
        )
        for text, handler in entries:
            button = QPushButton(text)
            button.setObjectName("Ghost")
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(handler)
            row.addWidget(button)
        row.addStretch(1)
        export_card.body.addLayout(row)

        self.status = QLabel("尚未导出。")
        self.status.setObjectName("Caption")
        self.status.setWordWrap(True)
        export_card.body.addWidget(self.status)
        self.vbox.addWidget(export_card)

        content_card = make_card("导出内容")
        lines = (
            ("价格预测", "目标月、步数、结果类型、美国 / 加拿大 / 澳大利亚预测单价（美元/吨），12 期。"),
            ("产量选型", "国家、候选模型、历史 MAE（万吨）、2025 误差率、结论（采用 / 备选）。"),
            ("回测误差", "预测步数、国家、MAE、RMSE、平均误差、误差标准差、名义 95% 区间半宽。"),
        )
        for title, detail in lines:
            row = QHBoxLayout()
            row.setSpacing(12)
            name = QLabel(title)
            name.setObjectName("H3")
            name.setFixedWidth(84)
            text = QLabel(detail)
            text.setObjectName("Caption")
            text.setWordWrap(True)
            row.addWidget(name, 0, Qt.AlignTop)
            row.addWidget(text, 1)
            content_card.body.addLayout(row)
        self.vbox.addWidget(content_card)

        note_card = make_card("说明")
        note = QLabel(
            "三份 CSV 都取自当前程序内置的建模结果；文件按时间戳命名，重复导出不会覆盖旧文件。"
            "阶段汇报 PPT 由小组另行制作，程序不再生成 PPT。"
        )
        note.setObjectName("Caption")
        note.setWordWrap(True)
        note_card.body.addWidget(note)
        self.vbox.addWidget(note_card)
        self.vbox.addStretch(1)

    # ------------------------------------------------------------------ 导出
    def _export_price(self) -> None:
        header = ["目标月", "步数", "结果类型", "美国", "加拿大", "澳大利亚"]
        rows = [
            [
                item.get("month", ""),
                item.get("step", ""),
                item.get("kind", ""),
                f"{item.get('USA', 0):.1f}",
                f"{item.get('CAN', 0):.1f}",
                f"{item.get('AUS', 0):.1f}",
            ]
            for item in self.summary.get("price", {}).get("forecast", [])
        ]
        self._write("价格预测", header, rows)

    def _export_production(self) -> None:
        header = ["国家", "候选模型", "历史 MAE（万吨）", "2025 误差率", "结论"]
        rows = []
        for code, items in self.summary.get("production", {}).get("candidates", {}).items():
            for item in items:
                rows.append(
                    [
                        COUNTRIES.get(code, code),
                        item.get("model", ""),
                        f"{item.get('mae_wt', 0):.2f}",
                        f"{item.get('err_pct', 0):.2f}%",
                        "采用" if item.get("adopted") else "备选",
                    ]
                )
        self._write("产量选型", header, rows)

    def _export_backtest(self) -> None:
        header = ["步数", "国家", "MAE", "RMSE", "平均误差", "误差标准差", "区间半宽"]
        rows = [
            [
                row.get("step", ""),
                COUNTRIES.get(row.get("country", ""), row.get("country", "")),
                f"{row.get('mae', 0):.2f}",
                f"{row.get('rmse', 0):.2f}",
                f"{row.get('bias', 0):.2f}",
                f"{row.get('sd', 0):.2f}",
                f"{row.get('half', 0):.2f}",
            ]
            for row in self.summary.get("price", {}).get("backtest", [])
        ]
        self._write("回测误差", header, rows)

    def _write(self, name: str, header: list[str], rows: list[list]) -> None:
        target_dir: Path = config.user_dir(self.user["id"]) / "导出"
        target_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = target_dir / f"{name}_{stamp}.csv"
        with path.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(header)
            writer.writerows(rows)
        try:
            shown = path.relative_to(config.data_root())
        except ValueError:
            shown = path
        self.status.setText(f"已导出 {len(rows)} 行到 {shown}")
