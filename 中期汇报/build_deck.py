"""生成中期答辩 PPT（三国小麦产量与出口单价预测及误差分析）。

用法：python build_deck.py
输出：中期答辩_三国小麦产量与价格预测.pptx
"""

from __future__ import annotations

import json
from pathlib import Path

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent  # 大作业汇报
SUMMARY = ROOT / "程序" / "源代码" / "app" / "data" / "model_summary.json"
SHOTS = ROOT / "程序" / "截图"
OUT = BASE / "中期答辩_三国小麦产量与价格预测.pptx"

INK = RGBColor(0x1F, 0x2D, 0x28)
GREEN = RGBColor(0x1E, 0x6B, 0x4F)
GREEN_LIGHT = RGBColor(0x2F, 0x7D, 0x5B)
AMBER = RGBColor(0xD9, 0xA0, 0x3C)
CREAM = RGBColor(0xF6, 0xF4, 0xEE)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LINE = RGBColor(0xE4, 0xDF, 0xD2)
MUTED = RGBColor(0x6B, 0x7A, 0x72)
FONT = "微软雅黑"

W, H = 13.333, 7.5


def set_font(run, size: float, bold: bool = False, color: RGBColor = INK) -> None:
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = FONT
    run.font.color.rgb = color
    rpr = run._r.get_or_add_rPr()
    ea = rpr.find(qn("a:ea"))
    if ea is None:
        ea = rpr.makeelement(qn("a:ea"), {})
        rpr.append(ea)
    ea.set("typeface", FONT)
    cs = rpr.find(qn("a:cs"))
    if cs is None:
        cs = rpr.makeelement(qn("a:cs"), {})
        rpr.append(cs)
    cs.set("typeface", FONT)


def textbox(slide, x, y, w, h, text, size=14, bold=False, color=INK,
            align=PP_ALIGN.LEFT, spacing=1.15, anchor=MSO_ANCHOR.TOP):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = anchor
    frame.margin_left = 0
    frame.margin_right = 0
    frame.margin_top = 0
    frame.margin_bottom = 0
    lines = text.split("\n")
    for index, line in enumerate(lines):
        para = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        para.alignment = align
        para.line_spacing = spacing
        run = para.add_run()
        run.text = line
        set_font(run, size, bold, color)
    return box


def rect(slide, x, y, w, h, fill, line_color=None, shape=MSO_SHAPE.RECTANGLE, radius=None):
    shp = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    if line_color is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line_color
        shp.line.width = Pt(0.75)
    shp.shadow.inherit = False
    if radius is not None and shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        shp.adjustments[0] = radius
    return shp


def bg(slide, color=CREAM) -> None:
    rect(slide, 0, 0, W, H, color)


def header(slide, title, subtitle="", page=None) -> None:
    bg(slide)
    rect(slide, 0.62, 0.52, 0.09, 0.62, AMBER)
    textbox(slide, 0.86, 0.5, 10.5, 0.62, title, 25, True, INK)
    if subtitle:
        textbox(slide, 0.88, 1.16, 10.8, 0.4, subtitle, 12, False, MUTED)
    rect(slide, 0.62, 1.62, W - 1.24, 0.012, LINE)
    footer(slide, page)


def footer(slide, page=None) -> None:
    textbox(slide, 0.62, 7.06, 8.0, 0.3,
            "三国小麦产量与出口单价预测及误差分析 · 中期答辩", 9, False, MUTED)
    if page is not None:
        textbox(slide, W - 1.1, 7.06, 0.5, 0.3, f"{page:02d}", 9, False, MUTED,
                align=PP_ALIGN.RIGHT)


def bullets(slide, x, y, w, items, size=14, gap=0.42, color=INK, bullet_color=GREEN):
    for index, item in enumerate(items):
        top = y + index * gap
        rect(slide, x, top + 0.11, 0.09, 0.09, bullet_color, shape=MSO_SHAPE.OVAL)
        textbox(slide, x + 0.24, top, w - 0.24, gap, item, size, False, color)


def card(slide, x, y, w, h, fill=WHITE, line=LINE):
    return rect(slide, x, y, w, h, fill, line, MSO_SHAPE.ROUNDED_RECTANGLE, 0.04)


