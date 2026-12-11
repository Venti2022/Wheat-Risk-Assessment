# -*- coding: utf-8 -*-
"""v4 -> v5：把两组结果页各并成一页
   年度产量选型 + 2025/26 核验  -> 一页
   出口单价回测 + 12 个月情景   -> 一页
   22 页变 20 页。
"""
import copy
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn

SRC = r"D:\大学~~~\误差分析\大作业汇报\中期汇报\中期答辩_三国小麦产量与出口单价预测-v4.pptx"
DST = r"D:\大学~~~\误差分析\大作业汇报\中期汇报\中期答辩_三国小麦产量与出口单价预测-v6.pptx"

TEAL = "107681"
DARK = "14343F"
BODY = "24343D"
GREY = "677780"
LIGHT = "EDF3F6"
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


def strip(slide, keep):
    for shp in list(slide.shapes):
        if shp.shape_id not in keep:
            shp._element.getparent().remove(shp._element)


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


def set_title(slide, text):
    para(find(slide, 13).text_frame, [(text, 28.5, DARK, True, YAHEI)], first=True)


def bar(slide, y, h, text, size=12.5):
    box = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.73), Inches(y), Inches(11.88), Inches(h))
    box.fill.solid()
    box.fill.fore_color.rgb = rgb(LIGHT)
    box.line.fill.background()
    box.shadow.inherit = False
    para(textbox(slide, 0.92, y + 0.04, 11.5, h - 0.08).text_frame,
         [(text, size, DARK, True, YAHEI)], first=True)


def take_table(src_slide, dst_slide, new_id):
    """把 src 页里的表格搬到 dst 页。"""
    for shp in src_slide.shapes:
        if getattr(shp, "has_table", False) and shp.has_table:
            el = copy.deepcopy(shp._element)
            dst_slide.shapes._spTree.append(el)
            new = next(s for s in dst_slide.shapes if s._element is el)
            new._element.nvGraphicFramePr.cNvPr.set("id", str(new_id))
            new._element.nvGraphicFramePr.cNvPr.set("name", f"Table {new_id}")
            return new
    raise RuntimeError("no table")


def drop_col(tbl, idx):
    grid = tbl._tbl.find(qn('a:tblGrid'))
    cols = grid.findall(qn('a:gridCol'))
    grid.remove(cols[idx])
    for tr in tbl._tbl.findall(qn('a:tr')):
        tcs = tr.findall(qn('a:tc'))
        tr.remove(tcs[idx])


def set_cols(tbl, widths):
    grid = tbl._tbl.find(qn('a:tblGrid'))
    for gc, w in zip(grid.findall(qn('a:gridCol')), widths):
        gc.set('w', str(int(w * 914400)))


def restyle(tbl, header_pt, body_pt, row_h):
    for ri, row in enumerate(tbl.rows):
        row.height = Inches(row_h)
        for cell in row.cells:
            for p in cell.text_frame.paragraphs:
                for r in p.runs:
                    r.font.size = Pt(header_pt if ri == 0 else body_pt)
                    r.font.name = YAHEI


def style_axes(chart, value_title):
    """坐标轴加标题与实线，避免不同放映软件里看不见。"""
    ca = chart.category_axis
    va = chart.value_axis
    for ax in (ca, va):
        ax.format.line.color.rgb = rgb(AXIS)
        ax.format.line.width = Pt(0.75)
        ax.has_major_gridlines = True if ax is va else False
    va.has_title = True
    tf = va.axis_title.text_frame
    tf.text = value_title
    for p in tf.paragraphs:
        for r in p.runs:
            r.font.size = Pt(10)
            r.font.name = YAHEI
            r.font.bold = False
            r.font.color.rgb = rgb(GREY)


prs = Presentation(SRC)

s_sel = prs.slides[8]    # 年度产量模型选型
s_ver = prs.slides[9]    # 2025/26 核验
s_bt = prs.slides[10]    # 价格回测
s_sc = prs.slides[11]    # 价格情景

# ======================= 合并 A：选型 + 核验 =======================
strip(s_ver, CHROME)
set_title(s_ver, "年度产量：选型与 2025/26 核验")

