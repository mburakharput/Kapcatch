"""Compact task cards for active transfers and completed/failed history."""
from __future__ import annotations

from urllib.parse import urlsplit

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QHBoxLayout, QLabel, QProgressBar, QVBoxLayout, QWidget


def task_display(task: dict) -> dict:
    state = str(task.get("status") or "unknown")
    titles = {
        "awaiting_confirmation": "Devam onayı bekliyor",
        "pending": "Kuyrukta",
        "downloading": "İndiriliyor",
        "processing": "İşleniyor",
        "completed": "Tamamlandı",
        "failed": "Başarısız",
        "cancelled": "İptal edildi",
        "paused": "Duraklatıldı",
    }
    address = str(task.get("url") or "")
    try:
        source = urlsplit(address)
        hostname = source.hostname or ""
        path_name = source.path.rstrip("/").rsplit("/", 1)[-1]
    except ValueError:
        hostname, path_name = "", ""
    display_name = str(task.get("title") or task.get("file_name") or "").strip()
    if not display_name:
        display_name = (path_name or hostname or "Medya")[:96]
    received = task.get("bytes_received")
    total = task.get("total_bytes")
    metric = ""
    if isinstance(received, (int, float)) and not isinstance(received, bool) and received >= 0:
        metric = f"{received / 1048576:.1f} MiB"
        if isinstance(total, (int, float)) and not isinstance(total, bool) and total > 0:
            metric += f" / {total / 1048576:.1f} MiB"
    speed = str(task.get("speed") or "")
    eta = str(task.get("eta") or "")
    progress = task.get("progress")
    known = isinstance(progress, (int, float)) and not isinstance(progress, bool)
    if not known:
        progress = 0
    progress = max(0, min(100, int(progress)))
    position=task.get("queue_position")
    status=titles.get(state, state[:60])
    if state=="pending" and type(position) is int and position>=1:
        status=f"Kuyrukta · #{position}"
    return {
        "title": display_name,
        "status": status,
        "detail": "  ·  ".join(v for v in (hostname, metric, speed, eta) if v),
        "percent": progress,
        "percent_known": known,
    }


class ElidedLabel(QLabel):
    """Single-line label that adapts to Windows DPI and long video titles."""

    def __init__(self, text: str):
        super().__init__()
        self.full_text = str(text)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setToolTip(self.full_text)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.setText(QFontMetrics(self.font()).elidedText(
            self.full_text, Qt.TextElideMode.ElideRight, max(0, self.width() - 2)))


class TaskCard(QWidget):
    def __init__(self, task: dict, show_progress=True):
        super().__init__()
        self.setObjectName("taskCard")
        self.setMinimumHeight(108 if show_progress else 84)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        info = task_display(task)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 11, 12, 11)
        layout.setSpacing(6)
        row = QHBoxLayout()
        title = ElidedLabel(info["title"])
        title.setObjectName("taskTitle")
        row.addWidget(title, 1)
        state = QLabel(info["status"] + (f"  ·  {info['percent']}%" if show_progress and info["percent_known"] else ""))
        state.setMinimumWidth(state.sizeHint().width())
        state.setObjectName("taskState")
        row.addWidget(state)
        layout.addLayout(row)
        detail = ElidedLabel(info["detail"])
        detail.setObjectName("taskMeta")
        layout.addWidget(detail)
        if show_progress:
            bar = QProgressBar()
            bar.setRange(0, 100 if info["percent_known"] else 0)
            bar.setTextVisible(False)
            if info["percent_known"]:
                bar.setValue(info["percent"])
            layout.addWidget(bar)