def table(slide, x, y, w, rows, col_widths, header_fill=GREEN, font_size=11.5,
          row_height=0.42):
    shape = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y),
                                   Inches(w), Inches(row_height * len(rows)))
    tbl = shape.table
    total = sum(col_widths)
    for index, width in enumerate(col_widths):
        tbl.columns[index].width = Inches(w * width / total)
    for r, row in enumerate(rows):
        tbl.rows[r].height = Inches(row_height)
        for c, value in enumerate(row):
            cell = tbl.cell(r, c)
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.06)
            cell.margin_top = Inches(0.02)
            cell.margin_bottom = Inches(0.02)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = header_fill if r == 0 else (WHITE if r % 2 else RGBColor(0xFB, 0xF9, 0xF4))
            frame = cell.text_frame
            frame.word_wrap = True
            para = frame.paragraphs[0]
            para.alignment = PP_ALIGN.CENTER if c > 0 else PP_ALIGN.LEFT
            run = para.add_run()
            run.text = str(value)
            set_font(run, font_size, r == 0, WHITE if r == 0 else INK)
    return tbl


def chart_style(chart, legend=True, size=10.5):
    chart.font.size = Pt(size)
    chart.font.name = FONT
    chart.has_legend = legend
    if legend:
        chart.legend.position = XL_LEGEND_POSITION.TOP
        chart.legend.include_in_layout = False


def load_summary():
    with SUMMARY.open(encoding="utf-8") as handle:
        return json.load(handle)


