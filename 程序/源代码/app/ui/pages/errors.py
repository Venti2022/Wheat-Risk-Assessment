"""误差分析页：用本账户数据现场做粗大误差、系统误差、随机误差、不确定度、显著性与风险评估。"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ...core import diagnostics, models, stats, store
from ..widgets import KpiCard, Pill, fit_table, make_table, set_rows, stretch_columns
from .base import Page, clear_layout, make_card


class ErrorsPage(Page):
    def __init__(self, user: dict, summary: dict, parent: QWidget | None = None):
        super().__init__(parent)
        self.user = user
        self.uid = user["id"]
        self.summary = summary
        self.items: list[dict] = []
        self.price_result = None
        self.price_diag = None
        self.risk = {"rows": []}
        self._build()

    def reload(self) -> None:
        clear_layout(self.vbox)
        self._build()

    # ------------------------------------------------------------------ 计算
    def _collect(self) -> None:
        self.items = []
        for country in store.list_production(self.uid):
            points = store.load_production(self.uid, country)
            if not points:
                continue
            result = models.evaluate(points)
            chosen = store.get_choice(self.uid, country) or result.get("best")
            diag = diagnostics.production_diagnostics(points, result, chosen)
            if diag:
                diag["country"] = country
                diag["adopted"] = store.get_choice(self.uid, country) is not None
            self.items.append(
                {
                    "country": country,
                    "points": points,
                    "result": result,
                    "chosen": chosen,
                    "diagnostics": diag,
                }
            )

        parsed = store.load_price(self.uid)
        self.price_result = None
        self.price_diag = None
        if parsed is not None:
            try:
                self.price_result = models.evaluate_price(parsed)
                self.price_diag = diagnostics.price_diagnostics(self.price_result)
            except ValueError:
                self.price_result = None
        self.risk = diagnostics.risk_assessment(self.items, self.price_result)

    # ------------------------------------------------------------------ 构建
    def _build(self) -> None:
        self._collect()
        self._build_kpis()
        self._build_production_card()
        self._build_price_card()
        self._build_methods_card()
        self._build_risk_card()
        self.vbox.addStretch(1)

    def _build_kpis(self) -> None:
        row = QHBoxLayout()
        row.setSpacing(14)
        diagnosed = [item["diagnostics"] for item in self.items if item["diagnostics"]]
        rels = [d["rel_u"] for d in diagnosed if d.get("rel_u") is not None]
        outliers = 0
        for diag in diagnosed:
            if diag.get("grubbs") and diag["grubbs"].get("outlier"):
                outliers += 1
        if self.price_diag:
            for stat in self.price_diag["countries"]:
                if stat.get("grubbs") and stat["grubbs"].get("outlier"):
                    outliers += 1

        row.addWidget(KpiCard("已诊断国家", str(len(diagnosed)), "采用模型 + 回测残差"), 1)
        row.addWidget(
            KpiCard(
                "平均扩展不确定度",
                f"{sum(rels) / len(rels) * 100:.1f}%" if rels else "—",
                "U = 2u_c，相对预测值",
            ),
            1,
        )
        row.addWidget(
            KpiCard("粗大误差点", str(outliers), "Grubbs，α = 0.05"), 1
        )
        r2 = (self.price_diag or {}).get("regression", {}).get("r2")
        row.addWidget(
            KpiCard(
                "价格回归 R²",
                f"{r2:.4f}" if r2 is not None else "—",
                "共用斜率 + 各国截距",
            ),
            1,
        )
        self.vbox.addLayout(row)

    # ------------------------------------------------------------------ 产量诊断
    def _build_production_card(self) -> None:
        card = make_card(
            "产量：采用模型的误差诊断",
            "回测残差 e = 实际 − 预测；偏差 t 检验判断系统误差，Grubbs 判断粗大误差",
        )
        if not self.items:
            hint = QLabel("还没有导入产量数据。到「产量预测」导入后，这里自动按采用模型做诊断。")
            hint.setObjectName("Caption")
            hint.setWordWrap(True)
            card.body.addWidget(hint)
            self.vbox.addWidget(card)
            return

        table = make_table(
            [
                "国家",
                "采用模型",
                "n",
                "偏差（万吨）",
                "σ（万吨）",
                "偏差 t",
                "p",
                "Grubbs",
                "U₉₅（%）",
            ],
            widths=[78, 190, 36, 92, 84, 60, 60, 104, 62],
        )
        stretch_columns(table, [1])
        rows = []
        for item in self.items:
            diag = item["diagnostics"]
            if not diag:
                rows.append([item["country"], "未采用/样本不足", "—", "—", "—", "—", "—", "—", "—"])
                continue
            grubbs = diag.get("grubbs")
            if grubbs and grubbs.get("outlier"):
                g_text = f"{grubbs['year']} G={grubbs['g']:.2f}"
            elif grubbs:
                g_text = f"最大 G={grubbs['g']:.2f}"
            else:
                g_text = "—"
            rows.append(
                [
                    item["country"],
                    diag["model_label"] + ("" if diag.get("adopted") else "（推荐）"),
                    str(diag["n"]),
                    f"{diag['bias'] / 1e4:+.1f}",
                    f"{diag['sd'] / 1e4:.1f}",
                    f"{diag['t_bias']['t']:+.2f}" if diag.get("t_bias") else "—",
                    stats.p_text(diag["t_bias"]["p"]) if diag.get("t_bias") else "—",
                    g_text,
                    f"{diag['rel_u'] * 100:.1f}" if diag.get("rel_u") else "—",
                ]
            )
        set_rows(table, rows, column_colors={4: "#43524B"}, bold_columns={0})
        fit_table(table)
        card.body.addWidget(table)

        note = QLabel(
            "偏差 = 回测残差均值；|t| > t₀.₀₂₅,ₙ₋₁ 说明存在恒定系统偏差。"
            "σ 为残差标准差，U₉₅ = 2·√(u_A² + u_B²)/预测值，u_A = σ（A 类），"
            "u_B = 0.5%·预测值/√3（USDA 与 FAOSTAT 口径差异，按均匀分布）。"
        )
        note.setObjectName("Caption")
        note.setWordWrap(True)
        card.body.addWidget(note)
        self.vbox.addWidget(card)

    # ------------------------------------------------------------------ 价格诊断
    def _build_price_card(self) -> None:
        card = make_card(
            "价格：回归显著性与回测残差",
            "系数 t 检验、整体 F 检验，以及各国的平均偏差与 Grubbs 判别",
        )
        if not self.price_diag:
            hint = QLabel("还没有导入价格数据。到「价格预测」导入后，这里显示回归显著性与残差诊断。")
            hint.setObjectName("Caption")
            hint.setWordWrap(True)
            card.body.addWidget(hint)
            self.vbox.addWidget(card)
            return

        regression = self.price_diag["regression"]
        params = regression.get("params") or []
        table = make_table(
            ["参数", "估计", "标准误", "t", "p", "结论"],
            widths=[150, 0, 0, 0, 0, 0],
        )
        stretch_columns(table, [1, 2, 3, 4, 5])
        rows = [
            [
                param["name"],
                f"{param['value']:.4f}",
                stats.fmt(param.get("se"), 4),
                stats.fmt(param.get("t"), 2),
                stats.p_text(param.get("p")),
                "显著" if (param.get("p") is not None and param["p"] < 0.05) else "不显著",
            ]
            for param in params
        ]
        set_rows(table, rows, column_colors={5: "#1E6B4F"}, bold_columns={0})
        fit_table(table)
        card.body.addWidget(table)

        summary = QLabel(
            f"n = {regression.get('n', '—')}，R² = {stats.fmt(regression.get('r2'), 4)}，"
            f"调整 R² = {stats.fmt(regression.get('adj_r2'), 4)}，"
            f"F = {stats.fmt(regression.get('f'), 1)}，p {stats.p_text(regression.get('p_f'))}；"
            f"残差标准差 s = {stats.fmt(regression.get('s'))} 美元/吨。"
        )
        summary.setObjectName("Caption")
        summary.setWordWrap(True)
        card.body.addWidget(summary)

        resid_table = make_table(
            ["国家", "回测 n", "平均误差", "σ", "RMSE", "Grubbs"],
            widths=[90, 60, 0, 0, 0, 0],
        )
        stretch_columns(resid_table, [2, 3, 4, 5])
        resid_rows = []
        for stat in self.price_diag["countries"]:
            grubbs = stat.get("grubbs")
            resid_rows.append(
                [
                    stat["country"],
                    str(stat["n"]),
                    stats.fmt(stat.get("bias"), signed=True),
                    stats.fmt(stat.get("sd")),
                    stats.fmt(stat.get("rmse")),
                    (
                        f"G={grubbs['g']:.2f}"
                        + ("（越界）" if grubbs.get("outlier") else "")
                        if grubbs
                        else "—"
                    ),
                ]
            )
        set_rows(resid_table, resid_rows, column_colors={2: "#43524B"}, bold_columns={0})
        fit_table(resid_table)
        card.body.addWidget(resid_table)
        self.vbox.addWidget(card)

    # ------------------------------------------------------------------ 六项方法
    def _build_methods_card(self) -> None:
        card = make_card(
            "误差理论六项：公式与本账户结果",
            "每一项都给出计算公式，并代入当前账户的数据；数字可在上表复核",
        )
        for args in self._method_rows():
            card.body.addWidget(self._method_row(*args))
        self.vbox.addWidget(card)

    def _method_rows(self):
        production = [item["diagnostics"] for item in self.items if item["diagnostics"]]
        price = self.price_diag

        outlier_bits = []
        outlier_count = 0
        for diag in production:
            grubbs = diag.get("grubbs")
            if grubbs and grubbs.get("outlier"):
                outlier_count += 1
                outlier_bits.append(
                    f"{diag['country']} {grubbs['year']}（G={grubbs['g']:.2f} > {grubbs['critical']:.2f}）"
                )
        if price:
            for stat in price["countries"]:
                grubbs = stat.get("grubbs")
                if grubbs and grubbs.get("outlier"):
                    outlier_count += 1
                    outlier_bits.append(f"价格·{stat['country']}（G={grubbs['g']:.2f}）")
        grubbs_result = (
            f"共 {outlier_count} 处越界：" + "、".join(outlier_bits)
            if outlier_bits
            else "产量与价格残差都没有越过 5% 临界值，未发现粗大误差。"
        )

        sig_bias = [
            diag["country"]
            for diag in production
            if diag.get("t_bias") and abs(diag["t_bias"]["t"]) > 2.0
        ]
        bias_bits = "、".join(
            f"{diag['country']} t={diag['t_bias']['t']:+.2f}"
            for diag in production
            if diag.get("t_bias")
        )
        bias_result = (
            "尚未导入产量数据。"
            if not production
            else (
                (f"偏离显著的：{'、'.join(sig_bias)}。" if sig_bias else "各国偏差 t 值均未超过 2，")
                + (f"其余不显著（{bias_bits}）。" if bias_bits else "")
            )
        )

        if production:
            sds = [diag["sd"] / 1e4 for diag in production]
            random_result = (
                f"产量残差 σ 最小 {min(sds):.1f}、最大 {max(sds):.1f} 万吨；"
                f"均值标准误 s/√n 用于偏差检验，单次预测取 σ 作为 A 类不确定度。"
            )
        else:
            random_result = "尚未导入产量数据。"

        combined = [row["combined_u"] for row in self.risk["rows"] if row.get("combined_u") is not None]
        combine_result = (
            f"产量与价格的相对标准不确定度按 u_c = √(u_p² + u_w²) 合成，"
            f"三国平均 u_c = {sum(combined) / len(combined) * 100:.1f}%；"
            "两者独立，故用平方和而不是直接相加。"
            if combined
            else "需要同时导入产量与价格数据才能合成。"
        )

        if production:
            best = max(production, key=lambda d: d["rel_u"] or 0)
            uncertainty_result = (
                f"以 {best['country']} 为例：u_A = {best['sd'] / 1e4:.1f} 万吨，"
                f"u_B = {best['u_b'] / 1e4:.2f} 万吨，u_c = {best['u_c'] / 1e4:.1f} 万吨，"
                f"U = 2u_c = {best['expanded'] / 1e4:.1f} 万吨（{best['rel_u'] * 100:.1f}%）。"
            )
        else:
            uncertainty_result = "尚未导入产量数据。"

        if price:
            regression = price["regression"]
            significant = [
                param["name"]
                for param in regression.get("params", [])
                if param.get("p") is not None and param["p"] < 0.05
            ]
            regression_result = (
                f"R² = {stats.fmt(regression.get('r2'), 4)}，F = {stats.fmt(regression.get('f'), 1)}，"
                f"p {stats.p_text(regression.get('p_f'))}；"
                f"{len(significant)}/{len(regression.get('params', []))} 个系数显著。"
            )
        else:
            regression_result = "尚未导入价格数据。"

        f = diagnostics.FORMULAS
        return [
            ("粗大误差判别", "第二章", "已完成", f["grubbs"][1], grubbs_result),
            ("系统误差识别", "第二章", "已完成", f["bias"][1] + "；" + f["trend"][1], bias_result),
            ("随机误差与残余标准差", "第二章 · 第六章", "已完成", f["random"][1], random_result),
            ("误差合成", "第三章", "已完成", f["combine"][1], combine_result),
            (
                "测量不确定度",
                "第四章",
                "已完成",
                f["uncertainty"][1],
                uncertainty_result,
            ),
            (
                "回归显著性检验",
                "第六章",
                "已完成",
                f["ftest"][1] + "；" + f["ttest"][1],
                regression_result,
            ),
        ]

    def _method_row(
        self, title: str, chapter: str, status: str, formula: str, result: str
    ) -> QWidget:
        holder = QWidget()
        column = QVBoxLayout(holder)
        column.setContentsMargins(0, 6, 0, 6)
        column.setSpacing(3)

        head = QHBoxLayout()
        head.setSpacing(8)
        name = QLabel(title)
        name.setObjectName("H3")
        tag = QLabel(chapter)
        tag.setObjectName("Caption")
        head.addWidget(name)
        head.addWidget(tag)
        head.addStretch(1)
        head.addWidget(Pill(status, "green"))
        column.addLayout(head)

        formula_label = QLabel(formula)
        formula_label.setObjectName("Formula")
        formula_label.setTextFormat(Qt.RichText)
        formula_label.setWordWrap(True)
        column.addWidget(formula_label)

        result_label = QLabel(result)
        result_label.setObjectName("Caption")
        result_label.setWordWrap(True)
        column.addWidget(result_label)
        return holder

    # ------------------------------------------------------------------ 风险
    def _build_risk_card(self) -> None:
        card = make_card(
            "供给风险评估：产量缺口 × 价格方向",
            "缺口概率来自产量回测误差，价格方向来自 12 个月递推；阈值目前是定性设定",
        )
        rows = self.risk.get("rows") or []
        if not rows:
            hint = QLabel("至少导入一个国家的产量数据后，这里给出风险分级。")
            hint.setObjectName("Caption")
            hint.setWordWrap(True)
            card.body.addWidget(hint)
            self.vbox.addWidget(card)
            return

        table = make_table(
            ["国家", "预测（Mt）", "五年均值", "缺口概率", "12 月价格", "供给", "风险"],
            widths=[80, 96, 92, 86, 96, 56, 56],
        )
        table_rows = []
        colors = {"高": "#C0392B", "中": "#96661A", "低": "#1E6B4F", "待补": "#7D8C85"}
        for row in rows:
            table_rows.append(
                [
                    row["country"],
                    f"{row['pred_mt']:.2f}",
                    f"{row['mean5_mt']:.2f}" if row.get("mean5_mt") else "—",
                    f"{row['gap_prob'] * 100:.1f}%" if row.get("gap_prob") is not None else "—",
                    f"{row['price_change']:+.1f}%" if row.get("price_change") is not None else "—",
                    row.get("supply") or "—",
                    row["level"],
                ]
            )
        set_rows(table, table_rows, bold_columns={0})
        for index, row in enumerate(rows):
            item = table.item(index, 6)
            if item is not None:
                item.setForeground(QColor(colors.get(row["level"], "#1F2D28")))
        fit_table(table)
        card.body.addWidget(table)

        note = QLabel(
            "缺口概率 P(产量 < 五年均值) = Φ((五年均值 − 预测值)/σ)，σ 取回测 RMSE；"
            "若采用的模型本身就是近五年均值，该概率按定义为 50%，这是口径使然，不代表真实风险。"
            "价格方向按 12 个月预测相对当前价的变化，±2% 以内记「平」。"
            "风险矩阵：供给紧 + 价格高 → 高；供给松 + 价格低 → 低；其余 → 中。"
            "阈值是课程阶段的定性设定，结题后可用独立样本标定。"
        )
        note.setObjectName("Caption")
        note.setWordWrap(True)
        card.body.addWidget(note)
        self.vbox.addWidget(card)
