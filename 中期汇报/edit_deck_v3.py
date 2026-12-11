# -*- coding: utf-8 -*-
"""在 v2 中期答辩稿上做三处定向修改：
   第 5 页  说明“可用截止 t-1 / t-2”的含义与原因
   第 9 页  讲清“模型预测 vs USDA 公布值”的口径，表格补预测值列、加来源
   第 21 页 按结题时间 2026-12-14（周一）重排后续计划
   顺带把封面/尾页月份改到 12 月
输出 v3，不覆盖 v2。
"""
import copy
import sys
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.oxml.ns import qn
from pptx.table import _Cell

SRC = r"D:\大学~~~\误差分析\大作业汇报\中期汇报\中期答辩_三国小麦产量与出口单价预测-v2.pptx"
DST = r"D:\大学~~~\误差分析\大作业汇报\中期汇报\中期答辩_三国小麦产量与出口单价预测-v3.pptx"

DARK = RGBColor(0x14, 0x34, 0x3F)
GREY = RGBColor(0x67, 0x77, 0x80)
BODY = RGBColor(0x24, 0x34, 0x3D)
FONT = "Microsoft YaHei"


def shape_by_id(slide, sid):
    for sh in slide.shapes:
        if sh.shape_id == sid:
            return sh
    raise KeyError(sid)


def set_par_text(par, text, size=None, color=None, bold=None):
    """保留首个 run 的字体，替换文字（必要时调字号/颜色）。"""
    runs = par.runs
    if not runs:
        r = par.add_run()
        r.text = text
        runs = [r]
    runs[0].text = text
    for r in runs[1:]:
        r._r.getparent().remove(r._r)
    r = par.runs[0]
    r.font.name = FONT
    if size is not None:
        r.font.size = Pt(size)
    if color is not None:
        r.font.color.rgb = color
    if bold is not None:
        r.font.bold = bold
    return r


def set_cell(cell, text, size=None, color=None, bold=None):
    par = cell.text_frame.paragraphs[0]
    set_par_text(par, text, size=size, color=color, bold=bold)
    # 清掉多余段落
    for p in cell.text_frame.paragraphs[1:]:
        p._p.getparent().remove(p._p)


def add_textbox(slide, left, top, width, height, text, size, color, bold=False,
                anchor_top=True):
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    par = tf.paragraphs[0]
    par.alignment = 1  # left
    r = par.add_run()
    r.text = text
    r.font.name = FONT
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = color
    return box


prs = Presentation(SRC)

# ---------------- 封面 / 尾页月份 ----------------
s1 = prs.slides[0]
set_par_text(shape_by_id(s1, 9).text_frame.paragraphs[0], "2026 年 12 月")
s22 = prs.slides[21]
set_par_text(shape_by_id(s22, 8).text_frame.paragraphs[0],
             "潘睿章  ·  北京工业大学  ·  2026 年 12 月")

# ---------------- 第 5 页：可用截止 ----------------
s5 = prs.slides[4]
tbl5 = shape_by_id(s5, 9).table
set_cell(tbl5.cell(0, 3), "最新可用年", size=15.75, color=RGBColor(0xFF, 0xFF, 0xFF), bold=True)
for ri in range(1, 7):
    old = tbl5.cell(ri, 3).text.strip()          # t−1 / t−2
    set_cell(tbl5.cell(ri, 3), old + " 年", size=15.75, color=BODY, bold=False)

set_par_text(shape_by_id(s5, 11).text_frame.paragraphs[0],
             "规则　预测 t 年时只用 t 年之前已知的数据；USDA 等可用到 t−1 年，FAOSTAT 与 WDI 只能到 t−2 年。",
             size=15.0, color=DARK, bold=True)
set_par_text(shape_by_id(s5, 12).text_frame.paragraphs[0],
             "t 为预测目标年，本页 t = 2025/26。FAOSTAT 与 WDI 的年度数据发布更晚一年，故只到 t−2 年；样本 1986–2024 年，公布值仅用于核验。",
             size=11.0, color=GREY, bold=False)

