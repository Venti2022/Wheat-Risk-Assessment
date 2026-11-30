"""产量预测页：导入本账户的数据 → 现场拟合候选模型 → 推荐 → 用户自行采用。"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ...core import models, store
from ..widgets import KpiCard, Pill, hline
from .base import Page, make_card


class ProductionPage(Page):
    def __init__(self, user: dict, summary: dict, parent: QWidget | None = None):
        super().__init__(parent)
        self.user = user
        self.uid = user["id"]
        self.summary = summary
        self.code = "CAN"
        self.datasets = store.list_datasets(self.uid)
        self.cache: dict[str, dict] = {}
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
        for code in store.COUNTRY_ORDER:
            self.country_box.addItem(store.COUNTRY_NAMES[code], code)
        self.country_box.currentIndexChanged.connect(self._on_country_changed)

        self.import_btn = QPushButton("导入数据…")
        self.import_btn.setObjectName("Primary")
        self.import_btn.setCursor(Qt.PointingHandCursor)
        self.import_btn.clicked.connect(self._import)

        self.remove_btn = QPushButton("移除数据")
        self.remove_btn.setObjectName("Ghost")
        self.remove_btn.setCursor(Qt.PointingHandCursor)
        self.remove_btn.clicked.connect(self._remove)

        row.addWidget(label)
        row.addWidget(self.country_box)
        row.addSpacing(8)
        row.addWidget(self.import_btn)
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
            "这个账户下还没有任何国家数据。点上方「导入数据…」选择一份 CSV（年份 + 产量两列即可，"
            "也可以带上五年均值和 18 项特征），文件会复制到本账户的 datasets 目录，并在这里现场建模。"
            "\n示例文件在程序目录的「示例数据」文件夹：加拿大.csv、美国.csv、澳大利亚.csv。"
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
        """切回本页时重新读数据（别的页面可能刚导入或改过选择）。"""
        self.datasets = store.list_datasets(self.uid)
        self.cache.clear()
        self._refresh()

    def _on_country_changed(self, _index: int) -> None:
        self.code = self.country_box.currentData()
        self._refresh()

    def _import(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(
            self, "选择产量数据 CSV", str(Path.home() / "Documents"), "CSV 文件 (*.csv);;所有文件 (*)"
        )
        if not path:
            return
        try:
            info = store.import_dataset(self.uid, Path(path))
        except store.DatasetError as exc:
            QMessageBox.warning(self, "导入失败", str(exc))
            return

        self.datasets = store.list_datasets(self.uid)
        self.cache.pop(info["code"], None)
        self.code = info["code"]
        index = self.country_box.findData(self.code)
        self.country_box.blockSignals(True)
        self.country_box.setCurrentIndex(index)
        self.country_box.blockSignals(False)
        self.status.setText(
            f"已导入「{Path(path).name}」：{info['rows']} 条记录（{info['year_min']}–{info['year_max']}）"
            f"，已存到本账户 datasets\\{self.code}.csv"
        )
        self.status.setVisible(True)
        self._refresh()

    def _remove(self) -> None:
        meta = self.datasets.get(self.code)
        if not meta:
            return
        answer = QMessageBox.question(
            self,
            "移除数据",
            f"确定移除 {store.COUNTRY_NAMES[self.code]} 的数据吗？文件会从本账户目录删除，模型选择也会清空。",
        )
        if answer != QMessageBox.Yes:
            return
        store.remove_dataset(self.uid, self.code)
        self.datasets = store.list_datasets(self.uid)
        self.cache.pop(self.code, None)
        self.status.setText(f"已移除 {store.COUNTRY_NAMES[self.code]} 的数据")
        self.status.setVisible(True)
        self._refresh()

    def _adopt(self, key: str) -> None:
        store.set_choice(self.uid, self.code, key)
        self._refresh()

    # ------------------------------------------------------------------ 刷新
    def _refresh(self) -> None:
        self._sync_country_items()
        meta = self.datasets.get(self.code)
        has_data = bool(meta)
        self.empty_card.setVisible(not has_data)
        self.data_box.setVisible(has_data)
        self.remove_btn.setEnabled(has_data)

        if not has_data:
            self.status.setVisible(False)
            return

        result = self.cache.get(self.code)
        if result is None:
            points = store.load_points(self.uid, self.code)
            result = models.evaluate(points)
            self.cache[self.code] = result
        chosen = store.get_choice(self.uid, self.code)
        self._render_kpis(meta, result, chosen)
        self._render_table(result, chosen)
        self._render_note(meta, result, chosen)

    def _sync_country_items(self) -> None:
        for index in range(self.country_box.count()):
            code = self.country_box.itemData(index)
            name = store.COUNTRY_NAMES[code]
            suffix = "已导入" if code in self.datasets else "未导入"
            self.country_box.setItemText(index, f"{name} · {suffix}")

    def _render_kpis(self, meta: dict, result: dict, chosen: str | None) -> None:
        points = store.load_points(self.uid, self.code)
        years = [p["year"] for p in points]
        self.kpi_rows.set_value(f"{meta['rows']} 条")
        self.kpi_rows.set_sub(f"{min(years)}–{max(years)} · 特征 {result.get('features', 0)} 项")

        best = next((r for r in result["results"] if r["key"] == result.get("best")), None)
        if best:
            self.kpi_best.set_value(models.MODEL_LABELS[best["key"]])
            self.kpi_best.set_sub(f"回测 MAE {best['mae_wt']:.0f} 万吨（{best['n_backtest']} 次）")
        else:
            self.kpi_best.set_value("—")
            self.kpi_best.set_sub("样本不足，无法回测")

        picked = next((r for r in result["results"] if r["key"] == chosen), None)
        if picked:
            self.kpi_chosen.set_value(models.MODEL_LABELS[picked["key"]])
            self.kpi_chosen.set_sub("可随时在表格里改选")
        else:
            self.kpi_chosen.set_value("未选定")
            self.kpi_chosen.set_sub("点表格里的「采用」")

        if picked and picked["pred_mt"] is not None:
            self.kpi_pred.set_value(f"{picked['pred_mt']:.2f} Mt")
            parts = []
            if picked["err_pct"] is not None:
                parts.append(f"核验误差 {picked['err_pct']:.2f}%")
            if result.get("target_year"):
                parts.append(f"{result['target_year']} 年")
            self.kpi_pred.set_sub(" · ".join(parts) or "采用模型预测值")
        else:
            self.kpi_pred.set_value("—")
            self.kpi_pred.set_sub("选定模型后显示" if not picked else "该模型给不出预测")

    def _render_table(self, result: dict, chosen: str | None) -> None:
        self._clear_rows()

        header = QWidget()
        head_row = QHBoxLayout(header)
        head_row.setContentsMargins(0, 4, 0, 6)
        head_row.setSpacing(10)
        title = QLabel("模型")
        title.setObjectName("FieldLabel")
        head_row.addWidget(title, 1)
        for text, width, align in (
            ("历史 MAE（万吨）", 126, Qt.AlignRight),
            ("2025 误差率", 102, Qt.AlignRight),
            ("建议", 62, Qt.AlignCenter),
        ):
            label = QLabel(text)
            label.setObjectName("FieldLabel")
            label.setFixedWidth(width)
            label.setAlignment(align | Qt.AlignVCenter)
            head_row.addWidget(label)
        op_label = QLabel("操作")
        op_label.setObjectName("FieldLabel")
        op_label.setFixedWidth(88)
        op_label.setAlignment(Qt.AlignCenter)
        head_row.addWidget(op_label)
        self.rows_box.addWidget(header)
        self.rows_box.addWidget(hline())

        for item in result["results"]:
            self.rows_box.addWidget(self._model_row(item, chosen))
            self.rows_box.addWidget(hline())

    def _model_row(self, item: dict, chosen: str | None) -> QWidget:
        holder = QWidget()
        row = QHBoxLayout(holder)
        row.setContentsMargins(0, 6, 0, 6)
        row.setSpacing(10)

        name = QLabel(item["label"])
        name.setStyleSheet(
            "font-weight: 600; color: #1F2D28;" if item["recommended"] else "color: #1F2D28;"
        )
        row.addWidget(name, 1)

        mae = QLabel(f"{item['mae_wt']:.2f}" if item["mae_wt"] is not None else "—")
        mae.setStyleSheet("color: #43524B;")
        mae.setFixedWidth(126)
        mae.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row.addWidget(mae)

        err = QLabel(f"{item['err_pct']:.2f}%" if item["err_pct"] is not None else "—")
        err.setStyleSheet("color: #43524B;")
        err.setFixedWidth(102)
        err.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row.addWidget(err)

        advice = QLabel("推荐" if item["recommended"] else "")
        advice.setStyleSheet("color: #1E6B4F; font-weight: 600;")
        advice.setFixedWidth(62)
        advice.setAlignment(Qt.AlignCenter)
        row.addWidget(advice)

        button = QPushButton("已采用" if item["key"] == chosen else "采用")
        button.setObjectName("Primary" if item["recommended"] and item["key"] != chosen else "Ghost")
        button.setFixedSize(74, 28)
        button.setEnabled(item["key"] != chosen)
        button.setCursor(Qt.PointingHandCursor if item["key"] != chosen else Qt.ArrowCursor)
        if item["key"] != chosen:
            button.clicked.connect(lambda _checked=False, k=item["key"]: self._adopt(k))
        row.addWidget(button, 0, Qt.AlignRight)
        return holder

    def _clear_rows(self) -> None:
        while self.rows_box.count():
            item = self.rows_box.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()

    def _render_note(self, meta: dict, result: dict, chosen: str | None) -> None:
        name = store.COUNTRY_NAMES[self.code]
        parts = [
            f"数据来源：本账户导入的 {name} 数据（{meta['rows']} 条，{meta['filename']}）。",
            "推荐依据：2016 年至目标年的滚动回测 MAE，误差最小的模型标「推荐」。",
        ]
        if chosen:
            label = models.MODEL_LABELS.get(chosen, chosen)
            parts.append(f"当前采用：{label}；换模型只需在表格里点另一行的「采用」。")
        else:
            parts.append("还没有选定模型：先点一行「采用」，上方预测卡才会给出结果。")
        self.note_label.setText(" ".join(parts))
