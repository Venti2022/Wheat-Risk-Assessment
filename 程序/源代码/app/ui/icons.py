"""代码绘制的小图标（不依赖外部图片资源，保证打包后不丢图标）。"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)


def _nav_pixmap(name: str, color: str, size: int = 18) -> QPixmap:
    scale = 2
    pm = QPixmap(size * scale, size * scale)
    pm.setDevicePixelRatio(scale)
    pm.fill(Qt.transparent)

    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 18.0, size / 18.0)

    pen = QPen(QColor(color))
    pen.setWidthF(1.6)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)

    def filled(rect: QRectF, radius: float = 1.2) -> None:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color))
        p.drawRoundedRect(rect, radius, radius)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)

    if name == "grid":
        for x in (3.2, 10.0):
            for y in (3.2, 10.0):
                filled(QRectF(x, y, 4.8, 4.8), 1.3)
    elif name == "bars":
        for x, y, h in ((3.6, 10.2, 4.6), (7.7, 6.4, 8.4), (11.8, 8.6, 6.2)):
            filled(QRectF(x, y, 2.7, h), 1.1)
    elif name == "line":
        path = QPainterPath(QPointF(3.0, 13.6))
        for pt in ((7.0, 9.4), (10.3, 11.5), (15.2, 5.0)):
            path.lineTo(QPointF(*pt))
        p.drawPath(path)
        p.setBrush(QColor(color))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(15.2, 5.0), 1.7, 1.7)
    elif name == "target":
        p.drawEllipse(QRectF(3.0, 3.0, 12.0, 12.0))
        p.drawEllipse(QRectF(6.4, 6.4, 5.2, 5.2))
        p.setBrush(QColor(color))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(9.0, 9.0), 1.5, 1.5)
    elif name == "doc":
        p.drawRoundedRect(QRectF(4.3, 2.4, 9.4, 13.2), 1.8, 1.8)
        for y, x2 in ((7.2, 11.2), (10.1, 11.2), (13.0, 9.6)):
            p.drawLine(QPointF(6.9, y), QPointF(x2, y))
    elif name == "gear":
        p.drawEllipse(QRectF(5.4, 5.4, 7.2, 7.2))
        for i in range(8):
            angle = i * 45
            p.save()
            p.translate(9.0, 9.0)
            p.rotate(angle)
            p.drawLine(QPointF(0, -4.6), QPointF(0, -6.9))
            p.restore()
    elif name == "exit":
        path = QPainterPath(QPointF(8.6, 3.2))
        path.lineTo(4.0, 3.2)
        path.lineTo(4.0, 14.8)
        path.lineTo(8.6, 14.8)
        p.drawPath(path)
        p.drawLine(QPointF(7.8, 9.0), QPointF(15.0, 9.0))
        p.drawLine(QPointF(12.4, 6.4), QPointF(15.0, 9.0))
        p.drawLine(QPointF(12.4, 11.6), QPointF(15.0, 9.0))
    elif name == "lock":
        p.drawRoundedRect(QRectF(4.4, 8.0, 9.2, 7.0), 1.8, 1.8)
        p.drawArc(QRectF(6.2, 3.4, 5.6, 7.2), 0, 180 * 16)
    elif name == "user":
        p.drawEllipse(QRectF(6.2, 3.4, 5.6, 5.6))
        path = QPainterPath(QPointF(3.6, 15.4))
        path.arcTo(QRectF(3.6, 9.8, 10.8, 11.2), 180, -180)
        p.drawPath(path)
    elif name == "check":
        path = QPainterPath(QPointF(3.6, 9.4))
        path.lineTo(7.4, 13.0)
        path.lineTo(14.4, 5.2)
        p.drawPath(path)
    else:  # dot
        p.setBrush(QColor(color))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(9.0, 9.0), 2.4, 2.4)

    p.end()
    return pm


def nav_icon(name: str, color: str, size: int = 18) -> QIcon:
    return QIcon(_nav_pixmap(name, color, size))


def app_pixmap(size: int = 256) -> QPixmap:
    """程序图标：深绿圆角底 + 金色麦穗。"""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#14432F"))
    p.drawRoundedRect(QRectF(0, 0, size, size), size * 0.22, size * 0.22)

    p.scale(size / 256.0, size / 256.0)
    amber = QColor("#E8B44F")
    p.setBrush(amber)
    p.setPen(Qt.NoPen)

    # 主茎
    pen = QPen(amber)
    pen.setWidthF(9)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    p.drawLine(QPointF(128, 216), QPointF(128, 84))

    # 麦粒（左右各四对 + 顶端一粒）
    for i in range(4):
        y = 104 + i * 26
        for side in (-1, 1):
            p.save()
            p.translate(128, y)
            p.rotate(side * 34)
            p.setPen(Qt.NoPen)
            p.setBrush(amber)
            p.drawEllipse(QPointF(0, -15), 7.0, 13.5)
            p.restore()
    p.setBrush(amber)
    p.setPen(Qt.NoPen)
    p.drawEllipse(QPointF(128, 78), 8.0, 13.0)
    p.end()
    return pm


def app_icon() -> QIcon:
    icon = QIcon()
    for s in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(app_pixmap(s))
    return icon
