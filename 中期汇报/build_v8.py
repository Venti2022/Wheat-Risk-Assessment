# -*- coding: utf-8 -*-
"""v7 -> v8：
  1) 新增一页“产量：三国为什么各用一个模型”（原理 / 为什么选 / 对比 / 代价）
  2) 产量曲线页修配色（澳大利亚改紫）与纵轴上限（65->80，黄线不再被切顶）
  3) 第 8 页补“为什么这样建模”一行
"""
import copy
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn
from pptx.opc.constants import RELATIONSHIP_TYPE as RT

SRC = r"D:\大学~~~\误差分析\大作业汇报\中期汇报\中期答辩_三国小麦产量与出口单价预测-v7.pptx"
DST = r"D:\大学~~~\误差分析\大作业汇报\中期汇报\中期答辩_三国小麦产量与出口单价预测-v8.pptx"

TEAL = "107681"
DARK = "14343F"
BODY = "24343D"
GREY = "677780"
LIGHT = "EDF3F6"
GOLD = "C5A26D"
PLUM = "7B5EA7"
WHITE = "FFFFFF"
YAHEI = "Microsoft YaHei"


def rgb(h):
    return RGBColor.from_string(h)


def find(slide, sid):
    for shp in slide.shapes:
        if shp.shape_id == sid:
            return shp
    raise KeyError(sid)


def textbox(slide, x, y, w, h):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.paragraphs[0].text = ""
    return box


def para(tf, runs, first=False, space_before=0):
    p = tf.paragraphs[0] if first else tf.add_paragraph()
    if first:
        p.text = ""
    if space_before:
        p.space_before = Pt(space_before)
    for text, size, color, bold, font in runs:
        r = p.add_run()
        r.text = text
        r.font.name = font
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = rgb(color)
    return p


def card(slide, x, y, w, h):
    box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    box.fill.solid()
    box.fill.fore_color.rgb = rgb(LIGHT)
    box.line.fill.background()
    box.shadow.inherit = False
    box.adjustments[0] = 0.05
    return box


def duplicate_slide(prs, src):
    new = prs.slides.add_slide(src.slide_layout)
    for shp in list(new.shapes):
        shp._element.getparent().remove(shp._element)
    rmap = {}
    for rId, rel in src.part.rels.items():
        if rel.reltype in (RT.SLIDE_LAYOUT, RT.NOTES_SLIDE):
            continue
        rmap[rId] = new.part.relate_to(rel.target_part, rel.reltype)
    ns = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
    for shp in src.shapes:
        el = copy.deepcopy(shp._element)
        for node in el.iter():
            for attr, value in list(node.attrib.items()):
                if attr.startswith(ns) and value in rmap:
                    node.set(attr, rmap[value])
        new.shapes._spTree.append(el)
    return new


def strip(slide, keep):
    for shp in list(slide.shapes):
        if shp.shape_id not in keep:
            shp._element.getparent().remove(shp._element)


def move_slide(prs, slide, index):
    lst = prs.slides._sldIdLst
    for sldId in list(lst):
        if prs.part.related_part(sldId.rId) is slide.part:
            lst.remove(sldId)
            lst.insert(index, sldId)
            return


prs = Presentation(SRC)
s8 = prs.slides[7]
s9 = prs.slides[8]

# ===================== 第 8 页：补“为什么这样建模” =====================
para(textbox(s8, 0.73, 5.76, 11.88, 0.42).text_frame,
     [("为什么这样建模：", 10.5, TEAL, True, YAHEI),
      ("岭回归在特征相关时把系数往 0 收缩，避免过拟合；共用斜率把三国样本合起来估 β，缓解单国样本不足。",
       10.5, BODY, False, YAHEI)], first=True)

# ===================== 第 9 页（新）：三国为什么各用一个模型 =====================
s_new = duplicate_slide(prs, s9)
strip(s_new, {10, 11, 12, 13, 14, 15, 16, 17})
para(find(s_new, 13).text_frame, [("产量：三国为什么各用一个模型", 28.5, DARK, True, YAHEI)], first=True)

