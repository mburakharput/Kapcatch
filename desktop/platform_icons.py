"""Bundled platform brand marks shared by catalogue and batch preview tabs.

The PNG artwork is generated from attribution-listed upstream vector glyphs;
no external network request occurs when the Qt UI renders its icons.
"""
from pathlib import Path
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QPen

ARTWORK = Path(__file__).resolve().parent / 'assets' / 'platforms'


def platform_icon(key: str) -> QIcon:
    """Load an identifiable offline logo, falling back only for synthetic groups."""
    image_path = ARTWORK / (key + '.png')
    if image_path.is_file():
        return QIcon(str(image_path))
    pixmap = QPixmap(96, 96)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setBrush(QColor('#3979db' if key == 'all' else '#718096'))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(QRectF(2, 2, 92, 92), 20, 20)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor('white'), 6))
    if key == 'all':
        painter.drawEllipse(QRectF(23, 23, 50, 50))
        painter.drawLine(23, 48, 73, 48)
        painter.drawEllipse(QRectF(40, 23, 16, 50))
    else:
        painter.drawEllipse(QRectF(25, 25, 46, 46))
        painter.drawLine(55, 55, 75, 75)
    painter.end()
    return QIcon(pixmap)
