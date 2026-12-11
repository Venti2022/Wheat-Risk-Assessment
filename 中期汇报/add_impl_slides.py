# -*- coding: utf-8 -*-
"""v3 -> v4：补两页“程序实现/预测怎么算”，并把界面部分压掉一页。

- 第 6 页（原“代码编写与预测流程”）换成“程序实现：技术栈与模块结构”
- 新增第 7 页“预测功能：两条计算链路”
- 删掉原“账户登录与本地数据隔离”一页，要点并入第 14 页操作流程
- 全篇页码重排
"""
import copy
import sys
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn
from pptx.opc.constants import RELATIONSHIP_TYPE as RT

SRC = r"D:\大学~~~\误差分析\大作业汇报\中期汇报\中期答辩_三国小麦产量与出口单价预测-v3.pptx"
DST = r"D:\大学~~~\误差分析\大作业汇报\中期汇报\中期答辩_三国小麦产量与出口单价预测-v4.pptx"

TEAL = "107681"
DARK = "14343F"
BODY = "24343D"
GREY = "677780"
LIGHT = "EDF3F6"
WHITE = "FFFFFF"
YAHEI = "Microsoft YaHei"
MONO = "Consolas"

CHROME_IDS = {23, 2, 3, 4, 5, 6, 7, 8}   # 顶栏、页眉、校徽、标题、短线、分隔线、页脚、页码


def rgb(hexstr):
    return RGBColor.from_string(hexstr)


def duplicate_slide(prs, src):
    """复制一页（含图片关系），返回新 slide。"""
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


def strip_to_chrome(slide):
    for shp in list(slide.shapes):
        if shp.shape_id not in CHROME_IDS:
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


def find(slide, sid):
    for shp in slide.shapes:
        if shp.shape_id == sid:
            return shp
    raise KeyError(sid)


def textbox(slide, x, y, w, h, *, wrap=True):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = wrap
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.paragraphs[0].text = ""
    return box


def para(tf, runs, *, first=False, space_before=0, line=None, align=None):
    """runs: [(text, size, color, bold, font)]"""
    p = tf.paragraphs[0] if first else tf.add_paragraph()
    if first:
        p.text = ""
    if space_before:
        p.space_before = Pt(space_before)
    if line:
        p.line_spacing = line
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


def card(slide, x, y, w, h, fill=LIGHT):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = rgb(fill)
    shp.line.fill.background()
    shp.shadow.inherit = False
    shp.adjustments[0] = 0.06
    return shp


def header_bar(slide, x, y, w, h, text):
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    bar.fill.solid()
    bar.fill.fore_color.rgb = rgb(TEAL)
    bar.line.fill.background()
    bar.shadow.inherit = False
    tf = bar.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.16)
    tf.margin_right = Inches(0.1)
    tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = 3  # middle
    para(tf, [(text, 14, WHITE, True, YAHEI)], first=True)
    return bar


prs = Presentation(SRC)

old_code = prs.slides[5]
slide_a = duplicate_slide(prs, old_code)
slide_b = duplicate_slide(prs, old_code)
strip_to_chrome(slide_a)
strip_to_chrome(slide_b)

# ============================ 第 6 页：程序实现 ============================
para(find(slide_a, 4).text_frame, [("程序实现：技术栈与模块结构", 28.5, DARK, True, YAHEI)], first=True)

cards = [
    ("语言与界面", "Python 3.12 · PySide6", "Qt 6 桌面程序，图表与控件全部自绘"),
    ("数据与账户", "SQLite + CSV", "6 张表，账户与记录按 user_id 隔离"),
    ("算法实现", "纯 Python 数值计算", "最小二乘、岭回归、高斯消元自己写"),
    ("交付方式", "PyInstaller onedir", "打包为 exe，双击即用，离线运行"),
]
for i, (label, big, sub) in enumerate(cards):
    x = 0.73 + i * 3.01
    card(slide_a, x, 1.92, 2.86, 1.12)
    para(textbox(slide_a, x + 0.16, 1.98, 2.54, 0.24).text_frame,
         [(label, 10.5, TEAL, True, YAHEI)], first=True)
    para(textbox(slide_a, x + 0.16, 2.24, 2.54, 0.32).text_frame,
         [(big, 15.5, DARK, True, YAHEI)], first=True)
    para(textbox(slide_a, x + 0.16, 2.62, 2.54, 0.36).text_frame,
         [(sub, 10, BODY, False, YAHEI)], first=True)

