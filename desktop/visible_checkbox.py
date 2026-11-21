"""One consistently painted checkbox indicator across both Qt themes.

The native indicator must not be painted underneath our custom one: calling
QCheckBox.paintEvent() and then painting another box caused nested outlines.
Qt still handles all checkbox interactions, focus, and accessibility semantics.
"""
from PySide6.QtCore import Qt, QRectF, QRect, QEvent
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QCheckBox, QStyle, QStyleOptionButton


class VisibleCheckBox(QCheckBox):
    def __init__(self, text='', parent=None):
        super().__init__(text, parent)
        self._light_theme = True
        self._require_full_label = False
        self.setMinimumHeight(28)

    def require_full_label(self):
        """Reserve enough space for long form labels at the current Windows DPI.

        Other checkboxes retain the normal elision behavior in compact cards.
        """
        self._require_full_label = True
        self._update_full_label_width()

    def _update_full_label_width(self):
        if not self._require_full_label:
            return
        option = QStyleOptionButton()
        self.initStyleOption(option)
        indicator = self.style().subElementRect(QStyle.SubElement.SE_CheckBoxIndicator, option, self)
        gap = max(8, self.fontMetrics().horizontalAdvance('  '))
        label_x = indicator.right() + 1 + gap
        self.setMinimumWidth(label_x + self.fontMetrics().horizontalAdvance(self.text()) + 4)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange, QEvent.Type.ApplicationFontChange):
            self._update_full_label_width()

    def set_light_theme(self, light):
        self._light_theme = bool(light)
        self.update()

    def paintEvent(self, event):
        option = QStyleOptionButton()
        self.initStyleOption(option)
        style = self.style()
        rect = style.subElementRect(QStyle.SubElement.SE_CheckBoxIndicator, option, self)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Draw the text in an explicit rect to the RIGHT of the indicator.
        # CE_CheckBoxLabel may position the text under our custom indicator
        # on Windows styles when the native indicator is deliberately omitted.
        gap = max(8, self.fontMetrics().horizontalAdvance('  '))
        label_x = rect.right() + 1 + gap
        label_rect = QRect(label_x, 0, max(0, self.width() - label_x - 2), self.height())
        painter.setPen(QColor(
            '#687a94' if self._light_theme else '#9aaecb'
        ) if not self.isEnabled() else QColor(
            '#152238' if self._light_theme else '#edf3ff'
        ))
        painter.drawText(label_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                         self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight,
                                                       label_rect.width()))
        if rect.isValid() and not rect.isEmpty():
            selected = self.isChecked()
            disabled = not self.isEnabled()
            border = QColor('#94a3b8' if disabled else '#526a8d' if self._light_theme else '#a9bee0')
            fill = QColor('#8b9bb5' if disabled else '#315ced' if self._light_theme else '#6585ff')
            box = QRectF(rect).adjusted(1.5, 1.5, -1.5, -1.5)
            painter.setPen(QPen(fill if selected else border, 1.8))
            painter.setBrush(fill if selected else QColor('#ffffff' if self._light_theme else '#14233a'))
            painter.drawRoundedRect(box, 4, 4)
            if selected:
                path = QPainterPath()
                path.moveTo(box.left() + box.width() * .23, box.top() + box.height() * .51)
                path.lineTo(box.left() + box.width() * .43, box.top() + box.height() * .71)
                path.lineTo(box.left() + box.width() * .79, box.top() + box.height() * .30)
                painter.setPen(QPen(QColor('#ffffff'), 2.3, Qt.PenStyle.SolidLine,
                                    Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawPath(path)

        # Keyboard focus is visible around the indicator, not across the label.
        if self.hasFocus():
            focus_border = QColor('#315ced' if self._light_theme else '#a6bbff')
            painter.setPen(QPen(focus_border, 1, Qt.PenStyle.DashLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(QRectF(rect).adjusted(.5, .5, -.5, -.5), 4, 4)
        painter.end()
