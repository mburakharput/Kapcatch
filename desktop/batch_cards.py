"""Selectable batch media card reusing Kapcatch's Qt theme and thumbnail policy."""
from pathlib import Path
from visible_checkbox import VisibleCheckBox
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFrame, QHBoxLayout,
                               QLabel, QVBoxLayout)


class BatchCard(QFrame):
    def __init__(self, item, default_folder):
        super().__init__()
        self.setObjectName('card')
        self.item = item
        self.default_folder = default_folder
        outer = QVBoxLayout(self)
        header = QHBoxLayout()
        self.check = VisibleCheckBox('Seç')
        self.check.setChecked('error' not in item)
        self.check.setEnabled('error' not in item)
        header.addWidget(self.check)
        if 'error' in item:
            title = QLabel((item.get('url') or '')[:140] + ' — ' + item['error'])
            title.setWordWrap(True)
            header.addWidget(title, 1)
        else:
            title = QLabel(str(item.get('title') or 'Medya')[:180])
            title.setWordWrap(True)
            title.setTextFormat(Qt.TextFormat.PlainText)
            header.addWidget(title, 1)
        outer.addLayout(header)
        self.preview = QLabel('▶')
        self.preview.setObjectName('thumb')
        self.preview.setFixedSize(120, 70)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if 'error' not in item:
            outer.addWidget(self.preview)
        if 'error' in item:
            return
        duration = item.get('duration')
        if isinstance(duration, (float, int)) and duration >= 0:
            outer.addWidget(QLabel(f'Süre: {int(duration)//60}:{int(duration)%60:02d}'))
        row = QHBoxLayout()
        self.quality = QComboBox()
        self.quality.addItem('Otomatik', None)
        for f in item.get('formats') or []:
            if isinstance(f.get('height'), int):
                self.quality.addItem(f"{f['height']}p", f['height'])
        self.kind = QComboBox()
        self.kind.addItems(['mp4', 'mkv', 'webm', 'mp3', 'm4a'])
        row.addWidget(QLabel('Kalite'))
        row.addWidget(self.quality, 1)
        row.addWidget(QLabel('Biçim'))
        row.addWidget(self.kind)
        outer.addLayout(row)
    def apply_thumbnail(self, image):
        pixmap = QPixmap()
        if pixmap.loadFromData(image):
            self.preview.setPixmap(pixmap.scaled(120, 70,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation))

    def payload(self, output_dir=None):
        if not self.check.isChecked() or 'error' in self.item:
            return None
        folder = output_dir if output_dir is not None else self.default_folder
        if not Path(folder).is_dir():
            raise ValueError('Ortak kayıt klasörü bulunamadı')
        return {'url': self.item['url'], 'title': str(self.item.get('title') or '')[:240],
                'output_format': self.kind.currentText(),
                'max_height': self.quality.currentData() if self.kind.currentText() not in ('mp3', 'm4a') else None,
                'output_dir': folder}