# --------------------------------------------------------------------------- 幻灯片
def slide_cover(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg(slide, GREEN)
    rect(slide, 0, 0, 0.22, H, AMBER)
    textbox(slide, 1.0, 1.0, 8.0, 0.4, "2026 课程设计 · 中期答辩", 13, True, AMBER)
    textbox(slide, 1.0, 2.1, 10.4, 1.9, "三国小麦产量与出口单价\n预测及误差分析", 40, True, WHITE, spacing=1.25)
    rect(slide, 1.0, 4.25, 1.5, 0.05, AMBER)
    textbox(slide, 1.0, 4.55, 10.5, 0.9,
            "最小二乘回归 · 多源特征选型 · 误差理论与不确定度", 16, False, RGBColor(0xD8, 0xE5, 0xDD))
    textbox(slide, 1.0, 5.9, 6.0, 0.9,
            "汇报人：潘睿章\n指导教师：王孝然", 13, False, WHITE, spacing=1.5)
    textbox(slide, 9.4, 5.9, 3.2, 0.4, "2026 年 11 月", 13, False, RGBColor(0xD8, 0xE5, 0xDD),
            align=PP_ALIGN.RIGHT)


def slide_toc(prs, page):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    header(slide, "目 录", "从数据到模型，再到可运行的桌面程序", page)
    items = [
        ("01", "课题与数据", "研究背景 · 目标与内容 · 数据口径 · 方法"),
        ("02", "建模结果", "产量 39 套选型与核验 · 价格共用回归与 12 步预测"),
        ("03", "程序设计", "账户导入 · 逐模型采用 · 走势图 · PDF 报告"),
        ("04", "问题与计划", "误差分析进展 · 难点与解决 · 下一步安排"),
    ]
    for index, (num, title, desc) in enumerate(items):
        top = 1.95 + index * 1.25
        rect(slide, 0.9, top, 0.06, 0.9, AMBER if index % 2 == 0 else GREEN)
        textbox(slide, 1.15, top - 0.05, 1.0, 0.6, num, 26, True, AMBER if index % 2 == 0 else GREEN)
        textbox(slide, 2.15, top - 0.02, 4.2, 0.5, title, 20, True, INK)
        textbox(slide, 2.15, top + 0.48, 9.5, 0.45, desc, 12.5, False, MUTED)


def slide_background(prs, page):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    header(slide, "为什么要盯住这三国的小麦", "供给看产量，成本看单价，两者都需要带误差条的预测", page)

    stats = [("3 国", "加拿大 · 美国 · 澳大利亚"), ("120 条", "3 国 × 40 年面板"),
             ("18 项", "滞后特征 + 五年均值"), ("1.31 亿吨", "2025/26 三国产量合计")]
    for index, (value, label) in enumerate(stats):
        left = 0.65 + index * 3.06
        card(slide, left, 1.95, 2.86, 1.05)
        textbox(slide, left + 0.2, 2.05, 2.4, 0.45, value, 21, True, GREEN)
        textbox(slide, left + 0.2, 2.52, 2.5, 0.35, label, 10.5, False, MUTED)

    bullets(slide, 0.7, 3.35, 6.0, [
        "三国合计 2025/26 产量 40.56 + 54.14 + 35.99 = 130.69 Mt，是全球小麦出口的主要来源。",
        "出口单价波动剧烈：2022-06 加拿大月度出口单价 493 美元/吨，2026-09 回落到 296 美元/吨。",
        "产量年际跳动明显：澳大利亚 2023 年 26.0 Mt、2024 年 34.1 Mt；加拿大 2025 年跳到 40.56 Mt。",
    ], size=12.5, gap=0.95)

    card(slide, 6.9, 3.3, 5.75, 2.75, RGBColor(0xEC, 0xF2, 0xEE), None)
    textbox(slide, 7.15, 3.5, 5.3, 0.4, "对我们意味着什么", 14, True, GREEN)
    textbox(slide, 7.15, 3.95, 5.3, 2.2,
            "· 进口成本 = 数量 × 单价，任何一头预测偏了都会传导到采购与储备决策；\n"
            "· 单一“点预测”不够，必须给出误差范围与失效条件；\n"
            "· 2022 年那样的价格冲击、2025 年那样的产量跳变，正是误差分析要解释的对象。",
            12, False, INK, spacing=1.45)


def slide_goal(prs, page):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    header(slide, "研究目标与内容", "一条产量线，一条价格线，一套误差分析，一个可运行的程序", page)

    cards = [
        ("产量线（年度）", "用 18 项滞后特征与生产数据，对三国各比较 39 套模型，\n给出 2025/26 产量预测并与 USDA 核验值对账。"),
        ("价格线（月度）", "三国共用最小二乘回归，12 步递推出口单价，\n给出名义 95% 区间与“误差超过 10%”的预警月份。"),
        ("误差分析", "粗大误差、系统误差、随机误差、误差合成、\n不确定度、回归显著性——按课程六项逐条落地。"),
        ("程序设计", "本地账户登录的桌面程序：数据由账户自己导入，\n候选模型逐项采用，结果可导出、报告可打印。"),
    ]
    for index, (title, body) in enumerate(cards):
        col = index % 2
        row = index // 2
        left = 0.65 + col * 6.2
        top = 1.95 + row * 2.15
        card(slide, left, top, 5.9, 1.8)
        rect(slide, left, top, 0.07, 1.8, GREEN if index % 2 == 0 else AMBER)
        textbox(slide, left + 0.3, top + 0.22, 5.2, 0.4, title, 15, True, GREEN)
        textbox(slide, left + 0.3, top + 0.75, 5.3, 1.1, body, 11.5, False, INK, spacing=1.4)

    textbox(slide, 0.65, 6.55, 12.0, 0.4,
            "验收口径：产量误差 ≤5%（美国、澳大利亚已达标）；价格一步 MAE <8 美元/吨（实测 5.5–6.2）。",
            11, False, MUTED)


def slide_data(prs, page):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    header(slide, "数据与口径", "六类公开数据，统一到“预测 t 年时只能看到 t−1 / t−2”的滞后规则", page)
    rows = [
        ["数据源", "覆盖期间", "提供什么", "滞后"],
        ["USDA PSD", "1961–2024", "产量、面积、单产、库存、贸易", "t−1"],
        ["FAOSTAT", "1981–2023", "产量、面积、单产（交叉校验）", "t−2"],
        ["NASA POWER", "1981–2024", "月气温、降水（每国 2 个站点）", "t−1"],
        ["World Bank WDI", "1981–2023", "化肥使用强度", "t−2"],
        ["NOAA ONI", "1981–2024", "JJA / SON 海温异常", "t−1"],
        ["Pink Sheet", "1981–2024", "化肥价格指数（2010 = 100）", "t−1"],
    ]
    table(slide, 0.65, 1.95, 8.1, rows, [2.1, 1.5, 4.3, 0.8], font_size=11)

    card(slide, 9.0, 1.95, 3.7, 3.55)
    textbox(slide, 9.22, 2.12, 3.3, 0.4, "建模面板", 13.5, True, GREEN)
    textbox(slide, 9.22, 2.55, 3.3, 3.6,
            "· 3 国 × 40 年 = 120 条\n\n"
            "· 18 项滞后特征：产量/面积/单产异常、\n  库存与贸易比、FAO 交叉项、气象、\n  ONI、化肥量价\n\n"
            "· 每国 1986–2024 训练，2025 年只给\n  特征、标签留空\n\n"
            "· 2025 公布值仅用于事后核验",
            11, False, INK, spacing=1.3)

    textbox(slide, 0.65, 6.55, 12.2, 0.4,
            "预测 t 年时，USDA / NASA / NOAA / Pink Sheet 取到 t−1，FAOSTAT / WDI 取到 t−2——宁可少用一年数据，也不让未来信息漏进来。",
            10.5, False, MUTED)


def slide_method(prs, page):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    header(slide, "方法：最小二乘是主线，误差理论是尺子", "参数用正规方程解，结果用误差指标验收", page)

    card(slide, 0.65, 1.95, 6.0, 4.35)
    textbox(slide, 0.9, 2.1, 5.5, 0.4, "参数估计", 14, True, GREEN)
    textbox(slide, 0.9, 2.55, 5.5, 3.5,
            "线性模型  y = Xβ + ε\n"
            "正规方程  XᵀX β = Xᵀ y\n"
            "岭回归    β = (XᵀX + αI)⁻¹ Xᵀ y\n\n"
            "价格线（三国共用斜率、各自截距）：\n"
            "P̂ᵢ,ₜ = αᵢ + β₁·Pᵢ,ₜ₋₁ + β₂·Wₜ₋₁\n\n"
            "β₁ = 0.8376，β₂ = 0.1046\n"
            "α：美国 17.79 / 加拿大 19.70 / 澳大利亚 16.88",
            11.5, False, INK, spacing=1.4)

    card(slide, 6.95, 1.95, 5.75, 4.35)
    textbox(slide, 7.2, 2.1, 5.2, 0.4, "误差理论的六个落点", 14, True, GREEN)
    rows = [
        ("粗大误差", "格罗布斯 / 罗曼诺夫斯基判别异常年"),
        ("系统误差", "国别截距吸收基准差；HRW 项刻画共同成分"),
        ("随机误差", "回测残差的 RMSE 与标准差"),
        ("误差合成", "产量与价格的合成不确定度"),
        ("测量不确定度", "95% 区间的 A 类 / B 类评定"),
        ("显著性", "F 检验、t 检验、R²"),
    ]
    for index, (name, desc) in enumerate(rows):
        top = 2.62 + index * 0.6
        textbox(slide, 7.2, top, 1.35, 0.4, name, 11.5, True, GREEN_LIGHT)
        textbox(slide, 8.6, top, 4.0, 0.5, desc, 10.5, False, INK)


def slide_production(prs, page, data):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    header(slide, "产量：39 套方案里挑一套", "每国 9 个单源基准 + 30 个多源配置，完整对比 117 条记录", page)
    adopted = data["production"]["adopted"]
    rows = [["国家", "采用模型", "历史 MAE（万吨）", "2025 预测（Mt）", "2025 误差率"]]
    for code, name in (("CAN", "加拿大"), ("USA", "美国"), ("AUS", "澳大利亚")):
        item = adopted[code]
        rows.append([name, item["model"], f"{item['mae_wt']:.2f}",
                     f"{item['pred_mt']:.2f}", f"{item['err_pct']:.2f}%"])
    table(slide, 0.65, 1.95, 12.0, rows, [1.2, 4.4, 2.0, 2.0, 1.8], font_size=11)

    textbox(slide, 0.65, 3.95, 5.9, 0.4, "选型标准", 13.5, True, GREEN)
    textbox(slide, 0.65, 4.4, 5.9, 1.9,
            "· 加拿大：按 2010–2024 年逐年回测 MAE 选，\n  15 年窗口线性趋势最稳（280.39 万吨）。\n"
            "· 美国、澳大利亚：按 2025/26 单年绝对误差选，\n  误差分别为 0.30% 与 0.67%。",
            11, False, INK, spacing=1.45)

    card(slide, 6.9, 3.95, 5.8, 2.15, RGBColor(0xEC, 0xF2, 0xEE), None)
    textbox(slide, 7.12, 4.1, 5.4, 0.4, "为什么会有两套标准", 13, True, GREEN)
    textbox(slide, 7.12, 4.52, 5.4, 1.6,
            "多年回测 MAE 衡量“平时准不准”，\n2025 单年误差衡量“这一次准不准”。\n"
            "美国、澳大利亚的 2025 年是常规年，用单年标准；\n加拿大 2025 年是跳变年，用多年标准更稳。",
            10.5, False, INK, spacing=1.35)


def slide_verify(prs, page, data):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    header(slide, "产量核验：两国很准，加拿大偏了 5.8 Mt", "2025/26 USDA 公布值用于事后对账，不参与建模", page)
    adopted = data["production"]["adopted"]
    actual = data["production"]["actual_mt"]

    chart_data = CategoryChartData()
    chart_data.categories = ["加拿大", "美国", "澳大利亚"]
    chart_data.add_series("采用模型预测", [round(adopted[c]["pred_mt"], 2) for c in ("CAN", "USA", "AUS")])
    chart_data.add_series("USDA 核验值", [round(actual[c], 2) for c in ("CAN", "USA", "AUS")])
    graphic = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.65), Inches(1.9),
                                     Inches(7.3), Inches(4.4), chart_data)
    chart = graphic.chart
    chart_style(chart)
    chart.plots[0].gap_width = 70
    chart.plots[0].has_data_labels = True
    chart.plots[0].data_labels.font.size = Pt(9.5)
    chart.plots[0].data_labels.number_format = "0.00"
    chart.value_axis.maximum_scale = 60
    chart.value_axis.minimum_scale = 0
    chart.value_axis.has_major_gridlines = True
    chart.series[0].format.fill.solid()
    chart.series[0].format.fill.fore_color.rgb = GREEN
    chart.series[1].format.fill.solid()
    chart.series[1].format.fill.fore_color.rgb = AMBER

    card(slide, 8.25, 1.9, 4.45, 4.4)
    textbox(slide, 8.45, 2.05, 4.05, 0.4, "结论", 13.5, True, GREEN)
    textbox(slide, 8.45, 2.5, 4.05, 3.6,
            "· 美国 54.30 vs 54.14，误差 0.30%\n\n"
            "· 澳大利亚 36.23 vs 35.99，误差 0.67%\n\n"
            "· 加拿大 34.76 vs 40.56，误差 14.30%\n\n"
            "加拿大 2025 年从 32–34 Mt 跳到 40.56 Mt，\n趋势外推必然低估；这是结构性突变，\n不是随机误差。",
            11, False, INK, spacing=1.35)


