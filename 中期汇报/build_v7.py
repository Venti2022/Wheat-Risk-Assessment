# -*- coding: utf-8 -*-
"""v6 -> v7：按组员建议改
  1) 第 4 页删“40 年建模面板 / 年度滞后特征”两块 AI 味术语，换成 t 的定义
  2) 第 9 页柱状图换成“历史 + 预测 + 公布值”曲线
  3) 新增“评估系统：两条线怎么合成供给风险”一页
  4) 删掉“误差理论应用进展”一页
  5) 计划页表格换成时间轴
"""
import copy
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_MARKER_STYLE, XL_TICK_MARK
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.chart.data import CategoryChartData
from pptx.oxml.ns import qn
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
import csv

SRC = r"D:\大学~~~\误差分析\大作业汇报\中期汇报\中期答辩_三国小麦产量与出口单价预测-v6.pptx"
DST = r"D:\大学~~~\误差分析\大作业汇报\中期汇报\中期答辩_三国小麦产量与出口单价预测-v7.pptx"
PANEL = r"D:\大学~~~\误差分析\大作业汇报\所用到数据\预处理面板\三国建模面板.csv"

TEAL = "107681"
DARK = "14343F"
BODY = "24343D"
GREY = "677780"
LIGHT = "EDF3F6"
LINE = "D9E5E8"
GOLD = "C5A26D"
AXIS = "8FA3AA"
WHITE = "FFFFFF"
YAHEI = "Microsoft YaHei"
CHROME = {9, 10, 11, 12, 13, 14, 15, 16, 17}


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


def para(tf, runs, first=False, space_before=0, align=None):
    p = tf.paragraphs[0] if first else tf.add_paragraph()
    if first:
        p.text = ""
    if space_before:
        p.space_before = Pt(space_before)
    if align is not None:
        p.alignment = align
    for text, size, color, bold, font in runs:
        r = p.add_run()
        r.text = text
        r.font.name = font
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = rgb(color)
    return p


def rect(slide, x, y, w, h, fill=LIGHT, shape=MSO_SHAPE.RECTANGLE, radius=None):
    box = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    box.fill.solid()
    box.fill.fore_color.rgb = rgb(fill)
    box.line.fill.background()
    box.shadow.inherit = False
    if radius is not None:
        box.adjustments[0] = radius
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


def delete_slide(prs, slide):
    lst = prs.slides._sldIdLst
    for sldId in list(lst):
        if prs.part.related_part(sldId.rId) is slide.part:
            lst.remove(sldId)
            prs.part.drop_rel(sldId.rId)
            return


# ------------------------------------------------------------------ 数据
series = {}
with open(PANEL, encoding="utf-8-sig") as f:
    for row in csv.DictReader(f):
        c = row["国家"]
        y = int(row["目标市场年"])
        v = row["实际训练标签_吨"]
        series.setdefault(c, {})[y] = float(v) / 1e6 if v else None

FORECAST = {"加拿大": 34.761, "美国": 54.301, "澳大利亚": 36.225}
PUBLISHED = {"加拿大": 40.562, "美国": 54.137, "澳大利亚": 35.985}
YEARS = list(range(1990, 2026))
CATS = [str(y) if (y % 5 == 0 or y == 2025) else "" for y in YEARS]

prs = Presentation(SRC)

s4 = prs.slides[3]
s9 = prs.slides[8]
s10 = prs.slides[9]
s17 = prs.slides[16]
s18 = prs.slides[17]
s19 = prs.slides[18]
s3 = prs.slides[2]
s16 = prs.slides[15]

# 国家配色沿用价格曲线那套
price_chart = [sh for sh in s10.shapes if sh.has_chart][0].chart
CMAP = {}
for s in price_chart.series:
    try:
        CMAP[s.name] = s.format.line.color.rgb
    except Exception:
        pass
for name, fallback in (("美国", GOLD), ("加拿大", TEAL), ("澳大利亚", "3E6B7A")):
    CMAP.setdefault(name, rgb(fallback))