CARDS = [
    ("加拿大", "15 年窗口线性趋势",
     "取最近 15 年做 y = a + b·t 的最小二乘，把 t 外推到 2025/26。",
     "2010–2024 逐年回测 MAE 280.39 万吨，全部候选里最低。",
     "次优“面积×单产”288.71、五年均值 330.92、十年增量 470.82。",
     "代价：跳变年跟不上，低估 5.80 Mt（14.30%）。"),
    ("美国", "双源生产 · 对数产量趋势岭回归",
     "对 ln(产量) 建趋势项，叠加上年生产指标，岭回归把系数向 0 收缩。",
     "39 套方案里 2025/26 误差最小：0.30%（54.301 vs 54.137）。",
     "历史 MAE 392.93 只排第 13；历史最优的极端随机树 291.35，但 2025 误差 13.28%。",
     "代价：选型用了 2025 单年误差，属事后筛选。"),
    ("澳大利亚", "四源投入 · 上年产量锚定岭回归",
     "以上年产量为锚，叠加投入与气候异常项，岭回归收缩，抗干旱年份跳变。",
     "2025/26 误差 0.67%（36.225 vs 35.985），候选里最小。",
     "历史 MAE 680.11 排第 30；五源岭回归 570.70 更低，但 2025 误差 0.88%。",
     "代价：同美国，属事后筛选。"),
]
for i, (country, model, principle, why, compare, cost) in enumerate(CARDS):
    x = 0.73 + i * 3.99
    card(s_new, x, 1.95, 3.86, 3.55)
    para(textbox(s_new, x + 0.18, 2.07, 3.5, 0.22).text_frame,
         [(country, 11, TEAL, True, YAHEI)], first=True)
    para(textbox(s_new, x + 0.18, 2.32, 3.5, 0.62).text_frame,
         [(model, 13.5, DARK, True, YAHEI)], first=True)

    para(textbox(s_new, x + 0.18, 3.02, 3.5, 0.20).text_frame,
         [("原理", 9.5, TEAL, True, YAHEI)], first=True)
    para(textbox(s_new, x + 0.18, 3.24, 3.5, 0.58).text_frame,
         [(principle, 10, BODY, False, YAHEI)], first=True)

    para(textbox(s_new, x + 0.18, 3.90, 3.5, 0.20).text_frame,
         [("为什么选它", 9.5, TEAL, True, YAHEI)], first=True)
    para(textbox(s_new, x + 0.18, 4.12, 3.5, 0.58).text_frame,
         [(why, 10, BODY, False, YAHEI)], first=True)

    para(textbox(s_new, x + 0.18, 4.76, 3.5, 0.66).text_frame,
         [(compare, 9, GREY, False, YAHEI)], first=True)
    para(textbox(s_new, x + 0.18, 5.22, 3.5, 0.24).text_frame,
         [(cost, 9, GREY, False, YAHEI)], first=True)

bar = s_new.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.73), Inches(5.68), Inches(11.88), Inches(0.52))
bar.fill.solid()
bar.fill.fore_color.rgb = rgb(LIGHT)
bar.line.fill.background()
bar.shadow.inherit = False
para(textbox(s_new, 0.92, 5.72, 11.5, 0.44).text_frame,
     [("三国生成机制不同，所以模型不同：加拿大看长期趋势，美国看趋势+生产端，澳大利亚受干旱驱动要锚定上年。",
       11.5, DARK, True, YAHEI)], first=True)
para(textbox(s_new, 0.73, 6.32, 11.88, 0.24).text_frame,
     [("美、澳的选型用过 2025/26 单年误差，属事后筛选；结题阶段用统一规则与独立样本复核。", 9.5, GREY, False, YAHEI)],
     first=True)

s_new.notes_slide.notes_text_frame.text = (
    "三国各用一套模型，是因为产量生成机制不一样。加拿大看长期趋势，15 年窗口线性回归的多年回测 MAE 最低 280.39 万吨；"
    "美国在对数产量上加趋势项和生产端指标，岭回归收缩系数，2025/26 误差 0.30%；"
    "澳大利亚受干旱驱动、年际跳变大，以上年产量为锚再加投入与气候项，2025/26 误差 0.67%。"
    "要如实说明：美、澳是按 2025 单年误差事后挑的，加拿大是按历史 MAE 选的，结题阶段要统一规则再验证。")

# ===================== 产量曲线页：配色与纵轴 =====================
MAP = {"加拿大": TEAL, "美国": GOLD, "澳大利亚": PLUM}
chart = [sh for sh in s9.shapes if sh.has_chart][0].chart
for s in chart.series:
    base = s.name.split("·")[0]
    color = MAP.get(base, TEAL)
    if "·预测" in s.name:
        s.format.line.color.rgb = rgb(color)
    elif "·公布" in s.name:
        pass
    else:
        s.format.line.color.rgb = rgb(color)
chart.value_axis.maximum_scale = 80

# 价格页：结论条补上“为什么用这个模型”
s_price = prs.slides[9]   # 出口单价页
for shp in s_price.shapes:
    if shp.has_text_frame and shp.text_frame.text.startswith("三国一步回测 MAE 均低于 8"):
        p0 = shp.text_frame.paragraphs[0]
        p0.runs[0].text = ("共用斜率让三国样本合起来估 β：一步回测 MAE 5.52–6.19，既低于 8 美元/吨目标，也优于沿用上月价格。")
        for extra in list(p0.runs)[1:]:
            extra._r.getparent().remove(extra._r)

# ===================== 排序与页码 =====================
move_slide(prs, s_new, 8)      # 放在回归模型页之后、曲线页之前

for i, slide in enumerate(prs.slides, start=1):
    for shp in slide.shapes:
        if not shp.has_text_frame:
            continue
        t = shp.text_frame.text.strip()
        if shp.top and shp.top > Inches(6.9) and t.isdigit() and len(t) == 2:
            shp.text_frame.paragraphs[0].runs[0].text = f"{i:02d}"

prs.save(DST)
print("saved", DST, len(prs.slides))