def slide_price_model(prs, page, data):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    header(slide, "价格：一套程序，三国各自出价", "共用斜率、各自截距，12 步递推", page)
    backtest = {row["country"]: row for row in data["price"]["backtest"] if row["step"] == 1}

    rows = [["国家", "MAE", "RMSE", "平均误差", "误差标准差", "95% 半宽"]]
    for code, name in (("USA", "美国"), ("CAN", "加拿大"), ("AUS", "澳大利亚")):
        row = backtest[code]
        rows.append([name, f"{row['mae']:.2f}", f"{row['rmse']:.2f}", f"{row['bias']:.2f}",
                     f"{row['sd']:.2f}", f"{row['half']:.2f}"])
    table(slide, 0.65, 1.95, 7.0, rows, [1.3, 1.1, 1.1, 1.2, 1.4, 1.2], font_size=11)

    textbox(slide, 0.65, 3.85, 7.0, 0.35,
            "2024-01 → 2026-09 逐月滚动回测，单位：美元/吨", 10.5, False, MUTED)
    bullets(slide, 0.65, 4.35, 7.1, [
        "三国平均误差都为正（+2.0 ~ +2.8 美元/吨）：回测期模型整体略偏高估。",
        "加拿大 MAE 最低但 RMSE 最高：多数月份准，个别月份偏得远。",
        "澳大利亚 MAE 5.66、RMSE 6.75，是三国里最稳的一组。",
    ], size=11, gap=0.55)

    card(slide, 8.0, 1.95, 4.7, 3.6)
    textbox(slide, 8.22, 2.1, 4.3, 0.4, "比“沿用上月价”好在哪", 13, True, GREEN)
    textbox(slide, 8.22, 2.55, 4.3, 3.6,
            "同样 33 个月回测：\n"
            "· 美国 MAE 6.19 vs 6.47\n"
            "· 加拿大 5.52 vs 5.52\n"
            "· 澳大利亚 5.66 vs 5.70\n\n"
            "RMSE 三国全部下降，说明加入\nHRW 基准价后，极端月份的\n误差被压住了一些。",
            11, False, INK, spacing=1.4)