para(textbox(s_ver, 0.73, 1.70, 5.42, 0.24).text_frame,
     [("① 选模型", 11, TEAL, True, YAHEI),
      ("　按 2010–2024 逐年回测", 10, GREY, False, YAHEI)], first=True)
para(textbox(s_ver, 6.45, 1.70, 6.16, 0.24).text_frame,
     [("② 核验", 11, TEAL, True, YAHEI),
      ("　2025/26 单年：模型预测 vs USDA 公布", 10, GREY, False, YAHEI)], first=True)

tbl_a = take_table(s_sel, s_ver, 91)
tbl_a.left, tbl_a.top = Inches(0.73), Inches(2.00)
tbl_a.width = Inches(5.42)
ta = tbl_a.table
drop_col(ta, 3)                       # 去掉“预测值”列（右图已有）
set_cols(ta, [0.95, 2.13, 1.14, 1.20])
for ri in range(len(ta.rows)):
    if ri == 0:
        for ci, head in enumerate(["国家", "采用模型", "历史 MAE（万吨）", "2025/26 误差"]):
            ta.cell(ri, ci).text_frame.paragraphs[0].runs[0].text = head
    for ci in (2, 3):
        ta.cell(ri, ci).text_frame.paragraphs[0].alignment = 3
restyle(ta, 10.5, 11, 0.47)
tbl_a.height = Inches(1.88)

para(textbox(s_ver, 0.73, 4.02, 5.42, 0.36).text_frame,
     [("加拿大低估 5.80 Mt", 18, TEAL, True, YAHEI)], first=True)
para(textbox(s_ver, 0.73, 4.42, 5.42, 0.52).text_frame,
     [("2025/26 达 40.562 Mt，较近五年均值 32.42 Mt 明显跳升，趋势外推跟不上。",
       12, BODY, False, YAHEI)], first=True)
para(textbox(s_ver, 0.73, 5.00, 5.42, 0.24).text_frame,
     [("历史 MAE = 2010–2024 逐年回测的平均绝对误差，用来选模型。", 10, BODY, False, YAHEI)],
     first=True)
para(textbox(s_ver, 0.73, 5.28, 5.42, 0.42).text_frame,
     [("表格最右列即右图两根柱子的差值；每国比较 9 个单源基准与 30 个多源配置，美、澳为事后选型。",
       9.5, GREY, False, YAHEI)], first=True)

chart_a = find(s_ver, 9)
chart_a.left, chart_a.top = Inches(6.45), Inches(2.00)
chart_a.width, chart_a.height = Inches(6.16), Inches(3.30)
style_axes(chart_a.chart, "产量（Mt）")

para(textbox(s_ver, 6.45, 5.34, 6.16, 0.42).text_frame,
     [("模型只用 2024 年及以前的数据；USDA 于 2026 年 11 月公布该市场年产量，作为核验基准。",
       10, GREY, False, YAHEI)], first=True)

bar(s_ver, 6.02, 0.50, "美、澳事后筛选误差 < 1%；加拿大 14.30%，超出 5% 的阶段目标。")

para(textbox(s_ver, 0.73, 6.62, 11.88, 0.20).text_frame,
     [("核验值：USDA FAS《Grain: World Markets and Trade》2026 年 11 月版第 18 页；"
       "预测值：项目 model_summary.json（production.adopted）。", 9, GREY, False, YAHEI)], first=True)

s_ver.notes_slide.notes_text_frame.text = (
    "左栏回答“模型怎么选出来的”：历史 MAE 是 2010–2024 逐年回测的平均绝对误差（万吨），越小越稳，用它选模型。"
    "右栏回答“选出来准不准”：只给模型 2024 年及以前的数据，预测 2025/26，再和 USDA 公布值比，"
    "表里最右列就是右图两根柱子的相对差。加拿大低估 5.80 Mt（14.30%），美、澳 0.30%、0.67%。"
    "要注意美、澳是按 2025/26 单年误差事后挑的，存在选择性偏差，结题阶段要换成统一规则再验证。")

# ======================= 合并 B：回测 + 情景 =======================
strip(s_sc, CHROME)
set_title(s_sc, "出口单价：回测误差与 12 个月情景")