# =============================== 第 4 页 ===============================
for sid in (12, 13, 14, 15):
    find(s4, sid)._element.getparent().remove(find(s4, sid)._element)

find(s4, 9).text_frame.paragraphs[0].runs[0].text = "研究加拿大、美国和澳大利亚的小麦供给与出口价格"

para(textbox(s4, 4.78, 2.65, 3.85, 0.70).text_frame,
     [("t = 2025/26", 28.5, TEAL, True, YAHEI)], first=True)
para(textbox(s4, 4.78, 3.51, 3.85, 0.40).text_frame,
     [("预测目标年：只用 t 年以前的数据", 15, GREY, False, YAHEI)], first=True)

# =============================== 第 9 页：换曲线 ===============================
old_chart = find(s9, 9)
old_chart._element.getparent().remove(old_chart._element)
for shp in list(s9.shapes):
    if shp.has_text_frame and shp.text_frame.text.startswith("模型只用 2024 年及以前"):
        shp._element.getparent().remove(shp._element)

cd = CategoryChartData()
cd.categories = CATS
for name in ("加拿大", "美国", "澳大利亚"):
    hist = [series[name].get(y) for y in YEARS]
    hist[-1] = None                                    # 2025 留空
    cd.add_series(name, hist)                          # 0-2 历史
for name in ("加拿大", "美国", "澳大利亚"):
    fc = [None] * len(YEARS)
    fc[-2] = series[name].get(2024)
    fc[-1] = FORECAST[name]
    cd.add_series(f"{name}·预测", fc)                  # 3-5 预测段
for name in ("加拿大", "美国", "澳大利亚"):
    pub = [None] * len(YEARS)
    pub[-1] = PUBLISHED[name]
    cd.add_series(f"{name}·公布", pub)                 # 6-8 公布点

gf = s9.shapes.add_chart(XL_CHART_TYPE.LINE, Inches(6.45), Inches(1.92), Inches(6.16), Inches(3.42), cd)
ch = gf.chart
ch.has_title = False
ch.has_legend = True
ch.legend.position = XL_LEGEND_POSITION.TOP
ch.legend.include_in_layout = False
ch.legend.font.size = Pt(10)
ch.legend.font.name = YAHEI

for idx, s in enumerate(ch.series):
    name = s.name
    if "·预测" in name:
        base = name.split("·")[0]
        s.format.line.color.rgb = CMAP[base]
        s.format.line.width = Pt(1.75)
        s.format.line.dash_style = MSO_LINE_DASH_STYLE.DASH
        s.smooth = False
    elif "·公布" in name:
        base = name.split("·")[0]
        s.format.line.fill.background()
        s.marker.style = XL_MARKER_STYLE.DIAMOND
        s.marker.size = 8
        s.marker.format.fill.solid()
        s.marker.format.fill.fore_color.rgb = rgb(DARK)
        s.marker.format.line.color.rgb = rgb(WHITE)
    else:
        s.format.line.color.rgb = CMAP[name]
        s.format.line.width = Pt(1.9)
        s.smooth = False

# 只让三条历史曲线进图例
legend_el = ch._chartSpace.find(".//" + qn('c:legend'))
pos = legend_el.find(qn('c:legendPos'))
for i in reversed(range(3, 9)):
    entry = legend_el.makeelement(qn('c:legendEntry'), {})
    idx_el = legend_el.makeelement(qn('c:idx'), {'val': str(i)})
    del_el = legend_el.makeelement(qn('c:delete'), {'val': '1'})
    entry.append(idx_el)
    entry.append(del_el)
    pos.addnext(entry)