def slide_price_forecast(prs, page, data):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    header(slide, "价格：12 步递推与 95% 区间", "2026-10 补估、11 月当月预测，12 月起为“基准价不变”情景", page)
    forecast = data["price"]["forecast"]
    chart_data = CategoryChartData()
    chart_data.categories = [item["month"][2:] for item in forecast]
    for code, name in (("USA", "美国"), ("CAN", "加拿大"), ("AUS", "澳大利亚")):
        chart_data.add_series(name, [round(item[code], 1) for item in forecast])
    graphic = slide.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, Inches(0.65), Inches(1.9),
                                     Inches(7.9), Inches(4.5), chart_data)
    chart = graphic.chart
    chart_style(chart)
    chart.value_axis.minimum_scale = 260
    chart.value_axis.maximum_scale = 340
    chart.value_axis.has_major_gridlines = True
    for series in chart.series:
        series.format.line.width = Pt(2.2)
    chart.series[0].format.line.color.rgb = AMBER
    chart.series[1].format.line.color.rgb = GREEN
    chart.series[2].format.line.color.rgb = RGBColor(0x3F, 0x6E, 0x8C)

    card(slide, 8.7, 1.9, 4.0, 4.5)
    textbox(slide, 8.9, 2.05, 3.65, 0.4, "怎么读这张图", 13, True, GREEN)
    textbox(slide, 8.9, 2.5, 3.65, 3.8,
            "· 2026-10 美国 295.5、加拿大 304.2、\n  澳大利亚 282.6 美元/吨\n\n"
            "· 2027-09 分别升到 311.2 / 322.5 /\n  304.6（基准价 317 不变情景）\n\n"
            "· 区间宽度由同步长回测误差决定，\n  一步约 ±14.5 美元/吨\n\n"
            "· 7–9 月三国误差都超过 10%，\n  只能当趋势参考",
            10.5, False, INK, spacing=1.3)