# ---------------- 第 9 页：预测 vs 公布 ----------------
s9 = prs.slides[8]
set_par_text(shape_by_id(s9, 13).text_frame.paragraphs[0],
             "2025/26 产量：模型预测与 USDA 公布值", size=28.5, color=DARK, bold=True)
set_par_text(shape_by_id(s9, 18).text_frame.paragraphs[0],
             "预测值与 USDA 公布值（Mt）", size=18.0, color=RGBColor(0x10, 0x76, 0x81), bold=True)

chart = shape_by_id(s9, 9)
chart.left, chart.top = Inches(0.73), Inches(2.30)
chart.width, chart.height = Inches(7.18), Inches(3.25)

add_textbox(s9, 0.73, 5.62, 7.18, 0.70,
            "模型只用 2024 年及以前的数据预测该市场年；USDA 于 2026 年 11 月公布 2025/26 产量，两值之差即一年期外推误差。",
            11.5, BODY)

# 表格：国家 | 预测 | 核验 | 相对误差（复制“核验”列并改宽度）
gf = shape_by_id(s9, 19)
tbl9 = gf.table
tbl_el = tbl9._tbl
grid = tbl_el.find(qn('a:tblGrid'))
cols = grid.findall(qn('a:gridCol'))
new_w = [1.05, 1.10, 1.10, 1.11]
# 先在索引 1 处插入一列
grid.insert(1, copy.deepcopy(cols[1]))
for gc, w in zip(grid.findall(qn('a:gridCol')), new_w):
    gc.set('w', str(int(w * 914400)))
for tr in tbl_el.findall(qn('a:tr')):
    tcs = tr.findall(qn('a:tc'))
    new_tc = copy.deepcopy(tcs[1])
    tr.insert(1, new_tc)

for ri in range(4):
    # 复制列后：0=国家 1=克隆(核验样式) 2=原核验 3=误差
    cell = tbl9.cell(ri, 1)
    if ri == 0:
        set_cell(cell, "预测值", size=13.0, color=RGBColor(0xFF, 0xFF, 0xFF), bold=True)
        set_cell(tbl9.cell(ri, 2), "核验值", size=13.0, color=RGBColor(0xFF, 0xFF, 0xFF), bold=True)
        set_cell(tbl9.cell(ri, 3), "相对误差", size=13.0, color=RGBColor(0xFF, 0xFF, 0xFF), bold=True)
        set_cell(tbl9.cell(ri, 0), "国家", size=13.0, color=RGBColor(0xFF, 0xFF, 0xFF), bold=True)
    else:
        fill = tbl9.cell(ri, 2).fill.fore_color.rgb
        pred = {1: "34.761", 2: "54.301", 3: "36.225"}[ri]
        set_cell(cell, pred, size=12.5, color=BODY, bold=False)
        cell.fill.solid()
        cell.fill.fore_color.rgb = fill
        set_cell(tbl9.cell(ri, 3), tbl9.cell(ri, 3).text, size=12.5, color=BODY, bold=False)
        tbl9.cell(ri, 3).fill.solid()
        tbl9.cell(ri, 3).fill.fore_color.rgb = fill

gf.left, gf.top = Inches(8.24), Inches(2.36)
gf.width = Inches(4.36)
for r in tbl9.rows:
    r.height = Inches(0.50)
gf.height = Inches(2.00)

shape_by_id(s9, 20).top = Inches(4.58)
shape_by_id(s9, 21).top = Inches(4.98)
set_par_text(shape_by_id(s9, 21).text_frame.paragraphs[0],
             "实际产量较近五年均值 32.42 Mt 明显上升，趋势模型跟不上这类跳变。",
             size=13.0, color=BODY, bold=False)