va = ch.value_axis
va.maximum_scale = 65
va.minimum_scale = 0
va.has_major_gridlines = True
va.format.line.color.rgb = rgb(AXIS)
va.format.line.width = Pt(0.75)
va.has_title = False
va.tick_labels.font.size = Pt(10)
va.tick_labels.font.name = YAHEI
va.tick_labels.font.color.rgb = rgb(GREY)
ca = ch.category_axis
ca.format.line.color.rgb = rgb(AXIS)
ca.format.line.width = Pt(0.75)
ca.tick_labels.font.size = Pt(9.5)
ca.tick_labels.font.name = YAHEI
ca.tick_labels.font.color.rgb = rgb(GREY)
ca.has_major_gridlines = False
ca.major_tick_mark = XL_TICK_MARK.NONE

para(textbox(s9, 6.45, 5.40, 6.16, 0.40).text_frame,
     [("实线 1990–2024 历史产量；虚线 2025/26 模型预测；◆ USDA 公布值。纵轴单位 Mt。",
       10, GREY, False, YAHEI)], first=True)

# 旧口径里写的是“两根柱子”，改成曲线说法
for shp in s9.shapes:
    if shp.has_text_frame and "两根柱子" in shp.text_frame.text:
        p0 = shp.text_frame.paragraphs[0]
        p0.runs[0].text = ("表格最右列对应图中预测点与 ◆ 的差距；每国比较 9 个单源基准与 30 个多源配置。")
        for extra in list(p0.runs)[1:]:
            extra._r.getparent().remove(extra._r)

# =============================== 新增“评估系统”页 ===============================
s_eval = duplicate_slide(prs, s10)
strip(s_eval, {10, 11, 12, 13, 14, 15, 16, 17})   # 保留页眉页脚，去掉旧图
para(find(s_eval, 13).text_frame, [("评估系统：产量与价格怎么合成供给风险", 28.5, DARK, True, YAHEI)], first=True)

steps = [
    ("01", "产量预测", "三国 t 年产量\n相对误差 14.30 / 0.30 / 0.67%"),
    ("02", "缺口概率", "P(产量 < 五年均值)\n用回测 MAE 当 σ 折算"),
    ("03", "价格情景", "12 个月单价\n名义区间 ±1.96·s·√步"),
    ("04", "风险分级", "缺口 × 价格上行\n→ 高 / 中 / 低"),
]
for i, (num, name, desc) in enumerate(steps):
    x = 0.73 + i * 3.05
    rect(s_eval, x, 1.90, 2.78, 1.02, LIGHT, MSO_SHAPE.ROUNDED_RECTANGLE, 0.10)
    para(textbox(s_eval, x + 0.16, 1.98, 0.5, 0.24).text_frame,
         [(num, 10, TEAL, True, YAHEI)], first=True)
    para(textbox(s_eval, x + 0.16, 2.18, 2.46, 0.28).text_frame,
         [(name, 13, DARK, True, YAHEI)], first=True)
    tf = textbox(s_eval, x + 0.16, 2.48, 2.46, 0.40).text_frame
    first = True
    for line in desc.split("\n"):
        para(tf, [(line, 9.5, BODY, False, YAHEI)], first=first)
        first = False
    if i < 3:
        para(textbox(s_eval, x + 2.80, 2.28, 0.24, 0.30).text_frame,
             [("›", 20, TEAL, True, YAHEI)], first=True)

# 2x2 矩阵
mx, my, cw, chh = 1.55, 3.72, 2.55, 0.98
para(textbox(s_eval, 0.73, 3.22, 4.6, 0.26).text_frame,
     [("风险分级矩阵", 11, TEAL, True, YAHEI)], first=True)
para(textbox(s_eval, mx, 3.46, cw * 2, 0.22).text_frame,
     [("供给：紧  ←————→  松", 9, GREY, False, YAHEI)], first=True)
para(textbox(s_eval, 0.76, my + 0.04, 0.74, 0.24).text_frame,
     [("价格 高", 9, GREY, False, YAHEI)], first=True)
para(textbox(s_eval, 0.76, my + chh + 0.10, 0.74, 0.24).text_frame,
     [("价格 低", 9, GREY, False, YAHEI)], first=True)