def slide_app_overview(prs, page):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    header(slide, "程序设计：一个离线可运行的桌面程序", "本地账户 · 六页界面 · 结果与误差同屏", page)
    pic = SHOTS / "03_overview.png"
    slide.shapes.add_picture(str(pic), Inches(0.7), Inches(1.95), width=Inches(7.2))
    textbox(slide, 8.55, 1.95, 4.2, 0.4, "已实现", 13.5, True, GREEN)
    textbox(slide, 8.55, 2.4, 4.15, 3.9,
            "· 注册 / 登录 / 记住账号\n   （PBKDF2 24 万次迭代）\n\n"
            "· 数据总览：本账户导入了什么\n\n"
            "· 产量页：导入 → 推荐 → 自己采用\n\n"
            "· 价格页：导入 → 12 步递推 + 区间\n\n"
            "· 误差页：回测明细 + 课程六项对照\n\n"
            "· 数据导出：三份 CSV + 一份 PDF",
            10.5, False, INK, spacing=1.32)


def slide_app_pages(prs, page):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    header(slide, "程序：产量数据自己导入，模型自己选", "不预设国家与年份，导入几个算几个；推荐只是建议，采用由使用者决定", page)
    slide.shapes.add_picture(str(SHOTS / "04_production.png"), Inches(0.65), Inches(1.9), width=Inches(7.3))
    card(slide, 8.85, 1.9, 3.85, 4.1)
    textbox(slide, 9.05, 2.05, 3.5, 0.4, "这一页怎么用", 12.5, True, GREEN)
    textbox(slide, 9.05, 2.5, 3.5, 3.3,
            "· 导入 CSV，或手动录入、\n  Excel 直接粘贴\n\n"
            "· 7 个模型现场拟合，\n  回测 MAE 最小标「推荐」\n\n"
            "· 每行「采用」由使用者点，\n  随时可以改选\n\n"
            "· 目标年 = 最后一年 + 1\n  （示例数据为 2026）",
            10.5, False, INK, spacing=1.3)
    textbox(slide, 8.85, 6.2, 3.9, 0.6,
            "下方走势图：实际产量实线 + 采用模型的预测虚线。", 9.5, False, MUTED)


def slide_app_price(prs, page):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    header(slide, "程序：价格也由账户导入，一国一列", "长表「月份 / 国家 / 出口单价 / 基准价」，导入几个国家就画几条线", page)
    slide.shapes.add_picture(str(SHOTS / "05_price.png"), Inches(0.65), Inches(1.9), width=Inches(7.3))
    card(slide, 8.85, 1.9, 3.85, 4.1)
    textbox(slide, 9.05, 2.05, 3.5, 0.4, "共用回归怎么算", 12.5, True, GREEN)
    textbox(slide, 9.05, 2.5, 3.5, 3.3,
            "· 共用斜率、各国截距，\n  现场解正规方程\n\n"
            "· 递推 12 个月，附名义\n  95% 区间\n\n"
            "· 情景基准价可改，\n  换成 317 或 347 重算\n\n"
            "· 回测只用当月之前的数据",
            10.5, False, INK, spacing=1.3)
    textbox(slide, 8.85, 6.2, 3.9, 0.6,
            "价格高的国家在 2022 年冲得最猛，回归把这段共同波动吸收进 β₂。", 9.5, False, MUTED)


def slide_app_report(prs, page):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    header(slide, "程序：结果能导出，也能打印报告", "三份 CSV + 一份 PDF，对应课程要求的“输出保存、打印、报告自动生成”", page)
    slide.shapes.add_picture(str(SHOTS / "07_report.png"), Inches(0.65), Inches(1.9), width=Inches(7.3))
    card(slide, 8.85, 1.9, 3.85, 4.1)
    textbox(slide, 9.05, 2.05, 3.5, 0.4, "报告里有什么", 12.5, True, GREEN)
    textbox(slide, 9.05, 2.5, 3.5, 3.3,
            "· 数据概览与各国采用模型\n\n"
            "· 候选模型对比：MAE、最近年\n  误差、目标年预测\n\n"
            "· 价格参数、回测与 12 步预测\n\n"
            "· 结论与口径说明，可直接打印",
            10.5, False, INK, spacing=1.32)
    textbox(slide, 8.85, 6.2, 3.9, 0.6,
            "PDF 由程序排版，不依赖 Office；导出的 CSV 落到本账户目录。", 9.5, False, MUTED)