bar = shape_by_id(s9, 22)
bar.top, bar.height = Inches(6.18), Inches(0.52)
txt = shape_by_id(s9, 23)
txt.top, txt.height = Inches(6.21), Inches(0.46)
set_par_text(txt.text_frame.paragraphs[0],
             "美、澳为事后选型，误差 < 1%；加拿大按历史 MAE 选型，14.30%，超出 5% 目标。",
             size=12.5, color=DARK, bold=True)

add_textbox(s9, 0.73, 6.79, 11.88, 0.19,
            "核验值：USDA FAS《Grain: World Markets and Trade》2026 年 11 月版第 18 页；预测值：项目 model_summary.json（production.adopted）。",
            9.0, GREY)

# ---------------- 第 21 页：后续计划 ----------------
s21 = prs.slides[20]
gf21 = shape_by_id(s21, 9)
tbl21 = gf21.table
tbl_el = tbl21._tbl
trs = tbl_el.findall(qn('a:tr'))
trs[-1].addnext(copy.deepcopy(trs[-1]))          # 追加一行

plan = [
    ("当前进度", "数据、产量与价格模型及软件原型均已完成", "可运行程序与中期算例"),
    ("12 月 2–6 日", "补粗大误差与显著性检验、不确定度评定", "误差分析章节与检验记录"),
    ("12 月 7–10 日", "统一产量选型与独立验证，完成误差合成", "供给风险指标与情景对照图"),
    ("12 月 11–13 日", "定稿程序与说明书，整理答辩材料并试讲", "发布包、说明书、答辩稿"),
    ("12 月 14 日", "结题答辩", "结题报告与演示视频"),
]
for ri, row in enumerate(plan, start=1):
    for ci, val in enumerate(row):
        set_cell(tbl21.cell(ri, ci), val, size=15.0, color=BODY, bold=False)

tbl21.rows[0].height = Inches(0.60)
for ri in range(1, 6):
    tbl21.rows[ri].height = Inches(0.60)
for ci in range(3):                      # 新行底色跟随条纹
    tbl21.cell(5, ci).fill.solid()
    tbl21.cell(5, ci).fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

gf21.height = Inches(3.60)

set_par_text(shape_by_id(s21, 11).text_frame.paragraphs[0],
             "结题答辩 2026 年 12 月 14 日（周一）　目标：能复算、能解释误差、能出报告。",
             size=15.0, color=DARK, bold=True)

# ---------------- 第 11 页：避免“当月”随答辩月份过期 ----------------
s11 = prs.slides[10]
for sh in s11.shapes:
    if sh.has_text_frame and "当月预测" in sh.text_frame.text:
        set_par_text(sh.text_frame.paragraphs[0],
                     "2026 年 11 月为最近一个月的预测。12 月起设 HRW 基准价为 317 美元/吨。",
                     size=15.75, color=DARK, bold=True)

# ---------------- 备注 ----------------
s5.notes_slide.notes_text_frame.text = (
    "第 5 页讲数据口径：预测 2025/26 时，USDA PSD、NASA、NOAA 与 Pink Sheet 最新只到 2024 年（t−1），"
    "FAOSTAT 与 WDI 最新只到 2023 年（t−2），因为这两类年度数据发布更晚。这样回测时不会用到 t 年才知道的信息。"
    "来源见《所用到数据/数据说明.md》。")
s9.notes_slide.notes_text_frame.text = (
    "核验值来自 USDA FAS《Grain: World Markets and Trade》2026 年 11 月版第 18 页（项目《USDA_2025市场年产量.csv》）；"
    "预测值来自研究阶段选定的模型（model_summary.json 的 production.adopted），不是软件界面用账户数据现场复算的结果。"
    "模型只用 t−1 数据，因此这是严格的一年期外推比较。加拿大 5.80 Mt 的低估对应 14.30% 相对误差。")
s21.notes_slide.notes_text_frame.text = (
    "结题答辩 2026 年 12 月 14 日（周一），距中期约两周：12 月 2–6 日补误差理论检验，7–10 日统一选型并完成误差合成，"
    "11–13 日定稿程序与答辩材料并试讲，14 日结题答辩。")

prs.save(DST)
print("saved", DST)