# 左卡：代码结构
card(slide_a, 0.73, 3.26, 6.45, 2.55)
para(textbox(slide_a, 0.90, 3.36, 6.1, 0.30).text_frame,
     [("代码结构", 12.5, TEAL, True, YAHEI),
      ("　31 个 Python 文件 · 约 5.9k 行", 11, GREY, False, YAHEI)], first=True)
modules = [
    ("run.py", "入口：建库 → 登录 → 主窗口"),
    ("app/config.py", "路径、版本、数据目录解析"),
    ("app/core/", "db / auth / store / models / report"),
    ("app/ui/", "theme / widgets / pages（六个页面）"),
    ("tools/", "建库、自检、截图脚本"),
    ("app/data/", "内置示例数据与模型汇总"),
]
y = 3.76
for name, desc in modules:
    para(textbox(slide_a, 0.92, y, 2.2, 0.26).text_frame,
         [(name, 11.5, DARK, True, MONO)], first=True)
    para(textbox(slide_a, 3.20, y, 3.85, 0.26).text_frame,
         [(desc, 11.5, BODY, False, YAHEI)], first=True)
    y += 0.30

# 右卡：数据流
card(slide_a, 7.35, 3.26, 5.28, 2.55)
para(textbox(slide_a, 7.52, 3.36, 4.9, 0.30).text_frame,
     [("一次预测的数据流", 12.5, TEAL, True, YAHEI)], first=True)
flow = [
    ("01", "导入 CSV，列名容错（年份 / 产量 等别名）"),
    ("02", "校验：产量不足 8 年直接报错"),
    ("03", "数据存用户目录，SQLite 只记元信息"),
    ("04", "现场拟合 7 个候选模型并逐年回测"),
    ("05", "表格 + 折线图，一键导出 PDF"),
]
y = 3.78
for num, text in flow:
    para(textbox(slide_a, 7.52, y, 0.42, 0.28).text_frame,
         [(num, 11, TEAL, True, YAHEI)], first=True)
    para(textbox(slide_a, 7.92, y - 0.01, 4.55, 0.30).text_frame,
         [(text, 11.5, BODY, False, YAHEI)], first=True)
    y += 0.38

bar = card(slide_a, 0.73, 5.98, 11.88, 0.62)
para(textbox(slide_a, 0.92, 6.02, 11.5, 0.54).text_frame,
     [("同一个 evaluate() 既出预测值、也出回测误差，界面、图表与 PDF 报告用的是同一份结果。",
       13.5, DARK, True, YAHEI)], first=True)

slide_a.notes_slide.notes_text_frame.text = (
    "程序用 Python 3.12 + PySide6（Qt 6）写桌面界面，SQLite 存账户与记录，图表用 QPainter 自绘，"
    "所有数值计算是纯 Python 实现，不依赖 numpy / pandas / sklearn；交付用 PyInstaller --onedir 打成 exe，"
    "解压即用、无需联网。运行时数据目录由 datadir.txt 指向，可放到任意可写位置。")

# ============================ 第 7 页：预测怎么算 ============================
para(find(slide_b, 4).text_frame, [("预测功能：两条计算链路", 28.5, DARK, True, YAHEI)], first=True)

header_bar(slide_b, 0.73, 1.92, 5.85, 0.42, "年度产量　7 个候选模型")
header_bar(slide_b, 6.95, 1.92, 5.66, 0.42, "月度出口单价　共用斜率回归")