cells = [
    (mx, my, "高风险", "量紧 + 价高", GOLD, WHITE),
    (mx + cw + 0.06, my, "中风险", "量松 + 价高", LINE, DARK),
    (mx, my + chh + 0.06, "中风险", "量紧 + 价低", LINE, DARK),
    (mx + cw + 0.06, my + chh + 0.06, "低风险", "量松 + 价低", LIGHT, GREY),
]
for x, y, title, sub, fill, color in cells:
    rect(s_eval, x, y, cw, chh, fill, MSO_SHAPE.ROUNDED_RECTANGLE, 0.08)
    para(textbox(s_eval, x + 0.14, y + 0.16, cw - 0.2, 0.30).text_frame,
         [(title, 13, color, True, YAHEI)], first=True)
    para(textbox(s_eval, x + 0.14, y + 0.52, cw - 0.2, 0.26).text_frame,
         [(sub, 9.5, color, False, YAHEI)], first=True)

para(textbox(s_eval, 7.35, 3.16, 5.26, 0.26).text_frame,
     [("两条线怎么合", 11, TEAL, True, YAHEI)], first=True)
tf_r = textbox(s_eval, 7.35, 3.50, 5.26, 2.0).text_frame
para(tf_r, [("产量给“量的不确定性”：用各国回测 MAE 当标准差，把点预测变成缺口概率。", 10.5, BODY, False, YAHEI)],
     first=True)
para(tf_r, [("价格给“价的不确定性”：用回测残差标准差 × √步，得到 12 个月的成本区间。", 10.5, BODY, False, YAHEI)],
     space_before=10)
para(tf_r, [("两者落到同一张矩阵：缺口概率高 + 价格上行高 → 高风险；据此给进口与储备建议。", 10.5, BODY, False, YAHEI)],
     space_before=10)
tf_r2 = textbox(s_eval, 7.35, 5.30, 5.26, 0.26).text_frame
para(tf_r2, [("阈值目前是定性设定，结题阶段用独立样本标定。", 9.5, GREY, False, YAHEI)], first=True)

rect(s_eval, 0.73, 6.02, 11.88, 0.50, LIGHT)
para(textbox(s_eval, 0.92, 6.06, 11.5, 0.42).text_frame,
     [("两条线共用同一套误差口径：产量按年、价格按月，都先回测再外推，所以风险指标能追到具体误差。",
       11.5, DARK, True, YAHEI)], first=True)

s_eval.notes_slide.notes_text_frame.text = (
    "这一页回答“我们做的到底是什么评估系统”。产量模型给三国 t 年产量的点预测和相对误差，"
    "把回测 MAE 当标准差，就能算出产量低于五年均值的概率；价格模型给 12 个月单价和名义区间。"
    "两者放进同一张 2×2 矩阵：量紧且价高是最需要预警的情形。阈值现在是定性设定，"
    "结题阶段用独立样本把分界点标出来。")

# =============================== 计划页改时间轴 ===============================
strip(s19, {2, 3, 4, 5, 6, 7, 8, 12})            # 这页 id 布局与前面几页不同
para(find(s19, 4).text_frame, [("未来计划与结题安排", 28.5, DARK, True, YAHEI)], first=True)

X0, X1 = 3.35, 9.60
DAY0, DAY1 = 2, 14
def dx(day):
    return X0 + (day - DAY0) * (X1 - X0) / (DAY1 - DAY0)

# 轴
para(textbox(s19, X0, 1.78, X1 - X0, 0.24).text_frame,
     [("12 月 2 日", 9, GREY, False, YAHEI)], first=True)
para(textbox(s19, X1 - 1.05, 1.78, 1.15, 0.24).text_frame,
     [("12 月 14 日", 9, GREY, False, YAHEI)], first=True, align=PP_ALIGN.RIGHT)
