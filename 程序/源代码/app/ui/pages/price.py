"""价格预测页：导入本账户的月度出口单价，共用回归、12 步递推与区间。"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ... import config
from ...core import models, stats, store
from ..dialogs import ManualPriceDialog
from ..widgets import (
    KpiCard,
    LineChart,
    Pill,
    fit_table,
    legend_item,
    make_table,
    set_rows,
    stretch_columns,
)
from .base import Page, make_card

PALETTE = ["#C8862B", "#2F7D5B", "#3F6E8C", "#8B5A9E", "#B65B4E", "#6B7F3A"]


def color_of(index: int) -> str:
    return PALETTE[index % len(PALETTE)]


class PricePage(Page):
    def __init__(self, user: dict, summary: dict, parent: QWidget | None = None):
        super().__init__(parent)
        self.user = user
        self.uid = user["id"]
        self.summary = summary
        self.result = None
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
        self.kpi_samples = KpiCard("样本", "—", "国家—月观测")
        self.kpi_countries = KpiCard("覆盖国家", "—", "来自导入文件")
        self.kpi_beta = KpiCard("β₁ 上期本国价", "—", "共用斜率")
        self.kpi_hrw = KpiCard("β₂ 上期基准价", "—", "共用斜率")
        for card in (self.kpi_samples, self.kpi_countries, self.kpi_beta, self.kpi_hrw):
            kpi_row.addWidget(card, 1)
        column.addLayout(kpi_row)

        self.formula_card = make_card(
            "模型公式与回归显著性",
            "共用斜率、各国截距的最小二乘回归；系数显著性用 t 检验，整体用 F 检验",
        )
        self.formula_label = QLabel("")
        self.formula_label.setObjectName("Formula")
        self.formula_label.setTextFormat(Qt.RichText)
        self.formula_label.setWordWrap(True)
        self.formula_card.body.addWidget(self.formula_label)
        self.fitted_label = QLabel("")
        self.fitted_label.setObjectName("FormulaFit")
        self.fitted_label.setTextFormat(Qt.RichText)
        self.fitted_label.setWordWrap(True)
        self.formula_card.body.addWidget(self.fitted_label)
        self.reg_table = make_table(
            ["参数", "估计", "标准误", "t", "p", "显著性"],
            widths=[150, 0, 0, 0, 0, 0],
        )
        stretch_columns(self.reg_table, [1, 2, 3, 4, 5])
        self.formula_card.body.addWidget(self.reg_table)
        self.reg_note = QLabel("")
        self.reg_note.setObjectName("Caption")
        self.reg_note.setWordWrap(True)
        self.formula_card.body.addWidget(self.reg_note)
        column.addWidget(self.formula_card)

        self.chart_card = make_card("价格走势与预测", "实线为导入的历史，虚线为本次预测")
        self.legend_host = QWidget()
        self.legend_box = QHBoxLayout(self.legend_host)
        self.legend_box.setContentsMargins(0, 0, 0, 0)
        self.legend_box.setSpacing(14)
        self.chart_card.body.addWidget(self.legend_host)
        self.chart = LineChart()
        self.chart.setMinimumHeight(200)
        self.chart_card.body.addWidget(self.chart, 1)
        column.addWidget(self.chart_card)

        self.backtest_card = make_card("回测误差", "逐月滚动，只用当月之前的数据")
        self.backtest = make_table(
            ["国家", "MAE", "RMSE", "区间半宽"],
            widths=[96, 66, 66, 86],
            stretch_col=3,
        )
        self.backtest_card.body.addWidget(self.backtest)
        column.addWidget(self.backtest_card)

        top = QHBoxLayout()
        top.setSpacing(16)

        self.forecast_card = make_card("逐月预测", "美元/吨 · 递归 12 步")
        self.forecast_host = QWidget()
        self.forecast_box = QVBoxLayout(self.forecast_host)
        self.forecast_box.setContentsMargins(0, 0, 0, 0)
        self.forecast_box.setSpacing(0)
        self.forecast_card.body.addWidget(self.forecast_host)
        top.addWidget(self.forecast_card, 7)

        side = QVBoxLayout()
        side.setSpacing(16)
        self.interval_card = make_card("名义 95% 区间（前 3 步）", "按回测误差，步数开方放大")
        self.interval = make_table(
            ["目标月", "国家", "点预测", "下限", "上限"],
            widths=[78, 76, 0, 0, 0],
        )
        stretch_columns(self.interval, [2, 3, 4])
        self.interval_card.body.addWidget(self.interval)
        side.addWidget(self.interval_card)
        side.addStretch(1)
        top.addLayout(side, 5)
        column.addLayout(top)

        self.note_card = make_card("口径说明")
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

        self.import_btn = QPushButton("导入价格数据…")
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
        self.manual_btn.setToolTip("粘贴或手写「月份, 国家, 出口单价」表格")
        self.manual_btn.clicked.connect(self._manual)

        label = QLabel("情景基准价")
        label.setObjectName("FieldLabel")
        self.hrw_box = QDoubleSpinBox()
        self.hrw_box.setRange(0, 2000)
        self.hrw_box.setDecimals(0)
        self.hrw_box.setSingleStep(5)
        self.hrw_box.setFixedWidth(96)
        self.hrw_box.setToolTip("预测期假设的基准价；默认取导入数据的最后一个月")
        self.hrw_box.valueChanged.connect(self._on_hrw_changed)

        row.addWidget(self.import_btn)
        row.addWidget(self.manual_btn)
        row.addWidget(self.remove_btn)
        row.addSpacing(8)
        row.addWidget(label)
        row.addWidget(self.hrw_box)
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
        self.empty_card = make_card("还没有导入价格数据")
        text = QLabel(
            "价格数据也由账户自己导入。一份 CSV 里可以放多个国家，必需列："
            "`月份`（如 2026-09）、`国家`、`出口单价`；再带一列 `基准价`（世界银行 HRW 月度价）。"
            "程序按共用斜率、各国截距的回归现场拟合，并递推 12 个月。"
            "\n示例文件在程序目录的「示例数据」文件夹：出口单价.csv。"
        )
        text.setObjectName("Caption")
        text.setWordWrap(True)
        self.empty_card.body.addWidget(text)

        action = QPushButton("导入价格文件…")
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
        self._refresh()

    def _on_hrw_changed(self, _value: float) -> None:
        if self.result is not None:
            self._compute()

    def _import(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(
            self, "选择价格数据 CSV", str(Path.home() / "Documents"), "CSV 文件 (*.csv);;所有文件 (*)"
        )
        if not path:
            return
        try:
            info = store.import_price(self.uid, Path(path))
        except store.DatasetError as exc:
            QMessageBox.warning(self, "导入失败", str(exc))
            return
        self.result = None
        self.status.setText(
            f"已导入「{Path(path).name}」：{info['rows']} 个月、{len(info['countries'])} 个国家"
            f"（{info['months'][0]} → {info['months'][-1]}）"
        )
        self.status.setVisible(True)
        self._refresh()

    def _manual(self) -> None:
        template = (
            "月份,国家,出口单价,基准价\n"
            "2026-07,美国,300,340\n"
            "2026-08,美国,305,345\n"
        )
        dialog = ManualPriceDialog(self, template)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        path = config.data_root() / "_manual_price.csv"
        try:
            path.write_text(dialog.text() + "\n", encoding="utf-8-sig")
            info = store.import_price(self.uid, path)
        except (store.DatasetError, OSError) as exc:
            QMessageBox.warning(self, "保存失败", str(exc))
            return
        finally:
            if path.exists():
                path.unlink()
        self.result = None
        self.status.setText(
            f"已保存手动录入的价格：{info['rows']} 个月、{len(info['countries'])} 个国家"
            f"（{info['months'][0]} → {info['months'][-1]}）"
        )
        self.status.setVisible(True)
        self._refresh()

    def _remove(self) -> None:
        if not store.has_price(self.uid):
            return
        answer = QMessageBox.question(self, "移除数据", "确定移除本账户的价格数据吗？")
        if answer != QMessageBox.Yes:
            return
        store.remove_price(self.uid)
        self.result = None
        self.status.setText("已移除价格数据")
        self.status.setVisible(True)
        self._refresh()

    # ------------------------------------------------------------------ 刷新
    def _refresh(self) -> None:
        has_data = store.has_price(self.uid)
        self.empty_card.setVisible(not has_data)
        self.data_box.setVisible(has_data)
        self.remove_btn.setEnabled(has_data)
        self.hrw_box.setEnabled(has_data)
        if not has_data:
            self.status.setVisible(False)
            return
        if self.result is None:
            self._compute()
        else:
            self._render()

    def _compute(self) -> None:
        parsed = store.load_price(self.uid)
        if parsed is None:
            return
        scenario = float(self.hrw_box.value()) if self.result is not None else None
        try:
            result = models.evaluate_price(parsed, scenario_hrw=scenario)
        except ValueError as exc:
            QMessageBox.warning(self, "数据不足", str(exc))
            return
        if self.result is None:
            self.hrw_box.blockSignals(True)
            self.hrw_box.setValue(float(result.get("last_hrw") or 0))
            self.hrw_box.blockSignals(False)
        self.result = result
        self._render()

    def _render(self) -> None:
        result = self.result
        countries = result["countries"]
        self.kpi_samples.set_value(str(result["samples"]))
        self.kpi_samples.set_sub(f"{result['months'][0]} → {result['months'][-1]}")
        self.kpi_countries.set_value(str(len(countries)))
        self.kpi_countries.set_sub(" · ".join(countries))
        self.kpi_beta.set_value(f"{result['fit']['beta1']:.4f}")
        self.kpi_hrw.set_value(f"{result['fit']['beta2']:.4f}")
        self.kpi_beta.set_sub("上期本国出口单价")
        self.kpi_hrw.set_sub(f"情景基准价 {result.get('scenario_hrw') or 0:.0f} 美元/吨")

        self._render_forecast(countries)
        self._render_backtest(countries)
        self._render_interval()
        self._render_chart(countries)
        self._render_formula(countries)
        self._render_note(countries)

    def _render_forecast(self, countries: list[str]) -> None:
        while self.forecast_box.count():
            item = self.forecast_box.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()

        header = QWidget()
        row = QHBoxLayout(header)
        row.setContentsMargins(0, 4, 0, 6)
        row.setSpacing(10)
        for text, width, align in (
            ("目标月", 84, Qt.AlignLeft),
            ("步数", 40, Qt.AlignLeft),
            ("结果类型", 120, Qt.AlignLeft),
        ):
            label = QLabel(text)
            label.setObjectName("FieldLabel")
            label.setFixedWidth(width)
            label.setAlignment(align | Qt.AlignVCenter)
            row.addWidget(label)
        for country in countries:
            label = QLabel(country)
            label.setObjectName("FieldLabel")
            label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            row.addWidget(label, 1)
        self.forecast_box.addWidget(header)
        self.forecast_box.addWidget(_divider())

        for item in self.result.get("forecast", []):
            line = QWidget()
            body = QHBoxLayout(line)
            body.setContentsMargins(0, 5, 0, 5)
            body.setSpacing(10)
            month = QLabel(item["month"])
            month.setStyleSheet("color: #1F2D28; font-weight: 600;")
            month.setFixedWidth(84)
            step = QLabel(str(item["step"]))
            step.setStyleSheet("color: #43524B;")
            step.setFixedWidth(40)
            kind = QLabel(item["kind"])
            kind.setStyleSheet("color: #7D8C85;")
            kind.setFixedWidth(120)
            body.addWidget(month)
            body.addWidget(step)
            body.addWidget(kind)
            for index, country in enumerate(countries):
                value = item["prices"].get(country)
                label = QLabel(f"{value:.1f}" if value is not None else "—")
                label.setStyleSheet(f"color: {color_of(index)};")
                label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
                body.addWidget(label, 1)
            self.forecast_box.addWidget(line)
            self.forecast_box.addWidget(_divider())

        self.forecast_box.addStretch(1)

    def _render_backtest(self, countries: list[str]) -> None:
        rows = []
        for country in countries:
            stat = self.result["backtest"].get(country, {})
            rows.append(
                [
                    country,
                    _fmt(stat.get("mae")),
                    _fmt(stat.get("rmse")),
                    f"±{_fmt(stat.get('half'))}" if stat.get("half") is not None else "—",
                ]
            )
        set_rows(self.backtest, rows, column_colors={3: "#43524B"}, bold_columns={0})
        fit_table(self.backtest)

    def _render_interval(self) -> None:
        rows = []
        for item in self.result.get("intervals", []):
            rows.append(
                [
                    item["month"],
                    item["country"],
                    f"{item['point']:.1f}",
                    f"{item['low']:.1f}",
                    f"{item['high']:.1f}",
                ]
            )
        set_rows(self.interval, rows, column_colors={2: "#43524B"}, bold_columns={0})
        fit_table(self.interval)
        self.interval_card.setVisible(bool(rows))

    def _render_chart(self, countries: list[str]) -> None:
        result = self.result
        while self.legend_box.count():
            item = self.legend_box.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        for index, country in enumerate(countries):
            self.legend_box.addWidget(legend_item(color_of(index), country))
        self.legend_box.addWidget(legend_item("#9A8F78", "预测（虚线）", dashed=True))
        self.legend_box.addStretch(1)

        months = [item["month"] for item in result["history"]]
        forecast = result["forecast"]
        labels = months + [item["month"] for item in forecast]
        split = len(months) - 1
        series = []
        for index, country in enumerate(countries):
            color = color_of(index)
            actual = [
                (labels[i], result["history"][i]["countries"].get(country))
                if i < len(months)
                else (labels[i], None)
                for i in range(len(labels))
            ]
            projected: list[tuple[str, float | None]] = [(label, None) for label in labels]
            projected[split] = (labels[split], result["history"][-1]["countries"].get(country))
            for offset, item in enumerate(forecast, start=1):
                projected[split + offset] = (
                    labels[split + offset],
                    item["prices"].get(country),
                )
            series.append({"name": country, "color": color, "points": actual})
            series.append(
                {"name": f"{country}预测", "color": color, "points": projected, "dashed": True}
            )
        ticks = [(i, label[:4]) for i, label in enumerate(labels) if label.endswith("-01")]
        if ticks and ticks[0][0] > 6:
            ticks.insert(0, (0, labels[0][:4]))
        self.chart.set_data(series, ticks, split)

    def _render_formula(self, countries: list[str]) -> None:
        result = self.result
        fit = result["fit"]
        reg = fit.get("stats") or {}
        self.formula_label.setText(
            "P̂<sub>i,t</sub> = α<sub>i</sub> + β<sub>1</sub>·P<sub>i,t−1</sub> + "
            "β<sub>2</sub>·W<sub>t−1</sub>"
            "　<span style='color:#7D8C85;'>（P 为出口单价，W 为 HRW 基准价，t 为月份）</span>"
        )
        terms = "　".join(
            f"{name}：{value:.2f}" for name, value in fit["intercepts"].items()
        )
        self.fitted_label.setText(
            f"β<sub>1</sub> = {fit['beta1']:.4f}，β<sub>2</sub> = {fit['beta2']:.4f}，"
            f"α<sub>i</sub> = {terms}"
        )

        rows = []
        for param in reg.get("params", []):
            rows.append(
                [
                    param["name"],
                    f"{param['value']:.4f}",
                    _fmt(param.get("se"), 4),
                    _fmt(param.get("t"), 2),
                    stats.p_text(param.get("p")),
                    "显著" if (param.get("p") is not None and param["p"] < 0.05) else "不显著",
                ]
            )
        set_rows(self.reg_table, rows, column_colors={5: "#1E6B4F"}, bold_columns={0})
        fit_table(self.reg_table)

        self.reg_note.setText(
            f"n = {reg.get('n', '—')} 个国家—月观测，"
            f"R² = {stats.fmt(reg.get('r2'), 4)}，调整 R² = {stats.fmt(reg.get('adj_r2'), 4)}，"
            f"F = {stats.fmt(reg.get('f'), 1)}（p {_p_text(reg.get('p_f'))}），"
            f"残差标准差 s = {stats.fmt(reg.get('s'))} 美元/吨。"
            "p < 0.05 说明该系数在 5% 水平显著；F 检验针对整个回归。"
        )

    def _render_note(self, countries: list[str]) -> None:
        result = self.result
        note = (
            f"回归式 P̂ᵢ,ₜ = αᵢ + β₁·Pᵢ,ₜ₋₁ + β₂·Wₜ₋₁：β₁={result['fit']['beta1']:.4f}、"
            f"β₂={result['fit']['beta2']:.4f}，截距 "
            + "、".join(f"{name} {value:.2f}" for name, value in result["fit"]["intercepts"].items())
            + f"。回测 {result['backtest'].get(countries[0], {}).get('n', 0)} 个月，只用当月之前的数据。"
            "预测期把基准价固定在情景值（默认取数据最后一个月），属于情景推演；"
            "步数越大误差越大，区间按 √步数 放大（表中只列前 3 步，后续步数按同一规则继续放大）。"
        )
        self.note_label.setText(note)


def _divider() -> QWidget:
    from ..widgets import hline

    return hline()


def _fmt(value, digits: int = 2) -> str:
    if value is None:
        return "—"
    return f"{value:.{digits}f}"


def _p_text(value) -> str:
    if value is None:
        return "—"
    if value < 0.001:
        return "＜0.001"
    return f"= {value:.3f}"