prod_steps = [
    ("01", "读入", "每国一个年表：年份、产量_吨，其余数值列自动当特征"),
    ("02", "定目标年", "末行有产量就预测下一年，否则直接预测该行"),
    ("03", "拟合", "6 个趋势/均值模型 + 岭回归（λ=10），逐个现场拟合"),
    ("04", "回测", "2016 年起逐年只用当年以前的数据重拟合，记 MAE"),
    ("05", "推荐", "MAE 最小者胜出；可改用任一模型，预测段画虚线"),
]
price_steps = [
    ("01", "读入", "长表：月份、国家、出口单价、HRW 基准价"),
    ("02", "摊平", "一条样本 = 本月单价 ← 上月单价 + 上月 HRW"),
    ("03", "拟合", "k = 国家数 + 2 的正规方程，高斯消元；共用 β、各国 α"),
    ("04", "回测", "最近 33 个月逐月重拟合，得 MAE、RMSE、平均误差"),
    ("05", "递推", "P̂ = α + 0.8376·P₋₁ + 0.1046·W₋₁，区间 1.96·s·√步"),
]
for x0, steps in ((0.73, prod_steps), (6.95, price_steps)):
    y = 2.46
    for num, name, desc in steps:
        para(textbox(slide_b, x0, y, 0.42, 0.28).text_frame,
             [(num, 11, TEAL, True, YAHEI)], first=True)
        para(textbox(slide_b, x0 + 0.44, y - 0.02, 5.40, 0.58).text_frame,
             [(name.ljust(4, "　") + "　", 11.5, DARK, True, YAHEI),
              (desc, 11.5, BODY, False, YAHEI)], first=True)
        y += 0.60

code = textbox(slide_b, 0.73, 5.60, 11.88, 0.92)
code.fill.solid()
code.fill.fore_color.rgb = rgb(LIGHT)
code.line.fill.background()
tf = code.text_frame
tf.margin_left = Inches(0.16)
tf.margin_top = Inches(0.08)
para(tf, [("for t in range(start, len(months)):", 11.5, DARK, False, MONO),
          ("                  # 逐个预测时点", 11.5, GREY, False, MONO)], first=True)
para(tf, [("    train = _price_rows(months, upto=t)", 11.5, DARK, False, MONO),
          ("      # 只用该月之前", 11.5, GREY, False, MONO)])
para(tf, [("    pred = model[\"intercepts\"][c] + model[\"beta1\"] * prev_price + model[\"beta2\"] * prev_hrw",
           11.5, DARK, False, MONO)])

para(textbox(slide_b, 0.73, 6.62, 11.88, 0.26).text_frame,
     [("拟合全部在导入时现场完成，没有预存参数；产量不足 8 年、价格不足 12 个国家—月观测时给出提示，不出结果。",
       10.5, GREY, False, YAHEI)], first=True)

slide_b.notes_slide.notes_text_frame.text = (
    "上方代码来自 app/core/models.py 的 evaluate_price：回测时用 upto=t 截断样本，保证只用该月之前的数据。"
    "产量侧 evaluate() 同理：先定目标年，再对 7 个候选模型各做一次全流程拟合与回测，最后按 MAE 推荐。"
    "岭回归先对特征做标准化，解 (XᵀX+λI)β=Xᵀy，λ=10；价格模型 k=国家数+2 维正规方程加 1e-8 阻尼后高斯消元。")

# ============================ 位置调整与删页 ============================
move_slide(prs, slide_a, 5)
move_slide(prs, slide_b, 6)
delete_slide(prs, old_code)

for slide in list(prs.slides):
    if any(shp.has_text_frame and shp.text_frame.text.strip() == "账户登录与本地数据隔离"
           for shp in slide.shapes):
        delete_slide(prs, slide)
        break

# 操作流程第 01 条补上账户隔离
for slide in prs.slides:
    for shp in slide.shapes:
        if shp.has_text_frame and shp.text_frame.text.startswith("登录后进入总览"):
            p = shp.text_frame.paragraphs[0]
            p.runs[0].text = "注册或登录后进入总览；账户与数据按用户隔离。"

# 目录第一部分的副标题补上“程序实现”
for slide in prs.slides:
    for shp in slide.shapes:
        if shp.has_text_frame and shp.text_frame.text.strip() == "数据口径、回归实现、产量核验与价格回测":
            p = shp.text_frame.paragraphs[0]
            p.runs[0].text = "数据口径、程序实现、产量核验与价格回测"

# ============================ 页码重排 ============================
for i, slide in enumerate(prs.slides, start=1):
    for shp in slide.shapes:
        if not shp.has_text_frame:
            continue
        txt = shp.text_frame.text.strip()
        if shp.top and shp.top > Inches(6.9) and txt.isdigit() and len(txt) == 2:
            p = shp.text_frame.paragraphs[0]
            p.runs[0].text = f"{i:02d}"

prs.save(DST)
print("saved", DST, "slides:", len(prs.slides))
