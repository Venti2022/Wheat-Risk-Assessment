"""把当前账户的预测结果排成一份可打印的 PDF 分析报告。"""

from __future__ import annotations

import html
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QMarginsF, QUrl
from PySide6.QtGui import QFont, QPageLayout, QPageSize, QPdfWriter, QTextDocument

from .. import config
from . import diagnostics, models, stats

INK = "#1F2D28"
MUTED = "#5C6B63"
LINE = "#D8D2C4"
HEAD = "#1E6B4F"
FORMULA = "font-family:'Cambria Math','Times New Roman','Microsoft YaHei UI';"


def _e(value: float | None, digits: int = 2, suffix: str = "") -> str:
    if value is None:
        return "—"
    return f"{value:.{digits}f}{suffix}"


def _table(headers: list[str], rows: list[list[str]], widths: list[str] | None = None) -> str:
    head = "".join(
        f'<th align="left">{html.escape(text)}</th>' for text in headers
    )
    body = "".join(
        "<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>"
        for row in rows
    )
    return (
        f'<table width="100%" border="1" cellspacing="0" cellpadding="6" '
        f'style="border-color:{LINE};">'
        f'<tr bgcolor="#F2F6F2">{head}</tr>{body}</table>'
    )


def _formula(text: str) -> str:
    return (
        f'<p style="background:#F7FAF4; border:1px solid #DCE7D6; padding:8px 10px; '
        f'{FORMULA} color:#14432F;">{text}</p>'
    )


def _figure(name: str | None, caption: str = "") -> str:
    """报告插图：图片以 QTextDocument 资源嵌入，宽度按 A4 正文宽（约 169 mm）。"""
    if not name:
        return ""
    caption_html = (
        f'<p align="center" style="color:{MUTED}; font-size:9pt;">{html.escape(caption)}</p>'
        if caption
        else ""
    )
    return f'<p align="center"><img src="{name}" width="1000"></p>' + caption_html


