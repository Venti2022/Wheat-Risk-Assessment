"""报告插图：用 QPainter 画折线图，供 PDF 报告内嵌（不依赖 matplotlib）。

图与界面同色系，尺寸按 A4、150 dpi 的正文宽度设计；返回 QImage，
由 report.render_pdf 作为 QTextDocument 资源嵌入。
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
)

from . import diagnostics

INK = "#1F2D28"
MUTED = "#5C6B63"
GRID = "#E6EAE3"
FOREST = "#1E6B4F"
GOLD = "#B8860B"
BLUE = "#2F6F8F"
RED = "#B23A2E"
PALETTE = (GOLD, FOREST, BLUE, RED)

WIDTH = 1000
HEIGHT = 380
MARGIN = (92, 28, 26, 50)  # 左、上、右、下


def _empty(width: int, height: int) -> tuple[QImage, QPainter]:
    image = QImage(width, height, QImage.Format_ARGB32)
    image.fill(QColor("#FFFFFF"))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setRenderHint(QPainter.TextAntialiasing, True)
    return image, painter


def _label_font(size: int = 13) -> QFont:
    font = QFont(["Microsoft YaHei UI", "Segoe UI"], size)
    return font


def _plot_rect(width: int, height: int) -> QRectF:
    left, top, right, bottom = MARGIN
    return QRectF(left, top, width - left - right, height - top - bottom)


def _nice_ticks(low: float, high: float, count: int = 5) -> list[float]:
    """1/2/2.5/5×10^k 的整齐刻度，避免出现 523、452 这类零散数字。"""
    span = high - low
    if span <= 0:
        return [low]
    raw = span / count
    magnitude = 10 ** math.floor(math.log10(raw))
    step = magnitude * 10
    for factor in (1, 2, 2.5, 5, 10):
        if factor * magnitude >= raw:
            step = factor * magnitude
            break
    start = math.ceil(low / step) * step
    ticks: list[float] = []
    value = start
    while value <= high + step * 1e-6:
        ticks.append(value)
        value += step
    return ticks or [low, high]


def _draw_frame(
    painter: QPainter,
    rect: QRectF,
    x_values: list[float],
    y_low: float,
    y_high: float,
    x_labels: list[tuple[float, str]],
    y_digits: int = 0,
    x_axis: str = "",
    y_axis: str = "",
) -> None:
    """画网格、坐标刻度和轴名。"""
    painter.setFont(_label_font(13))
    painter.setPen(QPen(QColor(GRID), 1))
    for value in _nice_ticks(y_low, y_high):
        y = rect.bottom() - (value - y_low) / (y_high - y_low) * rect.height()
        painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
        painter.setPen(QPen(QColor(MUTED), 1))
        painter.drawText(
            QRectF(2, y - 9, rect.left() - 8, 18),
            Qt.AlignRight | Qt.AlignVCenter,
            f"{value:.{y_digits}f}",
        )
        painter.setPen(QPen(QColor(GRID), 1))

    painter.setPen(QPen(QColor(MUTED), 1))
    for value, text in x_labels:
        x = rect.left() + (value - x_values[0]) / (x_values[-1] - x_values[0]) * rect.width()
        painter.drawText(
            QRectF(x - 32, rect.bottom() + 6, 64, 16),
            Qt.AlignHCenter | Qt.AlignTop,
            text,
        )

    if x_axis:
        painter.drawText(
            QRectF(rect.right() - 110, rect.bottom() + 26, 110, 16),
            Qt.AlignRight | Qt.AlignTop,
            x_axis,
        )
    if y_axis:
        painter.drawText(
            QRectF(rect.right() - 90, 1, 90, 16),
            Qt.AlignRight | Qt.AlignVCenter,
            y_axis,
        )


def _map_x(value: float, values: list[float], rect: QRectF) -> float:
    span = values[-1] - values[0] or 1
    return rect.left() + (value - values[0]) / span * rect.width()


def _map_y(value: float, low: float, high: float, rect: QRectF) -> float:
    span = high - low or 1
    return rect.bottom() - (value - low) / span * rect.height()


def _legend(painter: QPainter, items: list[tuple[str, str, bool]]) -> None:
    """图例：色块 + 名称；dashed 表示虚线。"""
    painter.setFont(_label_font(13))
    x = MARGIN[0]
    y = 8
    for name, color, dashed in items:
        pen = QPen(QColor(color), 2.2)
        if dashed:
            pen.setStyle(Qt.DashLine)
        painter.setPen(pen)
        painter.drawLine(QPointF(x, y + 7), QPointF(x + 22, y + 7))
        painter.setPen(QPen(QColor(MUTED), 1))
        painter.drawText(QRectF(x + 27, y - 1, 120, 17), Qt.AlignLeft | Qt.AlignVCenter, name)
        x += 30 + painter.fontMetrics().horizontalAdvance(name) + 18


def _line(painter: QPainter, points: list[QPointF], color: str, dashed: bool = False, width: float = 2.2) -> None:
    if len(points) < 2:
        return
    pen = QPen(QColor(color), width)
    pen.setJoinStyle(Qt.RoundJoin)
    pen.setCapStyle(Qt.RoundCap)
    if dashed:
        pen.setStyle(Qt.DashLine)
    painter.setPen(pen)
    painter.drawPolyline(QPolygonF(points))


def production_chart(points: list[dict], result: dict, chosen: str | None) -> QImage:
    """单个国家的实际产量走势 + 采用模型的目标年预测点。"""
    image, painter = _empty(WIDTH, HEIGHT)
    rect = _plot_rect(WIDTH, HEIGHT)

    actual = [(item["year"], item["production"] / 1e6) for item in points if item.get("production")]
    if not actual:
        painter.end()
        return image
    target = result.get("target_year")
    row = next((item for item in result.get("results", []) if item["key"] == chosen), None)
    pred = row.get("pred_mt") if row else None

    xs = [year for year, _ in actual]
    ys = [value for _, value in actual]
    if pred is not None and target is not None:
        xs.append(target)
        ys.append(pred)
    x_low, x_high = min(xs), max(xs)
    y_low, y_high = min(ys), max(ys)
    pad = (y_high - y_low) * 0.12 or 1
    y_low -= pad
    y_high += pad

    x_labels = [(year, str(year)) for year in _year_ticks(x_low, x_high, rect.width())]
    _draw_frame(
        painter, rect, [x_low, x_high], y_low, y_high, x_labels,
        y_digits=0, y_axis="Mt",
    )
    _legend(painter, [("实际产量", FOREST, False)] + ([("预测", GOLD, True)] if pred else []))

    coords = [
        QPointF(_map_x(year, [x_low, x_high], rect), _map_y(value, y_low, y_high, rect))
        for year, value in actual
    ]
    _line(painter, coords, FOREST)
    if pred is not None and target is not None:
        start = QPointF(_map_x(actual[-1][0], [x_low, x_high], rect), _map_y(actual[-1][1], y_low, y_high, rect))
        end = QPointF(_map_x(target, [x_low, x_high], rect), _map_y(pred, y_low, y_high, rect))
        _line(painter, [start, end], GOLD, dashed=True, width=2.0)
        painter.setPen(QPen(QColor(GOLD), 1.5))
        painter.setBrush(QColor(GOLD))
        painter.drawEllipse(end, 4.5, 4.5)
        painter.setBrush(Qt.NoBrush)

    painter.end()
    return image


def price_chart(price: dict) -> QImage:
    """三国出口单价历史 + 12 步递推预测（虚线）。"""
    image, painter = _empty(WIDTH, 420)
    rect = _plot_rect(WIDTH, 420)

    history = price.get("history") or []
    forecast = price.get("forecast") or []
    countries = price.get("countries") or []
    if not history:
        painter.end()
        return image

    labels = [item["month"] for item in history] + [item["month"] for item in forecast]
    values: dict[str, list[float]] = {
        name: [item["countries"].get(name) for item in history]
        + [item["prices"].get(name) for item in forecast]
        for name in countries
    }

    flat = [value for series in values.values() for value in series if value is not None]
    y_low, y_high = min(flat), max(flat)
    pad = (y_high - y_low) * 0.1 or 1
    y_low -= pad
    y_high += pad

    split = len(history) - 1
    x_values = [float(index) for index in range(len(labels))]
    ticks = []
    seen_years: set[str] = set()
    for index, label in enumerate(labels):
        year = label[:4]
        if (index == 0 or label.endswith("-01")) and year not in seen_years:
            ticks.append((float(index), year))
            seen_years.add(year)
    if len(ticks) > 10:
        ticks = ticks[:: max(1, len(ticks) // 9)]

    _draw_frame(
        painter, rect, [x_values[0], x_values[-1]], y_low, y_high, ticks,
        y_digits=0, y_axis="美元/吨",
    )
    _legend(
        painter,
        [(name, PALETTE[index % len(PALETTE)], False) for index, name in enumerate(countries)]
        + [("预测", GOLD, True)],
    )

    for index, name in enumerate(countries):
        color = PALETTE[index % len(PALETTE)]
        series = values[name]
        solid = [
            QPointF(_map_x(x_values[i], [x_values[0], x_values[-1]], rect), _map_y(series[i], y_low, y_high, rect))
            for i in range(len(history))
            if series[i] is not None
        ]
        _line(painter, solid, color, width=1.8)
        dashed = [
            QPointF(_map_x(x_values[i], [x_values[0], x_values[-1]], rect), _map_y(series[i], y_low, y_high, rect))
            for i in range(split, len(series))
            if series[i] is not None
        ]
        _line(painter, dashed, color, dashed=True, width=1.6)

    painter.end()
    return image


def residual_chart(production: list[dict]) -> QImage:
    """各国回测残差（实际 − 预测）随年份的分布。"""
    series: list[tuple[str, list[tuple[int, float]]]] = []
    for item in production:
        chosen = item.get("chosen")
        points = item.get("points") or []
        if not chosen or not points:
            continue
        diag = diagnostics.production_diagnostics(points, item["result"], chosen)
        if not diag or not diag.get("residuals"):
            continue
        series.append(
            (
                item["country"],
                [(row["year"], row["error"] / 1e6) for row in diag["residuals"]],
            )
        )

    image, painter = _empty(WIDTH, HEIGHT)
    rect = _plot_rect(WIDTH, HEIGHT)
    if not series:
        painter.setFont(_label_font(10))
        painter.setPen(QPen(QColor(MUTED), 1))
        painter.drawText(rect, Qt.AlignCenter, "尚无回测残差可画：先在产量页里采用一个模型。")
        painter.end()
        return image

    years = [year for _, rows in series for year, _ in rows]
    values = [value for _, rows in series for _, value in rows]
    x_low, x_high = min(years), max(years)
    y_low, y_high = min(values), max(values)
    pad = (y_high - y_low) * 0.15 or 1
    y_low -= pad
    y_high += pad
    y_low = min(y_low, -pad)
    y_high = max(y_high, pad)

    x_labels = [(year, str(year)) for year in _year_ticks(x_low, x_high, rect.width())]
    _draw_frame(
        painter, rect, [x_low, x_high], y_low, y_high, x_labels,
        y_digits=0, y_axis="残差 Mt",
    )
    _legend(painter, [(name, PALETTE[index % len(PALETTE)], False) for index, (name, _) in enumerate(series)])

    painter.setPen(QPen(QColor("#B9C2B8"), 1, Qt.DashLine))
    zero_y = _map_y(0, y_low, y_high, rect)
    painter.drawLine(QPointF(rect.left(), zero_y), QPointF(rect.right(), zero_y))

    for index, (name, rows) in enumerate(series):
        color = PALETTE[index % len(PALETTE)]
        painter.setPen(QPen(QColor(color), 1))
        painter.setBrush(QColor(color))
        for year, value in rows:
            x = _map_x(year, [x_low, x_high], rect)
            y = _map_y(value, y_low, y_high, rect)
            painter.drawEllipse(QPointF(x, y), 3.4, 3.4)
        painter.setBrush(Qt.NoBrush)

    painter.end()
    return image


def _year_ticks(low: float, high: float, pixels: float) -> list[int]:
    """按可用像素挑年份刻度，避免标签挤在一起。"""
    span = max(1.0, high - low)
    per_year = pixels / span
    step = next(
        (candidate for candidate in (1, 2, 5, 10, 20, 50) if candidate * per_year >= 62),
        50,
    )
    ticks = list(range(int(math.ceil(low / step) * step), int(high) + 1, step))
    if not ticks:
        return [int(low), int(high)]
    if ticks[0] - low >= step * 0.55:
        ticks.insert(0, int(low))
    if high - ticks[-1] >= step * 0.55:
        ticks.append(int(high))
    return ticks