def slide_app_data(prs, page):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    header(slide, "程序：账户与数据都在本地", "每个账户一个目录，不联网、不写注册表", page)

    card(slide, 0.65, 1.95, 6.1, 3.55)
    textbox(slide, 0.9, 2.1, 5.6, 0.4, "目录结构", 13, True, GREEN)
    textbox(slide, 0.9, 2.55, 5.6, 3.6,
            "大作业汇报\\程序\\\n"
            "├─ 源代码\\        Python + PySide6\n"
            "├─ 发布\\          双击即用的 exe\n"
            "├─ 用户数据\\\n"
            "│   ├─ app.db     账户与预测记录\n"
            "│   └─ users\\u1\\ 个人导入/导出\n"
            "└─ 截图\\          汇报素材",
            11, False, INK, spacing=1.35)

    card(slide, 7.0, 1.95, 5.7, 3.55)
    textbox(slide, 7.25, 2.1, 5.2, 0.4, "隔离与安全", 13, True, GREEN)
    bullets(slide, 7.25, 2.62, 5.2, [
        "密码只存 PBKDF2 散列，库里没有明文",
        "所有查询带 user_id，换账户看不到彼此",
        "数据目录由 datadir.txt 指定，全在项目内",
        "不写注册表、不产生 C 盘缓存",
    ], size=11, gap=0.6)

    textbox(slide, 0.65, 5.75, 12.0, 0.6,
            "启动方式：双击 发布\\三国小麦预测系统\\三国小麦预测系统.exe；数据自动落到 用户数据\\，换电脑时整个“程序”文件夹拷走即可。",
            10.5, False, MUTED)


def slide_errors(prs, page):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    header(slide, "误差分析：已经落了几项，还差几项", "课程六项方法逐条对账，避免“只报结果不报误差”", page)
    rows = [
        ["方法", "章节", "状态", "当前证据 / 待办"],
        ["随机误差与残余标准差", "第二章·第六章", "已完成", "价格一步 RMSE 6.75–7.47 美元/吨；产量回测 MAE 逐国给出"],
        ["系统误差识别", "第二章", "部分完成", "国别截距 α 分离基准差；HRW 项解释三国共同成分"],
        ["测量不确定度", "第四章", "部分完成", "95% 区间由同步长经验误差给出，待补 A/B 类评定"],
        ["粗大误差判别", "第二章", "进行中", "对价格残差做格罗布斯检验，标出 2022 年异常月"],
        ["误差合成", "第三章", "待开始", "把产量误差与价格误差合成为综合不确定度"],
        ["回归显著性检验", "第六章", "待开始", "补 F 检验、t 检验与 R²，证明 β₁、β₂ 显著"],
    ]
    table(slide, 0.65, 1.95, 12.0, rows, [2.6, 1.9, 1.2, 6.3], font_size=10.5, row_height=0.6)


def slide_difficulties(prs, page):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    header(slide, "难点与解决", "四个卡点，四条对策", page)
    items = [
        ("2025 年加拿大跳变", "产量从五年均值 32.42 Mt 跳到 40.56 Mt，趋势外推低估 5.80 Mt。",
         "对策：在误差分析中单列结构突变；改用 15 年窗口，不用更长样本。"),
        ("数据口径不一致", "USDA 市场年、FAOSTAT 收获年、气象日历年，直接拼接会串年。",
         "对策：统一滞后规则，t−1 / t−2 分别取数，先对齐再建模。"),
        ("价格样本短", "2016 年以后才有完整的月度出口单价，单国样本不足。",
         "对策：三国共用斜率、各自截距，把 378 条观测并起来估参数。"),
        ("本地多账户", "要求登录且数据不串；数据不能落 C 盘。",
         "对策：SQLite + 每用户目录 + datadir.txt，全部写在项目内。"),
    ]
    for index, (title, problem, solution) in enumerate(items):
        col = index % 2
        row = index // 2
        left = 0.65 + col * 6.2
        top = 1.95 + row * 2.15
        card(slide, left, top, 5.9, 1.85)
        textbox(slide, left + 0.28, top + 0.14, 5.4, 0.4, title, 13.5, True, GREEN)
        textbox(slide, left + 0.28, top + 0.58, 5.4, 0.6, problem, 10.5, False, INK, spacing=1.25)
        textbox(slide, left + 0.28, top + 1.24, 5.4, 0.5, solution, 10.5, False, GREEN_LIGHT, spacing=1.25)


