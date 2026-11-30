"""把当前账户的预测结果排成一份可打印的 PDF 分析报告。"""

from __future__ import annotations

import html
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QMarginsF
from PySide6.QtGui import QFont, QPageLayout, QPageSize, QPdfWriter, QTextDocument

from .. import config

INK = "#1F2D28"
MUTED = "#5C6B63"
LINE = "#D8D2C4"
HEAD = "#1E6B4F"


def _e(value: float | None, digits: int = 2, suffix: str = "") -> str:
    if value is None:
        return "—"
    return f"{value:.{digits}f}{suffix}"


def _table(headers: list[str], rows: list[list[str]], widths: list[str] | None = None) -> str:
    head = "".join(
        f'<th align="left">{html.escape(text)}</th>' for text in headers
    )
    body = "".join(
        "<tr>" + "".join(f"<td>{html.escape(str(cell))}</td>" for cell in row) + "</tr>"
        for row in rows
    )
    return (
        f'<table width="100%" border="1" cellspacing="0" cellpadding="6" '
        f'style="border-color:{LINE};">'
        f'<tr bgcolor="#F2F6F2">{head}</tr>{body}</table>'
    )


def build_html(
    user: dict,
    production: list[dict],
    price: dict | None,
    generated_at: str | None = None,
) -> str:
    stamp = generated_at or datetime.now().strftime("%Y-%m-%d %H:%M")
    parts: list[str] = []
    parts.append(
        f'<h1 style="color:{INK};">三国小麦产量与价格预测 · 分析报告</h1>'
        f'<p style="color:{MUTED};">账户：{html.escape(user.get("display_name") or user.get("username", ""))}'
        f'　生成时间：{stamp}　程序：三国小麦产量与价格预测系统 v0.4</p>'
        f'<p style="color:{MUTED};">本报告的数据全部由本账户导入，程序不内置任何国家数据；'
        f"产量按年度、价格按月度，所有模型在生成报告时现场拟合。</p>"
    )

    # 1 数据概览
    overview_rows = [
        [
            item["country"],
            str(item["rows"]),
            f"{item['year_min']}–{item['year_max']}",
            item.get("chosen_label") or "未选定",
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
    parts.append("<h2>2　产量预测</h2>")
    for item in production:
        result = item["result"]
        target = result.get("target_year")
        parts.append(
            f'<h3>{html.escape(item["country"])}：目标年 {target}</h3>'
        )
        rows = []
        for row in result["results"]:
            rows.append(
                [
                    row["label"] + ("（采用）" if row["key"] == item.get("chosen") else ""),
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
        if chosen and chosen.get("pred_mt") is not None:
            parts.append(
                f'<p>采用模型给出 {target} 年产量预测 '
                f'<b>{chosen["pred_mt"]:.2f} Mt</b>，历史回测 MAE 为 '
                f'{_e(chosen.get("mae_wt"), 2)} 万吨。</p>'
            )

    # 3 价格
    if price:
        fit = price["fit"]
        parts.append(
            '<h2 style="page-break-before: always;">3　出口单价预测</h2>'
        )
        parts.append(
            "<p>模型：共用斜率、各国截距的最小二乘回归 "
            "P<sub>i,t</sub> = α<sub>i</sub> + β<sub>1</sub>·P<sub>i,t-1</sub> + "
            "β<sub>2</sub>·W<sub>t-1</sub>；"
            f"β<sub>1</sub> = {fit['beta1']:.4f}，β<sub>2</sub> = {fit['beta2']:.4f}。</p>"
        )
        parts.append(
            _table(
                ["国家", "截距 α", "MAE", "RMSE", "区间半宽"],
                [
                    [
                        name,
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
        head = ["目标月", "步数"] + countries + ["基准价"]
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

    # 4 结论
    parts.append("<h2>4　结论</h2>")
    bullets = []
    for item in production:
        chosen = next(
            (r for r in item["result"]["results"] if r["key"] == item.get("chosen")), None
        )
        if chosen and chosen.get("pred_mt") is not None:
            bullets.append(
                f'{item["country"]} 采用「{chosen["label"]}」，'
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
        f"报告由程序自动生成，数据与模型结果均可在界面内复核。</p>"
    )
    return "<html><body style='line-height:1.5;'>" + "".join(parts) + "</body></html>"


def render_pdf(html_text: str, target: Path) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    writer = QPdfWriter(str(target))
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageMargins(QMarginsF(18, 16, 18, 16), QPageLayout.Unit.Millimeter)
    writer.setResolution(150)
    writer.setTitle("三国小麦产量与价格预测 · 分析报告")

    document = QTextDocument()
    # 雅黑 UI 在 QPdfWriter 里会丢小数点，用 Segoe UI 打底、中文回退到雅黑
    document.setDefaultFont(QFont(["Segoe UI", "Microsoft YaHei UI"], 10))
    document.setHtml(html_text)
    document.setPageSize(writer.pageLayout().paintRectPixels(writer.resolution()).size())
    document.print_(writer)
    return target


def report_path(user_id: int) -> Path:
    folder = config.user_dir(user_id) / "导出"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"分析报告_{datetime.now():%Y%m%d_%H%M%S}.pdf"
