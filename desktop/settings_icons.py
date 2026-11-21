"""Small locally drawn settings tab icons, no web fonts or network dependencies."""
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
import math


def settings_icon(name: str, *, light: bool, selected: bool = False) -> QIcon:
    pix = QPixmap(40, 40)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.scale(2, 2)
    ink = QColor('#ffffff' if selected else '#2b466f' if light else '#d7e4ff')
    p.setPen(QPen(ink, 1.65, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    line = lambda x1,y1,x2,y2: p.drawLine(QPointF(x1,y1),QPointF(x2,y2))
    if name == 'Genel':
        p.drawEllipse(QRectF(7,7,6,6))
        for a in range(0,360,45):
            rad=math.radians(a)
            line(10+5.5*math.cos(rad),10+5.5*math.sin(rad),10+8*math.cos(rad),10+8*math.sin(rad))
    elif name == 'İndirme':
        line(10,2.5,10,13);line(6.5,10,10,13.5);line(13.5,10,10,13.5)
        line(3,15.5,3,17.5);line(3,17.5,17,17.5);line(17,17.5,17,15.5)
    elif name == 'Motorlar':
        line(10,2.5,17,6.5);line(17,6.5,10,10.5);line(10,10.5,3,6.5);line(3,6.5,10,2.5)
        line(3,6.5,3,14.5);line(3,14.5,10,18);line(10,18,17,14.5);line(17,14.5,17,6.5);line(10,10.5,10,18)
    elif name == 'Güncelleme':
        p.drawArc(QRectF(3,3,14,14),40*16,260*16)
        line(16.5,4.5,17,9);line(17,9,12.6,7.9)
    else:  # Gelişmiş
        for y,x in ((5,7),(10,13),(15,8)):
            line(3,y,17,y)
            p.drawEllipse(QRectF(x-2,y-2,4,4))
    p.end()
    return QIcon(pix)