ax = s19.shapes.add_connector(1, Inches(X0), Inches(2.12), Inches(X1), Inches(2.12))
ax.line.color.rgb = rgb(LINE)
ax.line.width = Pt(1)

rows = [
    ("误差分析补全", "12/2–12/6", 2, 6, "误差分析章节、检验记录", TEAL),
    ("统一选型与独立验证", "12/7–12/10", 7, 10, "供给风险指标、情景对照图", TEAL),
    ("程序与说明书定稿", "12/11–12/13", 11, 13, "发布包、说明书、答辩稿", TEAL),
    ("结题答辩", "12/14", 14, 14, "结题报告、演示视频", GOLD),
]
y = 2.42
for name, span, d0, d1, deliver, color in rows:
    para(textbox(s19, 0.73, y + 0.04, 2.10, 0.26).text_frame,
         [(name, 11.5, DARK, True, YAHEI)], first=True)
    para(textbox(s19, 0.73, y + 0.30, 2.10, 0.24).text_frame,
         [(span, 9.5, GREY, False, YAHEI)], first=True)
    left = dx(d0)
    width = max(dx(d1) - dx(d0), 0.28)
    rect(s19, left, y, width, 0.34, color, MSO_SHAPE.ROUNDED_RECTANGLE, 0.25)
    para(textbox(s19, 10.05, y + 0.05, 2.58, 0.26).text_frame,
         [(deliver, 10.5, BODY, False, YAHEI)], first=True)
    y += 0.72

para(textbox(s19, 0.73, 5.30, 11.88, 0.26).text_frame,
     [("已完成（截至 12 月 1 日）：数据整理、产量与价格模型、软件原型与中期算例。", 10.5, GREY, False, YAHEI)],
     first=True)

rect(s19, 0.73, 5.78, 11.88, 0.56, LIGHT)
para(textbox(s19, 0.92, 5.82, 11.5, 0.46).text_frame,
     [("结题答辩 2026 年 12 月 14 日（周一）　目标：能复算、能解释误差、能出报告。", 12.5, DARK, True, YAHEI)],
     first=True)
para(textbox(s19, 0.73, 6.48, 11.88, 0.30).text_frame,
     [("风险：加拿大异常年与事后选型偏差若未解决，14.30% 的误差会成为答辩追问点；"
       "11–13 日留出机动时间专门补这一块。", 10, GREY, False, YAHEI)], first=True)

s19.notes_slide.notes_text_frame.text = (
    "时间轴按结题答辩 2026-12-14（周一）倒排：2–6 日补误差分析，7–10 日统一选型并做独立验证，"
    "11–13 日定稿程序、说明书和答辩稿并试讲，14 日答辩。最大风险是加拿大异常年与美澳的事后选型，"
    "所以 11–13 日专门留机动时间。")

# =============================== 结构调整 ===============================
move_slide(prs, s_eval, 10)      # 放在第 10 页之后
delete_slide(prs, s18)           # 删“误差理论应用进展”

for slide in prs.slides:
    for shp in slide.shapes:
        if not shp.has_text_frame:
            continue
        t = shp.text_frame.text.strip()
        if t == "实践难点及预期结果":
            shp.text_frame.paragraphs[0].runs[0].text = "实践难点与未来计划"
        elif t == "偏差分析、误差理论检验与结题计划":
            shp.text_frame.paragraphs[0].runs[0].text = "难点复盘、评估口径与结题安排"
        elif t == "CHALLENGES AND EXPECTED RESULTS":
            shp.text_frame.paragraphs[0].runs[0].text = "CHALLENGES AND NEXT STEPS"

for i, slide in enumerate(prs.slides, start=1):
    for shp in slide.shapes:
        if not shp.has_text_frame:
            continue
        t = shp.text_frame.text.strip()
        if shp.top and shp.top > Inches(6.9) and t.isdigit() and len(t) == 2:
            shp.text_frame.paragraphs[0].runs[0].text = f"{i:02d}"

prs.save(DST)
print("saved", DST, len(prs.slides))
