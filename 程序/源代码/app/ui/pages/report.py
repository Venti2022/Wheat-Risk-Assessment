"""数据导出页：把当前账户下的数据与预测结果导出为 CSV。"""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from ... import config
from ...core import models, report as core_report, report_charts, store
from .base import Page, make_card


class ReportPage(Page):
    def __init__(self, user: dict, summary: dict, parent: QWidget | None = None):
        super().__init__(parent)
        self.user = user
        self.uid = user["id"]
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

        report_card = make_card(
            "分析报告", "把本账户的数据、模型对比与预测结果排成一份可直接打印的 PDF"
        )
        report_row = QHBoxLayout()
        report_row.setSpacing(10)
        make_button = QPushButton("生成分析报告（PDF）")
        make_button.setObjectName("Primary")
        make_button.setCursor(Qt.PointingHandCursor)
        make_button.clicked.connect(self._generate_report)
        open_button = QPushButton("打开导出目录")
        open_button.setObjectName("Ghost")
        open_button.setCursor(Qt.PointingHandCursor)
        open_button.clicked.connect(self._open_export_dir)
        report_row.addWidget(make_button)
        report_row.addWidget(open_button)
        report_row.addStretch(1)
        report_card.body.addLayout(report_row)

        self.report_status = QLabel(
            "报告包含：数据概览、各国候选模型对比与采用公式、误差分析（残差诊断、"
            "不确定度、回归显著性）、价格回归与 12 步预测、供给风险与结论；"
            "并配产量走势、价格走势与残差图。生成后会自动打开，也可以直接打印。"
        )
        self.report_status.setObjectName("Caption")
        self.report_status.setWordWrap(True)
        report_card.body.addWidget(self.report_status)
        self.vbox.addWidget(report_card)

        content_card = make_card("导出内容")
        lines = (
            ("价格预测", "目标月、步数、结果类型，以及导入文件中每个国家的预测单价（美元/吨）。"),
            ("产量选型", "本账户导入的每个国家：候选模型、回测 MAE、最近一年误差、目标年预测、结论。"),
            ("回测误差", "价格逐月回测的 MAE、RMSE、平均误差、标准差与名义 95% 区间半宽。"),
            ("分析报告", "PDF：数据概览、模型对比与采用公式、误差分析、价格预测、供给风险与结论，可直接打印。"),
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
            "三份 CSV 与一份 PDF 都由本账户导入的数据现场算出；文件按时间戳命名，重复导出不会覆盖旧文件。"
            "阶段汇报 PPT 由小组另行制作，程序不再生成 PPT。"
        )
        note.setObjectName("Caption")
        note.setWordWrap(True)
        note_card.body.addWidget(note)
        self.vbox.addWidget(note_card)
        self.vbox.addStretch(1)

    # ------------------------------------------------------------------ 导出
    def _export_price(self) -> None:
        parsed = store.load_price(self.uid)
        if parsed is None:
            self.status.setText("还没有导入价格数据：先到「价格预测」页导入 CSV。")
            return
        result = models.evaluate_price(parsed)
        countries = result["countries"]
        header = ["目标月", "步数", "结果类型", *countries]
        rows = [
            [
                item["month"],
                item["step"],
                item["kind"],
                *[f"{item['prices'].get(name, ''):.1f}" if name in item["prices"] else "" for name in countries],
            ]
            for item in result["forecast"]
        ]
        self._write("价格预测", header, rows)

    def _export_production(self) -> None:
        datasets = store.list_production(self.uid)
        if not datasets:
            self.status.setText("还没有导入产量数据：先到「产量预测」页导入 CSV。")
            return
        header = ["国家", "候选模型", "回测 MAE（万吨）", "最近一年误差", "目标年", "目标年预测（Mt）", "结论"]
        rows = []
        for country, _meta in datasets.items():
            result = models.evaluate(store.load_production(self.uid, country))
            chosen = store.get_choice(self.uid, country)
            for item in result["results"]:
                if item["key"] == chosen:
                    verdict = "已采用"
                elif item["recommended"]:
                    verdict = "推荐"
                else:
                    verdict = "备选"
                rows.append(
                    [
                        country,
                        item["label"],
                        f"{item['mae_wt']:.2f}" if item["mae_wt"] is not None else "—",
                        f"{item['recent_err_pct']:.2f}%"
                        if item.get("recent_err_pct") is not None
                        else "—",
                        result.get("target_year", ""),
                        f"{item['pred_mt']:.2f}" if item["pred_mt"] is not None else "—",
                        verdict,
                    ]
                )
        self._write("产量选型", header, rows)

    def _export_backtest(self) -> None:
        parsed = store.load_price(self.uid)
        if parsed is None:
            self.status.setText("还没有导入价格数据：先到「价格预测」页导入 CSV。")
            return
        result = models.evaluate_price(parsed)
        header = ["国家", "MAE", "RMSE", "平均误差", "误差标准差", "区间半宽", "回测月数"]
        rows = [
            [
                country,
                f"{stat.get('mae', 0):.2f}",
                f"{stat.get('rmse', 0):.2f}",
                f"{stat.get('bias', 0):+.2f}",
                f"{stat.get('sd', 0):.2f}",
                f"{stat.get('half', 0):.2f}",
                stat.get("n", 0),
            ]
            for country, stat in result["backtest"].items()
        ]
        self._write("回测误差", header, rows)

    def _generate_report(self) -> None:
        datasets = store.list_production(self.uid)
        price = None
        if store.has_price(self.uid):
            parsed = store.load_price(self.uid)
            if parsed is not None:
                price = models.evaluate_price(parsed)
        if not datasets and price is None:
            self.report_status.setText("还没有任何数据：先到「产量预测」或「价格预测」页导入。")
            return

        production = []
        for country, _meta in datasets.items():
            points = store.load_production(self.uid, country)
            result = models.evaluate(points)
            chosen = store.get_choice(self.uid, country)
            label = next((r["label"] for r in result["results"] if r["key"] == chosen), None)
            production.append(
                {
                    "country": country,
                    "rows": len(points),
                    "year_min": points[0]["year"] if points else "",
                    "year_max": points[-1]["year"] if points else "",
                    "result": result,
                    "chosen": chosen,
                    "chosen_label": label,
                    "points": points,
                }
            )

        charts: dict[str, object] = {}
        names: dict[str, str] = {}
        for index, item in enumerate(production):
            key = f"prod:{item['country']}"
            name = f"chart_prod_{index}.png"
            charts[name] = report_charts.production_chart(
                item["points"], item["result"], item["chosen"]
            )
            names[key] = name
        if price:
            charts["chart_price.png"] = report_charts.price_chart(price)
            names["price"] = "chart_price.png"
        if production:
            charts["chart_residual.png"] = report_charts.residual_chart(production)
            names["residual"] = "chart_residual.png"

        text = core_report.build_html(self.user, production, price, chart_names=names)
        path = core_report.report_path(self.uid)
        core_report.render_pdf(text, path, charts)
        try:
            shown = path.relative_to(config.data_root())
        except ValueError:
            shown = path
        self.report_status.setText(f"已生成报告：{shown}（已用系统阅读器打开，可直接打印）")
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def _open_export_dir(self) -> None:
        folder = config.user_dir(self.uid) / "导出"
        folder.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def _write(self, name: str, header: list[str], rows: list[list]) -> None:
        target_dir: Path = config.user_dir(self.uid) / "导出"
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