def build_html(
    user: dict,
    production: list[dict],
    price: dict | None,
    generated_at: str | None = None,
    chart_names: dict[str, str] | None = None,
) -> str:
    charts = chart_names or {}
    stamp = generated_at or datetime.now().strftime("%Y-%m-%d %H:%M")
    parts: list[str] = []
    parts.append(
        f'<h1 style="color:{INK};">三国小麦产量与价格预测 · 分析报告</h1>'
        f'<p style="color:{MUTED};">账户：{html.escape(user.get("display_name") or user.get("username", ""))}'
        f'　生成时间：{stamp}　程序：三国小麦产量与价格预测系统 v{config.APP_VERSION}</p>'
        f'<p style="color:{MUTED};">本报告的数据全部由本账户导入，程序不内置任何国家数据；'
        f"产量按年度、价格按月度，所有模型与误差指标都在生成报告时现场计算。</p>"
    )

    # 预计算：每个国家的公式与误差诊断
    details = []
    for item in production:
        points = item.get("points") or []
        target = item["result"].get("target_year")
        chosen = item.get("chosen")
        detail = (
            models.model_detail(chosen, points, target)
            if chosen and points and target
            else None
        )
        diag = (
            diagnostics.production_diagnostics(points, item["result"], chosen)
            if chosen and points and target
            else None
        )
        details.append((item, detail, diag))

    # 1 数据概览
    overview_rows = [
        [
            html.escape(item["country"]),
            str(item["rows"]),
            f"{item['year_min']}–{item['year_max']}",
            html.escape(item.get("chosen_label") or "未选定"),
        ]
        for item in production
    ]
    if price:
        overview_rows.append(
            [
                "价格（月度）",
                f"{len(price['history'])} 个月",
                f"{price['history'][0]['month']}–{price['history'][-1]['month']}",
                f"{len(price['countries'])} 个国家",
            ]
        )
    parts.append("<h2>1　数据概览</h2>")
    parts.append(_table(["数据", "记录数", "时间范围", "采用模型"], overview_rows))

    # 2 产量
    parts.append("<h2>2　产量预测与模型公式</h2>")
    for item, detail, diag in details:
        result = item["result"]
        target = result.get("target_year")
        parts.append(f'<h3>{html.escape(item["country"])}：目标年 {target}</h3>')
        rows = []
        for row in result["results"]:
            rows.append(
                [
                    html.escape(row["label"]) + ("（采用）" if row["key"] == item.get("chosen") else ""),
                    _e(row.get("mae_wt"), 2),
                    _e(row.get("recent_err_pct"), 2, "%"),
                    _e(row.get("pred_mt"), 2),
                    "推荐" if row.get("recommended") else "",
                ]
            )
        parts.append(
            _table(
                [
                    "候选模型",
                    "回测 MAE（万吨）",
                    f"{result.get('recent_year') or '最近年'}回测误差",
                    f"{target} 预测（Mt）",
                    "建议",
                ],
                rows,
            )
        )
        chosen = next(
            (r for r in result["results"] if r["key"] == item.get("chosen")), None
        )
        if detail:
            parts.append("<p><b>采用模型的计算公式</b></p>")
            parts.append(_formula(detail["symbolic"]))
            parts.append(_formula("代入本账户数据：" + detail["fitted"]))
            if detail.get("params"):
                parts.append(
                    '<p style="color:%s;">%s</p>'
                    % (MUTED, "　·　".join(f"{k} = {v}" for k, v in detail["params"]))
                )
            if detail.get("note"):
                parts.append(
                    f'<p style="color:{MUTED};">适用性：{html.escape(detail["note"])}</p>'
                )
        if chosen and chosen.get("pred_mt") is not None:
            parts.append(
                f'<p>采用模型给出 {target} 年产量预测 '
                f'<b>{chosen["pred_mt"]:.2f} Mt</b>，历史回测 MAE 为 '
                f'{_e(chosen.get("mae_wt"), 2)} 万吨。</p>'
            )
        if diag:
            parts.append(
                f'<p style="color:{MUTED};">误差诊断：回测 n = {diag["n"]}，'
                f'平均偏差 {diag["bias"] / 1e4:+.1f} 万吨，σ = {diag["sd"] / 1e4:.1f} 万吨，'
                f'偏差 t = {diag["t_bias"]["t"]:+.2f}（p = {stats.p_text(diag["t_bias"]["p"])}）；'
                f'扩展不确定度 U = {diag["expanded"] / 1e4:.1f} 万吨'
                f'（{diag["rel_u"] * 100:.1f}%）。</p>'
            )
        parts.append(
            _figure(
                charts.get(f"prod:{item['country']}"),
                f'{item["country"]}：实际产量（实线）与 {target} 年采用模型预测（虚线端点）',
            )
        )

    # 3 误差分析
    parts.append("<h2>3　误差分析</h2>")
    parts.append(
        f'<p style="color:{MUTED};">口径：残差 e = 实际 − 预测，全部来自滚动回测'
        f"（只用当年之前的数据）。显著性水平 α = 0.05。</p>"
    )

    diag_rows = []
    for item, _detail, diag in details:
        if not diag:
            continue
        grubbs = diag.get("grubbs")
        g_text = (
            f"{grubbs['year']}，G={grubbs['g']:.2f}" + ("（越界）" if grubbs.get("outlier") else "")
            if grubbs
            else "—"
        )
        diag_rows.append(
            [
                html.escape(item["country"]),
                html.escape(diag["model_label"]),
                str(diag["n"]),
                f"{diag['bias'] / 1e4:+.1f}",
                f"{diag['sd'] / 1e4:.1f}",
                f"{diag['t_bias']['t']:+.2f}" if diag.get("t_bias") else "—",
                stats.p_text(diag["t_bias"]["p"]) if diag.get("t_bias") else "—",
                g_text,
                f"{diag['rel_u'] * 100:.1f}" if diag.get("rel_u") else "—",
            ]
        )
    if diag_rows:
        parts.append("<h3>3.1　产量残差诊断（单位：万吨）</h3>")
        parts.append(
            _table(
                ["国家", "模型", "n", "偏差", "σ", "偏差 t", "p", "Grubbs", "U₉₅（%）"],
                diag_rows,
            )
        )
        parts.append(_formula(diagnostics.FORMULAS["random"][1]))
        parts.append(_formula(diagnostics.FORMULAS["bias"][1]))
        parts.append(_formula(diagnostics.FORMULAS["grubbs"][1]))
        parts.append(_formula(diagnostics.FORMULAS["uncertainty"][1]))
        parts.append(
            _figure(
                charts.get("residual"),
                "三国滚动回测残差（实际 − 预测）：点越偏离零线，系统偏差越明显",
            )
        )

    if price:
        regression = price["fit"].get("stats") or {}
        parts.append("<h3>3.2　价格回归显著性</h3>")
        parts.append(
            _formula(
                "P̂<sub>i,t</sub> = α<sub>i</sub> + β<sub>1</sub>·P<sub>i,t−1</sub> + "
                "β<sub>2</sub>·W<sub>t−1</sub>"
            )
        )
        param_rows = [
            [
                html.escape(param["name"]),
                f"{param['value']:.4f}",
                stats.fmt(param.get("se"), 4),
                stats.fmt(param.get("t"), 2),
                stats.p_text(param.get("p")),
                "显著" if param.get("p") is not None and param["p"] < 0.05 else "不显著",
            ]
            for param in regression.get("params", [])
        ]
        if param_rows:
            parts.append(
                _table(["参数", "估计", "标准误", "t", "p", "结论"], param_rows)
            )
        parts.append(
            f'<p style="color:{MUTED};">n = {regression.get("n", "—")}，'
            f'R² = {stats.fmt(regression.get("r2"), 4)}，'
            f'调整 R² = {stats.fmt(regression.get("adj_r2"), 4)}，'
            f'F = {stats.fmt(regression.get("f"), 1)}，'
            f'p {stats.p_text(regression.get("p_f"))}；'
            f'残差标准差 s = {stats.fmt(regression.get("s"))} 美元/吨。</p>'
        )
        parts.append(_formula(diagnostics.FORMULAS["ftest"][1]))
        parts.append(_formula(diagnostics.FORMULAS["ttest"][1]))

    # 4 价格
    if price:
        fit = price["fit"]
        parts.append(
            '<h2 style="page-break-before: always;">4　出口单价预测</h2>'
        )
        parts.append(
            "<p>模型：共用斜率、各国截距的最小二乘回归 "
            "P<sub>i,t</sub> = α<sub>i</sub> + β<sub>1</sub>·P<sub>i,t-1</sub> + "
            "β<sub>2</sub>·W<sub>t-1</sub>；"
            f"β<sub>1</sub> = {fit['beta1']:.4f}，β<sub>2</sub> = {fit['beta2']:.4f}。</p>"
        )
        parts.append(
            _figure(
                charts.get("price"),
                "三国出口单价历史（实线）与 12 步递推预测（虚线）",
            )
        )
        parts.append(
            _table(
                ["国家", "截距 α", "MAE", "RMSE", "区间半宽"],
                [
                    [
                        html.escape(name),
                        f"{value:.2f}",
                        _e(price["backtest"].get(name, {}).get("mae")),
                        _e(price["backtest"].get(name, {}).get("rmse")),
                        _e(price["backtest"].get(name, {}).get("half")),
                    ]
                    for name, value in fit["intercepts"].items()
                ],
            )
        )
        countries = price["countries"]
        head = ["目标月", "步数"] + [html.escape(c) for c in countries] + ["基准价"]
        rows = []
        for item in price["forecast"]:
            rows.append(
                [item["month"], str(item["step"])]
                + [_e(item["prices"].get(name)) for name in countries]
                + [_e(item.get("hrw"), 0)]
            )
        parts.append("<h3>逐月递推（美元/吨）</h3>")
        parts.append(_table(head, rows))
        if price.get("scenario_hrw"):
            parts.append(
                f'<p style="color:{MUTED};">递推期假设世界银行基准价维持 '
                f'{price["scenario_hrw"]:.0f} 美元/吨，属于情景推演。</p>'
            )

    # 5 风险评估
    risk_items = [
        {
            "country": item["country"],
            "points": item.get("points") or [],
            "result": item["result"],
            "chosen": item.get("chosen"),
            "diagnostics": diag,
        }
        for item, _detail, diag in details
    ]
    risk = diagnostics.risk_assessment(risk_items, price)
    if risk["rows"]:
        parts.append("<h2>5　供给风险评估</h2>")
        parts.append(_formula(diagnostics.FORMULAS["risk"][1]))
        parts.append(
            _table(
                ["国家", "预测（Mt）", "五年均值", "缺口概率", "12 月价格", "供给", "风险"],
                [
                    [
                        html.escape(row["country"]),
                        f"{row['pred_mt']:.2f}",
                        _e(row.get("mean5_mt"), 2),
                        f"{row['gap_prob'] * 100:.1f}%" if row.get("gap_prob") is not None else "—",
                        f"{row['price_change']:+.1f}%" if row.get("price_change") is not None else "—",
                        row.get("supply") or "—",
                        row["level"],
                    ]
                    for row in risk["rows"]
                ],
            )
        )
        parts.append(
            f'<p style="color:{MUTED};">风险矩阵：供给紧 + 价格高 → 高；'
            f"供给松 + 价格低 → 低；其余 → 中。价格变化在 ±2% 内记「平」，"
            f"阈值是课程阶段的定性设定。</p>"
        )

    # 6 结论
    parts.append("<h2>6　结论</h2>")
    bullets = []
    for item in production:
        chosen = next(
            (r for r in item["result"]["results"] if r["key"] == item.get("chosen")), None
        )
        if chosen and chosen.get("pred_mt") is not None:
            bullets.append(
                f'{html.escape(item["country"])} 采用「{chosen["label"]}」，'
                f'{item["result"].get("target_year")} 年预测 {chosen["pred_mt"]:.2f} Mt。'
            )
    if price:
        first = price["forecast"][0]
        best = sum(price["backtest"][c]["mae"] for c in price["countries"]) / len(
            price["countries"]
        )
        bullets.append(
            f"价格第 1 步（{first['month']}）的三国预测均值约 "
            f"{sum(first['prices'].values()) / len(first['prices']):.2f} 美元/吨，"
            f"三国平均 MAE 为 {best:.2f} 美元/吨。"
        )
    if not bullets:
        bullets.append("尚未选定模型，先在程序的产量页里点「采用」。")
    parts.append("<ul>" + "".join(f"<li>{text}</li>" for text in bullets) + "</ul>")

    parts.append(
        f'<p style="color:{MUTED};">口径：产量以吨计、按市场年；价格以美元/吨计、按自然月。'
        f"回测一律只用当期之前的数据，推荐模型按滚动回测 MAE 最小选取，最终采用由使用者决定。"
        f"报告由程序自动生成，数据、公式与模型结果均可在界面内复核。</p>"
    )
    return "<html><body style='line-height:1.5;'>" + "".join(parts) + "</body></html>"


def render_pdf(
    html_text: str,
    target: Path,
    charts: dict[str, object] | None = None,
) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    writer = QPdfWriter(str(target))
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageMargins(QMarginsF(18, 16, 18, 16), QPageLayout.Unit.Millimeter)
    writer.setResolution(150)
    writer.setTitle("三国小麦产量与价格预测 · 分析报告")

    document = QTextDocument()
    # 雅黑 UI 在 QPdfWriter 里会丢小数点，用 Segoe UI 打底、中文回退到雅黑
    document.setDefaultFont(QFont(["Segoe UI", "Microsoft YaHei UI"], 10))
    for name, image in (charts or {}).items():
        document.addResource(QTextDocument.ImageResource, QUrl(name), image)
    document.setHtml(html_text)
    document.setPageSize(writer.pageLayout().paintRectPixels(writer.resolution()).size())
    document.print_(writer)
    return target


def report_path(user_id: int) -> Path:
    folder = config.user_dir(user_id) / "导出"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"分析报告_{datetime.now():%Y%m%d_%H%M%S}.pdf"