def slide_plan(prs, page):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    header(slide, "下一步：把误差分析做实，收口结题", "程序骨架已跑通，12 月补检验，1 月交材料", page)

    rows = [
        ["时间", "工作内容", "产出"],
        ["12 月上旬", "程序改成“账户导入 + 逐模型采用”，补手动录入与 PDF 报告", "已完成（v0.4）"],
        ["12 月中旬", "误差六项做实：格罗布斯、F/t 检验、A/B 类不确定度", "误差分析章节定稿"],
        ["12 月下旬", "价格情景对比图、说明书初稿、开题材料归档", "说明书初稿 + 图表"],
        ["1 月上旬", "结题答辩 PPT、演示视频、最终打包", "结题材料"],
    ]
    table(slide, 0.65, 1.95, 7.7, rows, [1.5, 4.4, 3.0], font_size=10.5, row_height=0.62)

    card(slide, 8.65, 1.95, 4.0, 3.2)
    textbox(slide, 8.85, 2.1, 3.6, 0.4, "分工", 13, True, GREEN)
    textbox(slide, 8.85, 2.55, 3.6, 2.5,
            "· 数据与建模：面板、选型、误差检验\n\n"
            "· 程序设计：界面、计算、打包与测试\n\n"
            "· 报告与答辩：PPT、说明书、演示",
            10.5, False, INK, spacing=1.35)

    textbox(slide, 0.65, 5.3, 12.0, 0.5,
            "里程碑：12 月底前完成误差六项与价格情景参数化；1 月上旬交说明书与结题材料。",
            11, False, GREEN_LIGHT)
    textbox(slide, 0.65, 6.5, 12.0, 0.4,
            "当前进度：数据、模型、程序（导入 / 采用 / 报告）已完成；误差六项检验进行中。",
            10.5, False, MUTED)


def slide_thanks(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg(slide, GREEN)
    rect(slide, 0, 0, 0.22, H, AMBER)
    textbox(slide, 1.0, 2.5, 10.0, 0.9, "感谢聆听，请老师指正", 34, True, WHITE)
    textbox(slide, 1.0, 3.6, 10.0, 0.5, "三国小麦产量与出口单价预测及误差分析", 15, False,
            RGBColor(0xD8, 0xE5, 0xDD))
    rect(slide, 1.0, 4.35, 1.4, 0.05, AMBER)
    textbox(slide, 1.0, 4.7, 8.0, 0.6, "潘睿章 · 2026 年 11 月", 13, False,
            RGBColor(0xD8, 0xE5, 0xDD))


def add_notes(slide, text: str) -> None:
    slide.notes_slide.notes_text_frame.text = text


def main() -> None:
    data = load_summary()
    prs = Presentation()
    prs.slide_width = Inches(W)
    prs.slide_height = Inches(H)

    slide_cover(prs)
    slide_toc(prs, 2)
    slide_background(prs, 3)
    slide_goal(prs, 4)
    slide_data(prs, 5)
    slide_method(prs, 6)
    slide_production(prs, 7, data)
    slide_verify(prs, 8, data)
    slide_price_model(prs, 9, data)
    slide_price_forecast(prs, 10, data)
    slide_app_overview(prs, 11)
    slide_app_pages(prs, 12)
    slide_app_price(prs, 13)
    slide_app_report(prs, 14)
    slide_app_data(prs, 15)
    slide_errors(prs, 16)
    slide_difficulties(prs, 17)
    slide_plan(prs, 18)
    slide_thanks(prs)

    notes = {
        1: "开场：说明题目来自课程设计，自己负责程序设计部分。",
        3: "强调三国合计产量与价格波动；2022 年峰值、2025 年加拿大跳变是两个关键事实。",
        7: "说明 39 套方案的口径：9 个单源基准 + 30 个多源配置；加拿大另补两种面积×单产模型。",
        8: "核验值是 USDA FAS 2025/26 公布值，只在事后使用；加拿大偏 5.8 Mt 要主动讲，别等老师问。",
        10: "12 步是情景推演：12 月起假定 HRW 基准价维持 317 美元/吨；7-9 月误差超 10%。",
        11: "现场可演示：登录、切页、复算、导出 CSV。",
        14: "误差分析是课程重点，主动说清哪些做完了、哪些在做。",
        16: "下一步计划按 12 月/1 月排，分工按实际组员补名字。",
    }
    for index, slide in enumerate(prs.slides, start=1):
        if index in notes:
            add_notes(slide, notes[index])

    prs.save(OUT)
    print("saved", OUT, len(prs.slides), "slides")


if __name__ == "__main__":
    main()
