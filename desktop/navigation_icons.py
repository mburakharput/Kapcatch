"""Small consistent vector navigation icons, rendered locally (no font/network assets).

The same geometry is used in both themes; only ink changes with selection.
"""
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

NAV_NAMES = ('Ana Sayfa', 'Medyalar', 'Toplu İndirme', 'İndirmeler',
             'Geçmiş', 'Tarayıcılar', 'Platformlar', 'Ayarlar')


def navigation_icon(name: str, *, light: bool, selected: bool = False) -> QIcon:
    pixmap = QPixmap(44, 44)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.scale(2.2, 2.2)
    ink = QColor('#ffffff' if selected else
                 '#30456a' if light else '#c8d7f1')
    pen = QPen(ink, 1.65, Qt.PenStyle.SolidLine,
               Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    line = painter.drawLine
    rect = painter.drawRoundedRect

    if name == 'Ana Sayfa':
        roof = QPainterPath()
        roof.moveTo(2.5, 9.5); roof.lineTo(10, 3); roof.lineTo(17.5, 9.5)
        painter.drawPath(roof)
        line(QPointF(5, 8), QPointF(5, 17)); line(QPointF(15, 8), QPointF(15, 17))
        line(QPointF(5, 17), QPointF(15, 17))
        rect(QRectF(9, 12, 3, 5), 0.4, 0.4)
    elif name == 'Medyalar':
        rect(QRectF(2.8, 4, 14.4, 12), 2, 2)
        tri = QPainterPath()
        tri.moveTo(8.3, 7.4); tri.lineTo(13, 10); tri.lineTo(8.3, 12.6); tri.closeSubpath()
        painter.drawPath(tri)
    elif name == 'Toplu İndirme':
        rect(QRectF(2.5, 3, 6, 5), 1, 1)
        rect(QRectF(11.5, 3, 6, 5), 1, 1)
        rect(QRectF(2.5, 11, 6, 5), 1, 1)
        line(QPointF(14.5, 10.5), QPointF(14.5, 17))
        line(QPointF(11.8, 14.4), QPointF(14.5, 17))
        line(QPointF(17.2, 14.4), QPointF(14.5, 17))
    elif name == 'İndirmeler':
        line(QPointF(10, 2.5), QPointF(10, 12.6))
        line(QPointF(6, 9.3), QPointF(10, 13.1))
        line(QPointF(14, 9.3), QPointF(10, 13.1))
        line(QPointF(3, 14.5), QPointF(3, 17))
        line(QPointF(3, 17), QPointF(17, 17))
        line(QPointF(17, 17), QPointF(17, 14.5))
    elif name == 'Geçmiş':
        painter.drawArc(QRectF(3, 3, 14, 14), 30 * 16, 300 * 16)
        line(QPointF(3, 4), QPointF(3, 8.5))
        line(QPointF(3, 8.5), QPointF(7.2, 8.2))
        line(QPointF(10, 5.5), QPointF(10, 10))
        line(QPointF(10, 10), QPointF(13.1, 11.7))
    elif name == 'Tarayıcılar':
        painter.drawEllipse(QRectF(2.6, 2.6, 14.8, 14.8))
        painter.drawEllipse(QRectF(6.5, 2.6, 7, 14.8))
        line(QPointF(3.1, 10), QPointF(16.9, 10))
    elif name == 'Platformlar':
        # Distinct platform directory icon: three app tiles around a play tile.
        # Unlike Tarayıcılar, there is no globe/meridian motif.
        rect(QRectF(2.4, 2.4, 7, 7), 1.5, 1.5)
        rect(QRectF(10.7, 2.4, 7, 7), 1.5, 1.5)
        rect(QRectF(2.4, 10.7, 7, 7), 1.5, 1.5)
        rect(QRectF(10.7, 10.7, 7, 7), 1.5, 1.5)
        play = QPainterPath()
        play.moveTo(5.0, 4.0)
        play.lineTo(7.6, 5.9)
        play.lineTo(5.0, 7.8)
        play.closeSubpath()
        painter.drawPath(play)
        painter.drawEllipse(QRectF(13.1, 4.8, 2.1, 2.1))
        line(QPointF(4.3, 14.2), QPointF(7.4, 14.2))
        line(QPointF(14.2, 12.8), QPointF(14.2, 15.6))
        line(QPointF(12.8, 14.2), QPointF(15.6, 14.2))
    elif name == 'Ayarlar':
        painter.drawEllipse(QRectF(6.8, 6.8, 6.4, 6.4))
        for angle in range(0, 360, 45):
            import math
            rad = math.radians(angle)
            line(QPointF(10+6.1*math.cos(rad), 10+6.1*math.sin(rad)),
                 QPointF(10+8.0*math.cos(rad), 10+8.0*math.sin(rad)))
    else:
        painter.drawEllipse(QRectF(5, 5, 10, 10))
    painter.end()
    return QIcon(pixmap)
