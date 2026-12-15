"""产量预测页：导入本账户的数据 → 现场拟合候选模型 → 推荐 → 用户自行采用。"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ...core import models, store
from ..dialogs import ManualProductionDialog
from ..widgets import KpiCard, LineChart, Pill, formula_panel, hline, legend_item
from .base import Page, make_card

PALETTE = ["#2F7D5B", "#C8862B", "#3F6E8C", "#8B5A9E", "#B65B4E", "#6B7F3A"]


class ProductionPage(Page):
    def __init__(self, user: dict, summary: dict, parent: QWidget | None = None):
        super().__init__(parent)
        self.user = user
        self.uid = user["id"]
        self.summary = summary
        self.country: str | None = None
        self.datasets = store.list_production(self.uid)
        self.cache: dict[str, dict] = {}
        self.expanded: set[str] = set()
        self.row_widgets: dict[str, QWidget] = {}
        self._build()
        self._refresh()

    # ------------------------------------------------------------------ 构建
    def _build(self) -> None:
        self.vbox.addWidget(self._build_toolbar())
        self.vbox.addWidget(self._build_empty_card())

        self.data_box = QWidget()
        column = QVBoxLayout(self.data_box)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(16)

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(14)
        self.kpi_rows = KpiCard("已导入记录", "—", "")
        self.kpi_best = KpiCard("推荐模型", "—", "按回测误差最小")
        self.kpi_chosen = KpiCard("当前采用", "—", "由你在表格里选定")
        self.kpi_pred = KpiCard("目标年预测", "—", "采用模型的预测值")
        for card in (self.kpi_rows, self.kpi_best, self.kpi_chosen, self.kpi_pred):
            kpi_row.addWidget(card, 1)
        column.addLayout(kpi_row)

        self.chart_card = make_card("产量走势与预测", "实线为导入的实际产量，虚线端点为采用的模型预测")
        self.legend_host = QWidget()
        self.legend_box = QHBoxLayout(self.legend_host)
        self.legend_box.setContentsMargins(0, 0, 0, 0)
        self.legend_box.setSpacing(14)
        self.chart_card.body.addWidget(self.legend_host)
        self.chart = LineChart()
        self.chart.setMinimumHeight(220)
        self.chart_card.body.addWidget(self.chart, 1)
        self.chart_caption = QLabel("")
        self.chart_caption.setObjectName("Caption")
        self.chart_caption.setWordWrap(True)
        self.chart_card.body.addWidget(self.chart_caption)
        column.addWidget(self.chart_card)

        self.table_card = make_card(
            "候选模型对比", "同一份数据、同一段回测；误差最小的一项标为推荐"
        )
        self.rows_host = QWidget()
        self.rows_box = QVBoxLayout(self.rows_host)
        self.rows_box.setContentsMargins(0, 0, 0, 0)
        self.rows_box.setSpacing(0)
        self.table_card.body.addWidget(self.rows_host)
        column.addWidget(self.table_card)

        self.note_card = make_card("数据与推荐口径")
        self.note_label = QLabel("")
        self.note_label.setObjectName("Caption")
        self.note_label.setWordWrap(True)
        self.note_card.body.addWidget(self.note_label)
        column.addWidget(self.note_card)

        self.vbox.addWidget(self.data_box)
        self.vbox.addStretch(1)

    def _build_toolbar(self) -> QWidget:
        card = make_card()
        row = QHBoxLayout()
        row.setSpacing(10)

        label = QLabel("国家")
        label.setObjectName("FieldLabel")
        self.country_box = QComboBox()
        self.country_box.setMinimumWidth(150)
        self.country_box.currentIndexChanged.connect(self._on_country_changed)

        self.import_btn = QPushButton("导入数据…")
        self.import_btn.setObjectName("Primary")
        self.import_btn.setCursor(Qt.PointingHandCursor)
        self.import_btn.clicked.connect(self._import)

        self.remove_btn = QPushButton("移除数据")
        self.remove_btn.setObjectName("Ghost")
        self.remove_btn.setCursor(Qt.PointingHandCursor)
        self.remove_btn.clicked.connect(self._remove)

        self.manual_btn = QPushButton("手动录入…")
        self.manual_btn.setObjectName("Ghost")
        self.manual_btn.setCursor(Qt.PointingHandCursor)
        self.manual_btn.setToolTip("按年手填，或从 Excel 直接粘贴")
        self.manual_btn.clicked.connect(self._manual)

        row.addWidget(label)
        row.addWidget(self.country_box)
        row.addSpacing(8)
        row.addWidget(self.import_btn)
        row.addWidget(self.manual_btn)
        row.addWidget(self.remove_btn)
        row.addStretch(1)
        row.addWidget(Pill("数据只存本账户目录", "neutral"))

        holder = QWidget()
        holder.setLayout(row)
        card.body.addWidget(holder)

        self.status = QLabel("")
        self.status.setObjectName("Caption")
        self.status.setWordWrap(True)
        self.status.setVisible(False)
        card.body.addWidget(self.status)
        return card

    def _build_empty_card(self) -> QWidget:
        self.empty_card = make_card("还没有导入产量数据")
        text = QLabel(
            "这个账户下还没有任何国家数据。点上方「导入数据…」选择一份 CSV：必需列是"
            "`年份` 与 `产量_吨`，国家名取文件名或「国家」列（例如 加拿大.csv）。"
            "可以再带 `五年均值_吨` 和若干特征列，带特征时会出现岭回归候选。"
            "\n程序把最后一个有产量的年份当作历史，目标年自动取它的下一年；示例文件在程序目录的「示例数据」文件夹。"
        )
        text.setObjectName("Caption")
        text.setWordWrap(True)
        self.empty_card.body.addWidget(text)

        action = QPushButton("导入第一个文件…")
        action.setObjectName("Primary")
        action.setCursor(Qt.PointingHandCursor)
        action.clicked.connect(self._import)
        button_row = QHBoxLayout()
        button_row.addWidget(action)
        button_row.addStretch(1)
        self.empty_card.body.addLayout(button_row)
        return self.empty_card

    # ------------------------------------------------------------------ 交互
    def reload(self) -> None:
        self.datasets = store.list_production(self.uid)
        self.cache.clear()
        self._refresh()

    def _on_country_changed(self, _index: int) -> None:
        code = self.country_box.currentData()
        if code:
            self.country = code
            self._refresh()

    def _import(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(
            self, "选择产量数据 CSV", str(Path.home() / "Documents"), "CSV 文件 (*.csv);;所有文件 (*)"
        )
        if not path:
            return
        try:
            info = store.import_production(self.uid, Path(path))
        except store.DatasetError as exc:
            QMessageBox.warning(self, "导入失败", str(exc))
            return

        self.datasets = store.list_production(self.uid)
        self.cache.pop(info["country"], None)
        self.country = info["country"]
        self.status.setText(
            f"已导入「{Path(path).name}」：{info['country']}，{info['rows']} 条记录"
            f"（{info['year_min']}–{info['year_max']}），已存到本账户 datasets 目录"
        )
        self.status.setVisible(True)
        self._refresh()

    def _manual(self) -> None:
        dialog = ManualProductionDialog(self, self.country or "")
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            info = store.save_production(self.uid, dialog.country_name(), dialog.points())
        except (store.DatasetError, ValueError) as exc:
            QMessageBox.warning(self, "保存失败", str(exc))
            return

        self.datasets = store.list_production(self.uid)
        self.cache.pop(info["country"], None)
        self.country = info["country"]
        self.status.setText(
            f"已保存手动录入的「{info['country']}」：{info['rows']} 个年份"
            f"（{info['year_min']}–{info['year_max']}），已存到本账户 datasets 目录"
        )
        self.status.setVisible(True)
        self._refresh()

    def _remove(self) -> None:
        country = self.country
        if not country or country not in self.datasets:
            return
        answer = QMessageBox.question(
            self, "移除数据", f"确定移除 {country} 的数据吗？文件与模型选择都会删除。"
        )
        if answer != QMessageBox.Yes:
            return
        store.remove_production(self.uid, country)
        self.datasets = store.list_production(self.uid)
        self.cache.pop(country, None)
        self.country = next(iter(self.datasets), None)
        self.status.setText(f"已移除 {country} 的数据")
        self.status.setVisible(True)
        self._refresh()

    def _adopt(self, key: str) -> None:
        if self.country:
            store.set_choice(self.uid, self.country, key)
            self._refresh()

    # ------------------------------------------------------------------ 刷新
    def _refresh(self) -> None:
        self._sync_countries()
        has_data = bool(self.datasets)
        self.empty_card.setVisible(not has_data)
        self.data_box.setVisible(has_data)
        self.remove_btn.setEnabled(has_data)
        if not has_data:
            self.status.setVisible(False)
            return

        result = self._result()
        chosen = store.get_choice(self.uid, self.country) if self.country else None
        self._render_kpis(result, chosen)
        self._render_table(result, chosen)
        self._render_chart(result, chosen)
        self._render_note(result, chosen)

    def _sync_countries(self) -> None:
        names = list(self.datasets)
        if self.country not in names:
            self.country = names[0] if names else None
        self.country_box.blockSignals(True)
        self.country_box.clear()
        for name in names:
            meta = self.datasets[name]
            self.country_box.addItem(f"{name}（{meta['rows']} 条）", name)
        index = self.country_box.findData(self.country) if self.country else -1
        if index >= 0:
            self.country_box.setCurrentIndex(index)
        self.country_box.blockSignals(False)

    def _result(self) -> dict:
        if not self.country:
            return {"target_year": None, "results": [], "best": None, "features": 0}
        result = self.cache.get(self.country)
        if result is None:
            points = store.load_production(self.uid, self.country)
            result = models.evaluate(points)
            self.cache[self.country] = result
        return result

    def _render_kpis(self, result: dict, chosen: str | None) -> None:
        meta = self.datasets.get(self.country, {})
        points = store.load_production(self.uid, self.country)
        years = [p["year"] for p in points]
        self.kpi_rows.set_value(f"{meta.get('rows', 0)} 条")
        self.kpi_rows.set_sub(f"{min(years)}–{max(years)} · 特征 {result.get('features', 0)} 项")

        best = next((r for r in result["results"] if r["key"] == result.get("best")), None)
        if best:
            self.kpi_best.set_value(best["label"])
            self.kpi_best.set_sub(f"回测 MAE {best['mae_wt']:.0f} 万吨（{best['n_backtest']} 次）")
        else:
            self.kpi_best.set_value("—")
            self.kpi_best.set_sub("样本不足，无法回测")

        picked = next((r for r in result["results"] if r["key"] == chosen), None)
        if picked:
            self.kpi_chosen.set_value(picked["label"])
            self.kpi_chosen.set_sub("可随时在表格里改选")
        else:
            self.kpi_chosen.set_value("未选定")
            self.kpi_chosen.set_sub("点表格里的「采用」")

        target = result.get("target_year")
        if target:
            self.kpi_pred.set_label(f"{target} 年预测")
        if picked and picked["pred_mt"] is not None:
            self.kpi_pred.set_value(f"{picked['pred_mt']:.2f} Mt")
            sub = []
            if picked.get("recent_err_pct") is not None:
                sub.append(f"{picked['recent_year']} 回测误差 {picked['recent_err_pct']:.2f}%")
            self.kpi_pred.set_sub(" · ".join(sub) or "采用模型的预测值")
        else:
            self.kpi_pred.set_value("—")
            self.kpi_pred.set_sub("该模型给不出目标年预测")

    def _render_table(self, result: dict, chosen: str | None) -> None:
        self._clear_rows()
        self.row_widgets = {}
        target = result.get("target_year") or "目标年"
        header = QWidget()
        head_row = QHBoxLayout(header)
        head_row.setContentsMargins(0, 4, 0, 6)
        head_row.setSpacing(10)
        title = QLabel("模型")
        title.setObjectName("FieldLabel")
        head_row.addWidget(title, 1)
        for text, width, align in (
            ("回测 MAE（万吨）", 100, Qt.AlignRight),
            (f"{result.get('recent_year', '')} 回测误差", 96, Qt.AlignRight),
            (f"{target} 预测（Mt）", 100, Qt.AlignRight),
            ("建议", 44, Qt.AlignCenter),
            ("公式", 44, Qt.AlignCenter),
        ):
            label = QLabel(text)
            label.setObjectName("FieldLabel")
            label.setFixedWidth(width)
            label.setAlignment(align | Qt.AlignVCenter)
            head_row.addWidget(label)
        op_label = QLabel("操作")
        op_label.setObjectName("FieldLabel")
        op_label.setFixedWidth(72)
        op_label.setAlignment(Qt.AlignCenter)
        head_row.addWidget(op_label)
        self.rows_box.addWidget(header)
        self.rows_box.addWidget(hline())

        for item in result["results"]:
            self.rows_box.addWidget(self._model_row(item, chosen))
            self.rows_box.addWidget(hline())

    def _model_row(self, item: dict, chosen: str | None) -> QWidget:
        holder = QWidget()
        outer = QVBoxLayout(holder)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        top = QWidget()
        row = QHBoxLayout(top)
        row.setContentsMargins(0, 6, 0, 6)
        row.setSpacing(10)

        name = QLabel(item["label"])
        name.setStyleSheet(
            "font-weight: 600; color: #1F2D28;" if item["recommended"] else "color: #1F2D28;"
        )
        row.addWidget(name, 1)

        mae = QLabel(f"{item['mae_wt']:.2f}" if item["mae_wt"] is not None else "—")
        mae.setStyleSheet("color: #43524B;")
        mae.setFixedWidth(100)
        mae.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row.addWidget(mae)

        recent = QLabel(
            f"{item['recent_err_pct']:.2f}%" if item.get("recent_err_pct") is not None else "—"
        )
        recent.setStyleSheet("color: #43524B;")
        recent.setFixedWidth(96)
        recent.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row.addWidget(recent)

        pred = QLabel(f"{item['pred_mt']:.2f}" if item["pred_mt"] is not None else "—")
        pred.setStyleSheet("color: #1E6B4F; font-weight: 600;")
        pred.setFixedWidth(100)
        pred.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row.addWidget(pred)

        advice = QLabel("推荐" if item["recommended"] else "")
        advice.setStyleSheet("color: #1E6B4F; font-weight: 600;")
        advice.setFixedWidth(44)
        advice.setAlignment(Qt.AlignCenter)
        row.addWidget(advice)

        detail = self._formula_detail(item["key"])
        expanded = item["key"] in self.expanded
        toggle = QPushButton("收起" if expanded else "公式")
        toggle.setObjectName("Link")
        toggle.setFixedWidth(44)
        toggle.setCursor(Qt.PointingHandCursor)
        toggle.clicked.connect(
            lambda _checked=False, key=item["key"], button=toggle, panel=detail: self._toggle_formula(
                key, button, panel
            )
        )
        row.addWidget(toggle)

        button = QPushButton("已采用" if item["key"] == chosen else "采用")
        button.setObjectName(
            "ChipPrimary" if item["recommended"] and item["key"] != chosen else "ChipGhost"
        )
        button.setFixedSize(72, 30)
        button.setEnabled(item["key"] != chosen)
        button.setCursor(Qt.PointingHandCursor if item["key"] != chosen else Qt.ArrowCursor)
        if item["key"] != chosen:
            button.clicked.connect(lambda _checked=False, k=item["key"]: self._adopt(k))
        row.addWidget(button, 0, Qt.AlignRight)

        detail.setVisible(expanded)
        outer.addWidget(top)
        outer.addWidget(detail)
        self.row_widgets[item["key"]] = holder
        return holder

    def _formula_detail(self, key: str) -> QWidget:
        target = self._result().get("target_year")
        points = store.load_production(self.uid, self.country) if self.country else []
        detail = models.model_detail(key, points, target) if target else None
        if not detail:
            hint = QLabel("当前数据不足以给出这个模型的公式（样本或特征不够）。")
            hint.setObjectName("Caption")
            hint.setWordWrap(True)
            return hint
        return formula_panel(detail)

    def _toggle_formula(self, key: str, button: QPushButton, panel: QWidget) -> None:
        if key in self.expanded:
            self.expanded.discard(key)
            panel.setVisible(False)
            button.setText("公式")
        else:
            self.expanded.add(key)
            panel.setVisible(True)
            button.setText("收起")

    def _render_chart(self, result: dict, chosen: str | None) -> None:
        points = store.load_production(self.uid, self.country) if self.country else []
        labelled = [(p["year"], p["production"]) for p in points if p["production"]]
        if not labelled:
            return
        picked = next((r for r in result["results"] if r["key"] == chosen), None)
        target = result.get("target_year")

        while self.legend_box.count():
            item = self.legend_box.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self.legend_box.addWidget(legend_item("#1E6B4F", "实际产量"))
        if picked and picked["pred_mt"] is not None:
            self.legend_box.addWidget(legend_item("#D9A03C", "预测", dashed=True))
        self.legend_box.addStretch(1)

        years = [year for year, _ in labelled]
        labels = [str(year) for year in years]
        values = [value / 1e6 for _, value in labelled]
        split = len(years) - 1
        series = [{"name": "实际产量", "color": "#1E6B4F", "points": list(zip(labels, values))}]

        if picked and picked["pred_mt"] is not None and target:
            labels = labels + [str(target)]
            projected = [(label, None) for label in labels]
            projected[split] = (labels[split], values[-1])
            projected[-1] = (str(target), picked["pred_mt"])
            series.append(
                {
                    "name": f"{picked['label']}预测",
                    "color": "#D9A03C",
                    "points": projected,
                    "dashed": True,
                    "markers": [split, len(labels) - 1],
                }
            )

        ticks = [
            (i, label)
            for i, label in enumerate(labels)
            if i < len(years) and years[i] % 5 == 0
        ]
        self.chart.set_data(series, ticks, split)
        self.chart_caption.setText(
            f"{self.chart_caption_text(result, picked)}" if picked else ""
        )

    def chart_caption_text(self, result: dict, picked: dict | None) -> str:
        if not picked or picked.get("pred_mt") is None:
            return "尚未选择模型，选择后这里显示目标年的预测值"
        years = [p["year"] for p in store.load_production(self.uid, self.country)]
        last = years[-1]
        points = store.load_production(self.uid, self.country)
        last_value = next((p["production"] for p in points if p["year"] == last), None)
        text = f"{last} 年实际 {last_value / 1e6:.2f} Mt" if last_value else ""
        return f"{text} → {result.get('target_year')} 年预测 {picked['pred_mt']:.2f} Mt（{picked['label']}）"

    def _render_note(self, result: dict, chosen: str | None) -> None:
        meta = self.datasets.get(self.country, {})
        parts = [
            f"数据来源：本账户导入的 {self.country}（{meta.get('rows', 0)} 条，{meta.get('filename', '')}）。",
            f"目标年：{result.get('target_year')}（导入数据的最后一年有产量时，目标年自动取它的下一年）。",
            "推荐依据：2016 年至目标年的滚动回测 MAE，最小者标「推荐」；采用哪个由你决定。",
        ]
        if chosen:
            parts.append(f"当前采用：{models.MODEL_LABELS.get(chosen, chosen)}。")
        else:
            parts.append("还没有选定模型：先点一行「采用」，预测卡与曲线才会给出目标年结果。")
        self.note_label.setText(" ".join(parts))

    def _clear_rows(self) -> None:
        while self.rows_box.count():
            item = self.rows_box.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