chart_b = find(s_sc, 9)
chart_b.left, chart_b.top = Inches(0.73), Inches(1.92)
chart_b.width, chart_b.height = Inches(7.10), Inches(3.35)
style_axes(chart_b.chart, "美元/吨")
para(textbox(s_sc, 0.73, 5.32, 7.10, 0.30).text_frame,
     [("12 个月情景点预测（美元/吨）；区间只给近两步，远期作情景比较。", 10.5, GREY, False, YAHEI)],
     first=True)

tbl_b = take_table(s_bt, s_sc, 92)
tbl_b.left, tbl_b.top = Inches(7.95), Inches(1.92)
tbl_b.width = Inches(4.66)
tb = tbl_b.table
drop_col(tb, 4)                       # 去掉“标准差”列
set_cols(tb, [0.96, 0.86, 0.90, 0.94, 1.00])
for ri in range(len(tb.rows)):
    if ri == 0:
        for ci, head in enumerate(["国家", "MAE", "RMSE", "平均误差", "95% 半宽"]):
            tb.cell(ri, ci).text_frame.paragraphs[0].runs[0].text = head
restyle(tb, 10, 10.5, 0.46)
tbl_b.height = Inches(1.84)

para(textbox(s_sc, 7.95, 3.94, 4.66, 0.32).text_frame,
     [("2027 年 9 月情景值", 12.5, TEAL, True, YAHEI)], first=True)
para(textbox(s_sc, 7.95, 4.30, 4.66, 0.28).text_frame,
     [("美国 311.2　加拿大 322.5", 11.5, BODY, False, YAHEI)], first=True)
para(textbox(s_sc, 7.95, 4.62, 4.66, 0.28).text_frame,
     [("澳大利亚 304.6 美元/吨", 11.5, BODY, False, YAHEI)], first=True)
para(textbox(s_sc, 7.95, 4.98, 4.66, 0.26).text_frame,
     [("2026 年 10 月点预测 295.5 / 304.2 / 282.6", 10.5, BODY, False, YAHEI)], first=True)
para(textbox(s_sc, 7.95, 5.28, 4.66, 0.46).text_frame,
     [("名义 95% 区间 = 点预测 ± 1.96·s·√步，s 取回测残差标准差。", 10, GREY, False, YAHEI)],
     first=True)

bar(s_sc, 5.78, 0.52, "三国一步回测 MAE 均低于 8 美元/吨；区间按回测误差外推，远期仅作情景比较。")

para(textbox(s_sc, 0.73, 6.38, 11.88, 0.46).text_frame,
     [("回测 33 个月；比“沿用上月价格”，美国 MAE 6.47→6.19、澳 5.70→5.66。2026-11 为最近一个月，"
       "12 月起 HRW 基准价 317 美元/吨。", 10.5, GREY, False, YAHEI)], first=True)

s_sc.notes_slide.notes_text_frame.text = (
    "左边是 12 步递推的点预测，右边是同一模型的 33 个月一步回测指标。"
    "MAE 5.52–6.19 美元/吨，均低于 8 的目标；平均误差为正说明回测期整体略高估。"
    "区间用回测残差标准差按 √步 放大，只给近两步；2027-09 的数值只用于情景比较。"
    "2026 年 11 月是最近一个月，12 月起把 HRW 基准价固定为 317 美元/吨。")


def delete_slide(prs, slide):
    lst = prs.slides._sldIdLst
    for sldId in list(lst):
        if prs.part.related_part(sldId.rId) is slide.part:
            lst.remove(sldId)
            prs.part.drop_rel(sldId.rId)
            return


delete_slide(prs, s_sel)
delete_slide(prs, s_bt)

for i, slide in enumerate(prs.slides, start=1):
    for shp in slide.shapes:
        if not shp.has_text_frame:
            continue
        txt = shp.text_frame.text.strip()
        if shp.top and shp.top > Inches(6.9) and txt.isdigit() and len(txt) == 2:
            shp.text_frame.paragraphs[0].runs[0].text = f"{i:02d}"

prs.save(DST)
print("saved", DST, len(prs.slides))
