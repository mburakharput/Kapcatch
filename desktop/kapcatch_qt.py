"""Kapcatch 0.4 desktop — modern PySide6 client for existing local engine.

The browser and desktop share passive media metadata through the authenticated
engine. Downloads are started exclusively by the user's explicit button click.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import struct
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Qt, Signal, QSize, Slot
from PySide6.QtGui import QIcon, QPixmap, QPainter, QPen, QColor
from media_cards import MediaCard, fetch_thumbnail, safe_thumbnail_url
from verified_updates import (check_update, stage_installer, verify_staged_installer,
                              verify_publisher_signature)
from app_version import installed_version
from task_cards import TaskCard
from installation_doctor import installation_report
from engine_updates import check_yt_dlp_release, install_yt_dlp_sidecar, remove_yt_dlp_sidecar
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox,
    QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget, QProgressBar, QSpinBox,
)

ROOT = Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parent.parent
SOURCE_MODE = not getattr(sys, 'frozen', False)
MOTOR = ROOT / 'prism-motor.exe'
NATIVE = ROOT / 'prism-native-host.exe'
EXTENSION = ROOT / ('prism-extension/dist' if SOURCE_MODE else 'extension')
TOKEN = Path(os.environ.get('KLIPIVO_HOME', str(Path.home() / '.prism'))) / 'engine-token'
SETTINGS = Path(os.environ.get('APPDATA', str(Path.home()))) / 'KLIPIVO' / 'desktop.json'
BASE = 'http://127.0.0.1:' + os.environ.get('KLIPIVO_PORT', '9999')
EXT_ID = re.compile(r'^[a-p]{32}$')

STYLE = """
QMainWindow, QWidget#root { background:#0b1220; color:#edf3ff; }
QWidget { font-family:"Segoe UI"; font-size:10pt; }
QLabel { color:#edf3ff; }
QFrame#sidebar { background:#131d30; border-right:1px solid #2b3950; }
QFrame#card { background:#17243a; border:1px solid #30415d; border-radius:14px; }
QLabel#brand { font-size:19pt; font-weight:700; color:#fff; }
QLabel#brandSubtitle { font-size:8pt; color:#aabbd3; }
QFrame#brandMark { background:#f5f7ff; border:1px solid #9cb0db; border-radius:13px; }
QLabel#title { font-size:21pt; font-weight:700; color:#fff; }
QLabel#section { font-size:13pt; font-weight:600; color:#fff; }
QLabel#muted { color:#aabbd3; }
QLineEdit,QComboBox,QSpinBox,QListWidget { background:#0e192a; border:1px solid #405270;
 border-radius:8px; padding:8px; color:#f5f8ff; selection-background-color:#4e71e9; }
QPushButton { background:#293b57; border:1px solid #405474; border-radius:9px;
 color:#f3f7ff; padding:9px 12px; }
QPushButton:hover { background:#365277; }
QPushButton:disabled { color:#788ba6; background:#1b293d; }
QPushButton#primary { background:#4c6af3; color:white; font-weight:600; }
QComboBox { min-height:26px; padding-right:38px; }
QComboBox:hover { border:1px solid #60749d; background:#132238; }
QComboBox:focus { border:1px solid #7189eb; }
QComboBox::drop-down { subcontrol-origin:padding; subcontrol-position:top right;
 width:34px; border:none; background:transparent; }
QComboBox::down-arrow { image:none; width:0px; height:0px; }
QComboBox QAbstractItemView { background:#17243a; color:#f3f7ff;
 border:1px solid #405270; border-radius:8px; selection-background-color:#304b83;
 outline:0px; }
QPushButton#nav { background:transparent; border:0; text-align:left; padding:13px; }
QPushButton#nav:checked { background:#2a3c62; }
QPushButton#shortcut { background:#203353; border:1px solid #3a5279; padding:12px 16px; }
QProgressBar { border:0; border-radius:5px; background:#314058; height:8px; color:transparent; }
QProgressBar::chunk { background:#5779ff; border-radius:5px; }
QListWidget::item { border-radius:12px; margin:3px; }
QListWidget::item:selected { background:#2c4069; }
QWidget#mediaCard { background:transparent; }
QLabel#thumb { background:#233653; border:1px solid #3c5477; border-radius:9px; font-size:21pt; }
QLabel#mediaTitle { color:#edf3ff; }
QLabel#mediaMeta { color:#acbedb; }
QLabel#taskTitle { color:#edf3ff; font-weight:600; }
QLabel#taskState,QLabel#taskMeta { color:#acbedb; }
"""


LIGHT_STYLE = """
QMainWindow, QWidget#root { background:#f6f8fc; color:#152238; }
QWidget { font-family:"Segoe UI"; font-size:10pt; }
QLabel { color:#152238; }
QFrame#sidebar { background:#e8eef7; border-right:1px solid #cbd6e5; }
QFrame#card { background:#ffffff; border:1px solid #d6e0ed; border-radius:14px; }
QLabel#brand { font-size:19pt; font-weight:700; color:#172339; }
QLabel#brandSubtitle { font-size:8pt; color:#52617a; }
QFrame#brandMark { background:#ffffff; border:1px solid #cbd6e5; border-radius:13px; }
QLabel#title { font-size:21pt; font-weight:700; color:#172339; }
QLabel#section { font-size:13pt; font-weight:600; color:#172339; }
QLabel#muted { color:#52617a; }
QLineEdit,QComboBox,QSpinBox,QListWidget { background:#fff; border:1px solid #cbd6e5;
 border-radius:8px; padding:8px; color:#172339; selection-background-color:#4e71e9; }
QPushButton { background:#e4ebf5; border:1px solid #cbd6e5; border-radius:9px;
 color:#172339; padding:9px 12px; }
QPushButton:hover { background:#d4e0f0; }
QPushButton:disabled { color:#8a9aaf; background:#edf1f7; }
QPushButton#primary { background:#4c6af3; color:#fff; font-weight:600; }
QComboBox { min-height:26px; padding-right:38px; }
QComboBox:hover { border:1px solid #a9bad1; background:#f8faff; }
QComboBox:focus { border:1px solid #7189eb; }
QComboBox::drop-down { subcontrol-origin:padding; subcontrol-position:top right;
 width:34px; border:none; background:transparent; }
QComboBox::down-arrow { image:none; width:0px; height:0px; }
QComboBox QAbstractItemView { background:#fff; color:#152238;
 border:1px solid #cbd6e5; border-radius:8px; selection-background-color:#dce6fa;
 outline:0px; }
QPushButton#nav { background:transparent; border:0; text-align:left; padding:13px; }
QPushButton#nav:checked { background:#dce6fa; color:#16294e; }
QPushButton#shortcut { background:#edf3fc; border:1px solid #cdd9e9; padding:12px 16px; }
QProgressBar { border:0; border-radius:5px; background:#e5ecf5; height:8px; color:transparent; }
QProgressBar::chunk { background:#5779ff; border-radius:5px; }
QListWidget::item { border-radius:12px; margin:3px; }
QListWidget::item:selected { background:#dce6fa; }
QWidget#mediaCard { background:transparent; }
QLabel#thumb { background:#edf2f9; border:1px solid #cdd9e9; border-radius:9px; font-size:21pt; }
QLabel#mediaTitle { color:#14213a; }
QLabel#mediaMeta { color:#52617a; }
QLabel#taskTitle { color:#152238; font-weight:600; }
QLabel#taskState,QLabel#taskMeta { color:#52617a; }
"""


def api(path: str, payload=None, timeout=12):
    if not path.startswith('/api/'):
        raise ValueError('Geçersiz API yolu')
    token = TOKEN.read_text(encoding='ascii').strip()
    data = json.dumps(payload, ensure_ascii=False).encode('utf-8') if payload is not None else None
    request = Request(BASE + path, data=data, headers={
        'X-Prism-Token': token, 'Content-Type': 'application/json',
    }, method='POST' if payload is not None else 'GET')
    try:
        with urlopen(request, timeout=timeout) as response:
            return json.load(response)
    except HTTPError as exc:
        try:
            detail = json.loads(exc.read(4096)).get('detail')
        except (ValueError, AttributeError):
            detail = None
        raise RuntimeError(str(detail or f'Motor HTTP {exc.code}')) from exc


def settings_read():
    for path in (SETTINGS, SETTINGS.with_suffix('.json.bak')):
        try:
            result=json.loads(path.read_text(encoding='utf-8'))
            if isinstance(result,dict):
                return result
        except (OSError,ValueError,TypeError):
            continue
    return {}


def settings_save(settings):
    """Durable desktop preferences; browser IDs survive interrupted saves."""
    if not isinstance(settings,dict):
        raise ValueError('Masaüstü ayarları geçersiz')
    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    tmp=SETTINGS.with_suffix('.json.tmp')
    backup=SETTINGS.with_suffix('.json.bak')
    if SETTINGS.is_file():
        try:
            previous=json.loads(SETTINGS.read_text(encoding='utf-8'))
            if isinstance(previous,dict):
                import shutil
                shutil.copy2(SETTINGS,backup)
        except (OSError,ValueError,TypeError):
            pass
    try:
        with tmp.open('w',encoding='utf-8') as stream:
            json.dump(settings,stream,ensure_ascii=False,indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp,SETTINGS)
    finally:
        tmp.unlink(missing_ok=True)


def browser_executable(browser):
    if browser == 'Chrome':
        relative = Path('Google/Chrome/Application/chrome.exe')
    elif browser == 'Edge':
        relative = Path('Microsoft/Edge/Application/msedge.exe')
    else:
        raise ValueError('Desteklenmeyen tarayıcı')
    for base in (os.environ.get('PROGRAMFILES'), os.environ.get('PROGRAMFILES(X86)'),
                 os.environ.get('LOCALAPPDATA')):
        if base and (Path(base) / relative).is_file():
            return Path(base) / relative
    return None


def open_browser_extensions(browser):
    binary = browser_executable(browser)
    if not binary:
        raise RuntimeError(browser + ' bilgisayarda bulunamadı')
    subprocess.Popen([str(binary), 'chrome://extensions/' if browser == 'Chrome'
                      else 'edge://extensions/'], stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))


def browser_pair(browser, extension_id):
    import winreg
    if browser not in ('Chrome', 'Edge') or not EXT_ID.fullmatch(extension_id):
        raise ValueError('Geçersiz tarayıcı veya eklenti kimliği')
    if not NATIVE.is_file():
        raise RuntimeError('Native Messaging programı kurulu değil')
    target = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'Kapcatch' / 'native' / 'com.prism.manager.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        previous = json.loads(target.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        previous = {}
    origins = set(previous.get('allowed_origins', []))
    origins.add('chrome-extension://' + extension_id + '/')
    target.write_text(json.dumps({
        'name': 'com.prism.manager', 'description': 'Kapcatch native host',
        'path': str(NATIVE), 'type': 'stdio', 'allowed_origins': sorted(origins),
    }, indent=2), encoding='utf-8')
    vendor = 'Google\\Chrome' if browser == 'Chrome' else 'Microsoft\\Edge'
    path = 'Software\\' + vendor + '\\NativeMessagingHosts\\com.prism.manager'
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, '', 0, winreg.REG_SZ, str(target))


def archive_selected_images(images, output_dir, title='Kapcatch görseller'):
    if not NATIVE.is_file():
        raise RuntimeError('Native Messaging bileşeni kurulmamış')
    if not images or len(images) > 100:
        raise ValueError('ZIP için 1–100 görsel seçin')
    request = json.dumps({
        'type': 'archive_images', 'userConfirmed': True, 'images': images,
        'outputDir': output_dir, 'title': title,
    }, ensure_ascii=False).encode('utf-8')
    frame = struct.pack('<I', len(request)) + request
    process = subprocess.Popen([str(NATIVE)], cwd=str(ROOT),
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL,
                               creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    try:
        stdout, _ = process.communicate(input=frame, timeout=140)
    except subprocess.TimeoutExpired:
        process.kill()
        process.communicate()
        raise RuntimeError('Görsel ZIP işleminin süresi doldu')
    if len(stdout) < 4:
        raise RuntimeError('Görsel arşiv motoru yanıt vermedi')
    size = struct.unpack('<I', stdout[:4])[0]
    if not 0 < size <= 1024 * 1024 or len(stdout) < size + 4:
        raise RuntimeError('Geçersiz arşiv motoru yanıtı')
    reply = json.loads(stdout[4:4 + size].decode('utf-8'))
    if not reply.get('ok'):
        raise RuntimeError(reply.get('error') or 'Görsel arşivi oluşturulamadı')
    return reply['data']


class SoftComboBox(QComboBox):
    """Soft anti-aliased chevron instead of the platform's sharp arrow."""

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        light = bool(self.property('lightTheme'))
        color = QColor('#64748b' if light else '#a9bad7')
        if not self.isEnabled():
            color.setAlpha(110)
        pen = QPen(color, 1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        center_x = self.width() - 19
        center_y = self.height() / 2
        from PySide6.QtCore import QPointF
        painter.drawLine(QPointF(center_x - 4, center_y - 2),
                         QPointF(center_x, center_y + 2))
        painter.drawLine(QPointF(center_x, center_y + 2),
                         QPointF(center_x + 4, center_y - 2))
        painter.end()


class Signals(QObject):
    result = Signal(object)
    error = Signal(str)


class Job(QRunnable):
    """A Python-owned worker; never auto-delete while a queued signal exists."""

    def __init__(self, action):
        super().__init__()
        self.setAutoDelete(False)
        self.action = action
        self.signals = Signals()

    def run(self):
        try:
            result = self.action()
        except Exception as exc:
            self.signals.error.emit(str(exc))
        else:
            self.signals.result.emit(result)


class JobReceiver(QObject):
    """Deliver results through a QObject slot on the GUI thread."""

    def __init__(self, owner, worker, pool, done, failed):
        super().__init__(owner)
        self.owner = owner
        self.worker = worker
        self.pool = pool
        self.done = done
        self.failed = failed

    def _deliver(self, callback, value):
        owner = self.owner
        # The signal's queued delivery has reached the GUI thread.
        try:
            if not owner._closing:
                callback(value)
        finally:
            # Queued GUI delivery can overtake QRunnable.run() returning.
            # Retain the Python QRunnable until the native pool is idle.
            QTimer.singleShot(50, self._release_if_idle)

    def _release_if_idle(self):
        if self.pool.activeThreadCount():
            QTimer.singleShot(50, self._release_if_idle)
            return
        self.owner._jobs.discard(self)
        self.worker = None
        self.deleteLater()
        if self.owner._closing:
            QTimer.singleShot(0, self.owner._finish_shutdown)

    @Slot(object)
    def succeeded(self, result):
        self._deliver(self.done, result)

    @Slot(str)
    def failed_with(self, error):
        self._deliver(self.failed, error)


def label(value, name=None):
    result = QLabel(value)
    result.setTextFormat(Qt.TextFormat.PlainText)
    result.setWordWrap(True)
    if name:
        result.setObjectName(name)
    return result


def card(title):
    frame = QFrame()
    frame.setObjectName('card')
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(18, 18, 18, 18)
    layout.setSpacing(12)
    layout.addWidget(label(title, 'section'))
    return frame, layout


class Kapcatch(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Kapcatch — İndirme Merkezi')
        brand_root = Path(getattr(sys, '_MEIPASS', ROOT))
        icon_file = brand_root / 'branding' / 'kapcatch.png'
        if icon_file.is_file():
            self.setWindowIcon(QIcon(str(icon_file)))
        self.resize(1160, 755)
        self.setMinimumSize(800, 600)
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(5)
        self._jobs = set()
        self._closing = False
        self._refresh_inflight = 0
        self.thumb_pool = QThreadPool(self)
        self.thumb_pool.setMaxThreadCount(3)
        self.thumb_cache = {}
        self.thumb_pending = set()
        self.settings = settings_read()
        self.formats = []
        self.media = []
        self._media_signature = None
        self._tasks_signature = None
        self.selected_media = None
        self.format_url = None
        self.running = False
        self.motor_starting = False
        self.available_update = None
        self.available_engine_update = None
        self.staged_installer = None
        self._ui()
        self.apply_theme()
        self.show_page(0)
        self.start_motor()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(4000)
        QTimer.singleShot(1200, self.refresh)
        # Installed desktop checks the official stable release feed automatically,
        # but never downloads or starts an installer without user consent.
        if not SOURCE_MODE:
            QTimer.singleShot(10000, self.check_release)

    def work(self, action, done, failed=None, *, pool=None):
        if self._closing:
            return
        job = Job(action)
        selected_pool = pool or self.pool
        receiver = JobReceiver(self, job, selected_pool, done, failed or self.failure)
        self._jobs.add(receiver)
        job.signals.result.connect(receiver.succeeded, Qt.ConnectionType.QueuedConnection)
        job.signals.error.connect(receiver.failed_with, Qt.ConnectionType.QueuedConnection)
        selected_pool.start(job)

    def closeEvent(self, event):
        self.timer.stop()
        self._closing = True
        if self._jobs or self.pool.activeThreadCount() or self.thumb_pool.activeThreadCount():
            # Keep Qt event processing alive until the worker's native run()
            # returns, not merely until the completion signal is emitted.
            event.ignore()
            self.hide()
            QApplication.instance().setQuitOnLastWindowClosed(False)
            QTimer.singleShot(50, self._finish_shutdown)
        else:
            event.accept()

    def _finish_shutdown(self):
        if not self._closing:
            return
        if (self._jobs or self.pool.activeThreadCount()
                or self.thumb_pool.activeThreadCount()):
            QTimer.singleShot(50, self._finish_shutdown)
            return
        QApplication.instance().quit()

    def failure(self, message):
        self.status.setText('● İşlem hatası')
        QMessageBox.warning(self, 'Kapcatch', message)

    def start_motor(self):
        if self.motor_starting:
            return
        self.motor_starting = True
        def launch():
            try:
                return api('/api/health', timeout=2)
            except Exception:
                if not MOTOR.is_file():
                    raise RuntimeError('Motor çalışmıyor; kaynak testinde motoru başlatın')
                subprocess.Popen([str(MOTOR), '--host', '127.0.0.1',
                                  '--port', os.environ.get('KLIPIVO_PORT', '9999')],
                                 cwd=str(ROOT), stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                return {}
        def complete(_):
            self.motor_starting = False
            QTimer.singleShot(1100, self.refresh)
        self.work(launch, complete, lambda error: (setattr(self, 'motor_starting', False),
                                                   self.status.setText('● Motor başlatılamadı')))

    def _ui(self):
        root = QWidget()
        root.setObjectName('root')
        self.setCentralWidget(root)
        horizontal = QHBoxLayout(root)
        horizontal.setContentsMargins(0, 0, 0, 0)
        horizontal.setSpacing(0)
        sidebar = QFrame()
        sidebar.setObjectName('sidebar')
        self.sidebar = sidebar
        sidebar.setFixedWidth(238)
        nav = QVBoxLayout(sidebar)
        nav.setContentsMargins(16, 24, 16, 18)
        nav.setSpacing(5)
        brand_widget = QWidget()
        brand_row = QHBoxLayout(brand_widget)
        brand_row.setContentsMargins(0, 0, 0, 0)
        brand_row.setSpacing(10)
        brand_mark = QFrame()
        brand_mark.setObjectName('brandMark')
        brand_mark.setFixedSize(54, 54)
        brand_mark_layout = QVBoxLayout(brand_mark)
        brand_mark_layout.setContentsMargins(7, 7, 7, 7)
        brand_icon = QLabel()
        brand_icon.setObjectName('brandIcon')
        brand_icon.setFixedSize(40, 40)
        brand_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand_mark_layout.addWidget(brand_icon)
        image_root = Path(getattr(sys, '_MEIPASS', ROOT))
        branding_dir = image_root / 'branding'
        logo = QPixmap(str(branding_dir / 'kapcatch.png'))
        if logo.isNull():
            # Keep the original app icon visible if only its ICO is available.
            logo = QIcon(str(branding_dir / 'kapcatch.ico')).pixmap(40, 40)
        if not logo.isNull():
            brand_icon.setPixmap(logo.scaled(
                40, 40, Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation))
        else:
            brand_icon.setText('K')
        brand_text = QVBoxLayout()
        brand_text.setContentsMargins(0, 0, 0, 0)
        brand_text.setSpacing(0)
        brand_text.addWidget(label('Kapcatch', 'brand'))
        brand_text.addWidget(label('MEDYA İNDİRME MERKEZİ', 'brandSubtitle'))
        brand_row.addWidget(brand_mark, 0, Qt.AlignmentFlag.AlignVCenter)
        brand_row.addLayout(brand_text, 1)
        nav.addWidget(brand_widget)
        nav.addSpacing(30)
        self.names = ['Ana Sayfa', 'Medyalar', 'İndirmeler', 'Geçmiş', 'Tarayıcılar', 'Ayarlar']
        self.buttons = []
        for index, name in enumerate(self.names):
            button = QPushButton('  ' + name)
            button.setObjectName('nav')
            button.setCheckable(True)
            button.clicked.connect(lambda _, i=index: self.show_page(i))
            nav.addWidget(button)
            self.buttons.append(button)
        nav.addStretch()
        nav.addWidget(label('Kapcatch 0.4 • ' + ('Kaynak testi' if SOURCE_MODE else 'Windows'), 'muted'))
        horizontal.addWidget(sidebar)
        center = QWidget()
        layout = QVBoxLayout(center)
        layout.setContentsMargins(26, 23, 26, 18)
        heading = QHBoxLayout()
        self.title = label('', 'title')
        self.status = label('● Motor kontrol ediliyor', 'muted')
        heading.addWidget(self.title)
        heading.addStretch()
        heading.addWidget(self.status)
        layout.addLayout(heading)
        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)
        horizontal.addWidget(center, 1)
        self.make_home()
        self.make_media()
        self.make_downloads()
        self.make_history()
        self.make_browsers()
        self.make_settings()

    def page(self):
        """Each page scrolls vertically at 800×600 rather than clipping controls."""
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(15)
        scroll.setWidget(widget)
        self.stack.addWidget(scroll)
        return layout

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # At 800 px the navigation consumes less width without removing menus.
        if hasattr(self, 'sidebar'):
            self.sidebar.setFixedWidth(188 if self.width() < 960 else 238)

    def show_page(self, index):
        self.stack.setCurrentIndex(index)
        self.title.setText(self.names[index])
        for i, button in enumerate(self.buttons):
            button.setChecked(i == index)
        if index in (1, 2, 3):
            self.refresh()

    def make_home(self):
        area = self.page()
        area.addWidget(label('Bağlantıyı ekleyin, kalitesini seçin ve indirin.', 'muted'))
        frame, form = card('Yeni indirme')
        row = QHBoxLayout()
        self.url = QLineEdit()
        self.url.setPlaceholderText('https://x.com/... veya başka bir medya bağlantısı')
        self.url.textChanged.connect(self.invalidate_analysis)
        self.inspect_btn = QPushButton('Analiz et')
        self.inspect_btn.setObjectName('primary')
        self.inspect_btn.clicked.connect(self.inspect)
        self.url.returnPressed.connect(self.inspect)
        row.addWidget(self.url, 1)
        row.addWidget(self.inspect_btn)
        form.addLayout(row)
        self.source_title = label('Bağlantı analizi bekleniyor.', 'muted')
        form.addWidget(self.source_title)
        row = QHBoxLayout()
        self.quality = SoftComboBox()
        self.quality.addItem('Önce analiz et', None)
        self.format = SoftComboBox()
        self.format.addItems(['mp4', 'mkv', 'webm', 'mp3', 'm4a'])
        self.format.currentTextChanged.connect(self.update_download_state)
        row.addWidget(label('Kalite'))
        row.addWidget(self.quality, 1)
        row.addWidget(label('Biçim'))
        row.addWidget(self.format)
        self.bitrate = SoftComboBox()
        for value in (128, 192, 256, 320):
            self.bitrate.addItem(f'{value} kb/sn', value)
        self.bitrate.setCurrentIndex(1)
        self.bitrate.setVisible(False)
        self.bitrate_label = label('Ses kalitesi')
        self.bitrate_label.setVisible(False)
        row.addWidget(self.bitrate_label)
        row.addWidget(self.bitrate)
        form.addLayout(row)
        row = QHBoxLayout()
        self.folder = QLineEdit(self.settings.get('output_dir') or str(Path.home() / 'Downloads'))
        browse = QPushButton('Klasör seç')
        browse.clicked.connect(self.pick_folder)
        row.addWidget(self.folder, 1)
        row.addWidget(browse)
        form.addLayout(row)
        self.download_btn = QPushButton('↓ İndir')
        self.download_btn.setObjectName('primary')
        self.download_btn.setEnabled(False)
        self.download_btn.clicked.connect(self.download)
        form.addWidget(self.download_btn, alignment=Qt.AlignmentFlag.AlignRight)
        area.addWidget(frame)
        summary, summary_layout = card('İndirme durumu')
        self.counter = label('İndirme görevleri yükleniyor...', 'muted')
        summary_layout.addWidget(self.counter)
        shortcuts = QHBoxLayout()
        media_shortcut = QPushButton('▧  Algılanan medyalar')
        media_shortcut.setObjectName('shortcut')
        media_shortcut.clicked.connect(lambda: self.show_page(1))
        downloads_shortcut = QPushButton('↓  İndirme kuyruğu')
        downloads_shortcut.setObjectName('shortcut')
        downloads_shortcut.clicked.connect(lambda: self.show_page(2))
        shortcuts.addWidget(media_shortcut)
        shortcuts.addWidget(downloads_shortcut)
        shortcuts.addStretch()
        summary_layout.addLayout(shortcuts)
        area.addWidget(summary)
        area.addStretch()

    def make_media(self):
        area = self.page()
        frame, layout = card('Tarayıcılarda algılanan medyalar')
        layout.addWidget(label('Açık X, YouTube ve diğer desteklenen sayfalardaki medya burada görünür. '
                               'Liste otomatik güncellenir; algılama indirme başlatmaz.', 'muted'))
        self.media_connection_hint = label(
            'Kaynak testinde tarayıcıdan otomatik medya aktarımı için Native Messaging bağlantısı '
            'gerekir. Bu test ayrı bir port kullanır; eski kurulu eklenti ona kendiliğinden bağlanmaz.'
            if SOURCE_MODE else
            'Tarayıcı eklentisi bağlıysa algılanan medya burada görünür.',
            'muted')
        layout.addWidget(self.media_connection_hint)
        filter_row = QHBoxLayout()
        filter_row.addWidget(label('İçerik türü'))
        self.media_filter = SoftComboBox()
        self.media_filter.addItems(['Tümü', 'Videolar', 'Görseller', 'Sesler'])
        self.media_filter.currentIndexChanged.connect(self.draw_media)
        filter_row.addWidget(self.media_filter)
        filter_row.addStretch()
        layout.addLayout(filter_row)
        self.media_list = QListWidget()
        self.media_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.media_list.setSpacing(6)
        self.media_list.itemDoubleClicked.connect(lambda _: self.use_media())
        layout.addWidget(self.media_list)
        buttons = QHBoxLayout()
        use = QPushButton('Seçileni analiz et')
        use.clicked.connect(self.use_media)
        buttons.addWidget(use)
        archive = QPushButton('Seçilen görselleri ZIP indir')
        archive.clicked.connect(self.download_image_zip)
        if SOURCE_MODE and not NATIVE.is_file():
            archive.setEnabled(False)
            archive.setToolTip('ZIP indirmesi Native Host EXE oluşturulduktan sonra kullanılabilir')
        buttons.addWidget(archive)
        buttons.addStretch()
        layout.addLayout(buttons)
        area.addWidget(frame)

    def draw_media(self):
        selected = self.media_list.currentItem()
        selected_id = (selected.data(Qt.ItemDataRole.UserRole) or {}).get('id') if selected else None
        self.media_list.clear()
        category = self.media_filter.currentIndex()
        allowed = {0: None, 1: 'video', 2: 'image', 3: 'audio'}[category]
        count = 0
        for media in self.media:
            if allowed and media.get('type') != allowed:
                continue
            entry = QListWidgetItem(str(media.get('title') or 'Medya')[:180])
            entry.setToolTip(str(media.get('pageUrl') or media.get('url') or '')[:300])
            entry.setSizeHint(QSize(0, 92))
            entry.setData(Qt.ItemDataRole.UserRole, media)
            self.media_list.addItem(entry)
            card = MediaCard(media)
            self.media_list.setItemWidget(entry, card)
            if selected_id == media.get('id'):
                self.media_list.setCurrentItem(entry)
            thumbnail = safe_thumbnail_url(media.get('thumbnailUrl'))
            if thumbnail and count < 32:
                self.load_thumbnail(thumbnail)
                count += 1
        if not self.media:
            self.media_list.addItem(
                'Henüz medya algılanmadı. '
                + ('Kaynak testi ayrı port kullanıyor; tarayıcı eklentisiyle eşitleme için '
                   'Native Host kurulumu gerekli.' if SOURCE_MODE else
                   'Tarayıcı eklentisi bağlantısını kontrol edin.'))

    def load_thumbnail(self, url):
        if url in self.thumb_cache:
            self.apply_thumbnail_to_cards(url, self.thumb_cache[url])
            return
        if url in self.thumb_pending:
            return
        self.thumb_pending.add(url)
        def complete(data):
            self.thumb_pending.discard(url)
            if len(self.thumb_cache) >= 48:
                self.thumb_cache.pop(next(iter(self.thumb_cache)))
            self.thumb_cache[url] = data
            self.apply_thumbnail_to_cards(url, data)
        self.work(lambda: fetch_thumbnail(url), complete,
                  lambda _: self.thumb_pending.discard(url), pool=self.thumb_pool)

    def apply_thumbnail_to_cards(self, url, data):
        for index in range(self.media_list.count()):
            item = self.media_list.item(index)
            media = item.data(Qt.ItemDataRole.UserRole) or {}
            if safe_thumbnail_url(media.get('thumbnailUrl')) == url:
                widget = self.media_list.itemWidget(item)
                if isinstance(widget, MediaCard):
                    widget.apply_thumbnail(data)

    def download_image_zip(self):
        selection = [item.data(Qt.ItemDataRole.UserRole) or {}
                     for item in self.media_list.selectedItems()]
        images = [item for item in selection if item.get('type') == 'image']
        if not images:
            self.failure('ZIP oluşturmak için görsel seçin (Ctrl ile çoklu seçim).')
            return
        folder = self.folder.text().strip()
        if not Path(folder).is_dir():
            self.failure('Geçerli kayıt klasörü seçin.')
            return
        title = images[0].get('title') or 'Kapcatch görseller'
        payload = [{'url': item['url']} for item in images]
        # The user must press this button to create any image archive.
        def complete(data):
            QMessageBox.information(self, 'Kapcatch', 'Görsel arşivi hazır:\n' + str(data.get('path')))
        self.work(lambda: archive_selected_images(payload, folder, title), complete)

    def make_downloads(self):
        area = self.page()
        frame, layout = card('İndirme kuyruğu')
        self.active_list = QListWidget()
        layout.addWidget(self.active_list)
        layout.addWidget(label('Doğrudan HTTP/HTTPS dosya bağlantısı (sosyal medya akışlarından ayrıdır)', 'muted'))
        http_row = QHBoxLayout()
        self.http_url = QLineEdit()
        self.http_url.setPlaceholderText('https://ornek.com/dosya.zip')
        http_row.addWidget(self.http_url, 1)
        self.http_connections = QSpinBox()
        self.http_connections.setRange(1, 8)
        self.http_connections.setValue(4)
        self.http_connections.setToolTip('HTTP Range destekleniyorsa kullanılacak bağlantı sayısı (1–8)')
        self.http_connections.setFixedWidth(65)
        http_row.addWidget(self.http_connections)
        http_button = QPushButton('HTTP indir')
        http_button.clicked.connect(self.download_http_file)
        http_row.addWidget(http_button)
        layout.addLayout(http_row)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        layout.addWidget(self.progress)
        controls = QHBoxLayout()
        continue_button = QPushButton('Onay bekleyen göreve devam et')
        continue_button.clicked.connect(self.resume_interrupted)
        controls.addWidget(continue_button)
        cancel = QPushButton('Seçili görevi iptal et')
        cancel.clicked.connect(self.cancel)
        controls.addWidget(cancel)
        pause = QPushButton('HTTP duraklat')
        pause.clicked.connect(self.pause_http)
        controls.addWidget(pause)
        up = QPushButton('Sırada öne al')
        up.clicked.connect(lambda: self.move_pending('up'))
        controls.addWidget(up)
        down = QPushButton('Sırada geri al')
        down.clicked.connect(lambda: self.move_pending('down'))
        controls.addWidget(down)
        controls.addStretch()
        layout.addLayout(controls)
        area.addWidget(frame)

    def make_history(self):
        area = self.page()
        frame, layout = card('Tamamlanan ve başarısız görevler')
        self.history_list = QListWidget()
        layout.addWidget(self.history_list)
        actions = QHBoxLayout()
        retry = QPushButton('Seçili görevi yeniden dene')
        retry.clicked.connect(self.retry_task)
        actions.addWidget(retry)
        open_folder = QPushButton('Kayıt klasörünü aç')
        open_folder.clicked.connect(self.open_output_folder)
        actions.addWidget(open_folder)
        open_file = QPushButton('Dosyayı aç')
        open_file.clicked.connect(self.open_output_file)
        actions.addWidget(open_file)
        actions.addStretch()
        layout.addLayout(actions)
        area.addWidget(frame)

    def make_browsers(self):
        area = self.page()
        frame, layout = card('Chrome / Edge bağlantıları')
        layout.addWidget(label('Tarayıcının eklentiler sayfasından paketlenmemiş extension klasörünü '
                               'yükleyip görünen kimliği bağlayın. Tarayıcı güvenlik onayı zorunludur.', 'muted'))
        if SOURCE_MODE:
            layout.addWidget(label(
                'Kaynak testi: Hazırlanan eklenti klasörü gösterilir; yerel Native Host EXE '
                'henüz oluşturulmamışsa eşleştirme kullanılamaz. Canlı tarayıcı eşitlemesini '
                'Windows kurulum paketinden sonra test edin.', 'muted'))
        browser_grid = QGridLayout()
        browser_grid.setHorizontalSpacing(12)
        browser_grid.setVerticalSpacing(10)
        browser_grid.setColumnMinimumWidth(0, 56)
        browser_grid.setColumnStretch(1, 1)
        browser_grid.setColumnMinimumWidth(2, 118)
        browser_grid.setColumnMinimumWidth(3, 118)
        self.browser_entries = {}
        for row_number, name in enumerate(('Chrome', 'Edge')):
            browser_label = label(name)
            entry = QLineEdit(self.settings.get(name.lower() + '_id', ''))
            entry.setPlaceholderText(name + ' eklenti kimliği (32 karakter)')
            self.browser_entries[name] = entry
            button = QPushButton(name + ' bağla')
            button.setFixedWidth(118)
            button.clicked.connect(lambda _, n=name, e=entry: self.pair(n, e.text().strip()))
            if SOURCE_MODE and not NATIVE.is_file():
                button.setEnabled(False)
                button.setToolTip('Önce Windows kurulumuyla Native Messaging bileşenini hazırlayın')
            open_button = QPushButton('Eklentileri aç')
            open_button.setFixedWidth(118)
            open_button.clicked.connect(lambda _, n=name: self.open_browser(n))
            browser_grid.addWidget(browser_label, row_number, 0)
            browser_grid.addWidget(entry, row_number, 1)
            browser_grid.addWidget(open_button, row_number, 2)
            browser_grid.addWidget(button, row_number, 3)
        layout.addLayout(browser_grid)
        layout.addWidget(label('Eklenti: ' + str(EXTENSION), 'muted'))
        copy_button = QPushButton('Eklenti klasör yolunu kopyala')
        copy_button.clicked.connect(lambda: QApplication.clipboard().setText(str(EXTENSION)))
        layout.addWidget(copy_button, alignment=Qt.AlignmentFlag.AlignLeft)
        area.addWidget(frame)
        area.addStretch()

    def make_settings(self):
        area = self.page()
        frame, layout = card('Durum ve ayarlar')
        if SOURCE_MODE:
            layout.addWidget(label('Çalışma modu: Kaynak testi · Python motoru · '
                                   + os.environ.get('KLIPIVO_PORT', '9999') + ' portu', 'muted'))
            layout.addWidget(label('Paketli motor ve Native Host yolları derlemeden sonra '
                                   'kullanılabilir.', 'muted'))
        else:
            layout.addWidget(label('Motor: ' + str(MOTOR), 'muted'))
            layout.addWidget(label('Native host: ' + str(NATIVE), 'muted'))
        theme_row = QHBoxLayout()
        theme_row.addWidget(label('Görünüm'))
        self.theme_choice = SoftComboBox()
        self.theme_choice.addItems(['Koyu tema', 'Açık tema'])
        self.theme_choice.setCurrentIndex(1 if self.settings.get('theme') == 'light' else 0)
        self.theme_choice.currentIndexChanged.connect(self.set_theme)
        theme_row.addWidget(self.theme_choice)
        theme_row.addStretch()
        layout.addLayout(theme_row)
        workers_row=QHBoxLayout()
        workers_row.addWidget(label('Eşzamanlı indirme'))
        self.workers_choice=QSpinBox()
        self.workers_choice.setRange(1,8)
        self.workers_choice.setValue(int(self.settings.get('workers',4)))
        self.workers_choice.setToolTip('1–8 indirme; yalnızca görevler beklemiyorken değişir')
        workers_row.addWidget(self.workers_choice)
        workers_save=QPushButton('Uygula')
        workers_save.clicked.connect(self.save_worker_count)
        workers_row.addWidget(workers_save)
        workers_row.addStretch()
        layout.addLayout(workers_row)
        layout.addWidget(label('Aktif veya kuyruktaki indirmeler varken sayı değiştirilemez.', 'muted'))
        check = QPushButton('Motor bağlantısını kontrol et')
        check.clicked.connect(self.refresh)
        layout.addWidget(check, alignment=Qt.AlignmentFlag.AlignLeft)
        repair = QPushButton('Kurulum bileşenlerini kontrol et / onar')
        repair.clicked.connect(self.repair_installation)
        layout.addWidget(repair, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(label('Güncellemeler sadece resmi GitHub sürümlerinden, '
                               'dosya boyutu ve SHA-256 doğrulanarak hazırlanır. '
                               'İndirme veya kurulum izinsiz başlamaz.', 'muted'))
        self.update_status = label('Güncelleme denetlenmedi.', 'muted')
        layout.addWidget(self.update_status)
        update_buttons = QHBoxLayout()
        self.update_check_btn = QPushButton('Yeni sürümü kontrol et')
        self.update_check_btn.clicked.connect(self.check_release)
        self.update_install_btn = QPushButton('Güncellemeyi hazırla')
        self.update_install_btn.setEnabled(False)
        self.update_install_btn.clicked.connect(self.prepare_release)
        update_buttons.addWidget(self.update_check_btn)
        update_buttons.addWidget(self.update_install_btn)
        update_buttons.addStretch()
        layout.addLayout(update_buttons)
        layout.addWidget(label('yt-dlp indirme motoru güncellemesi (ayrı bileşen)', 'section'))
        self.engine_update_status = label('Yeni yt-dlp sürümü henüz kontrol edilmedi.', 'muted')
        layout.addWidget(self.engine_update_status)
        engine_buttons = QHBoxLayout()
        self.engine_check_button = QPushButton('yt-dlp güncellemesini kontrol et')
        self.engine_check_button.clicked.connect(self.check_engine_release)
        self.engine_update_button = QPushButton('yt-dlp güncellemesini yükle')
        self.engine_update_button.clicked.connect(self.install_engine_release)
        self.engine_update_button.setEnabled(False)
        self.engine_rollback_button = QPushButton('Paketli motora dön')
        self.engine_rollback_button.clicked.connect(self.rollback_engine_release)
        engine_buttons.addWidget(self.engine_check_button)
        engine_buttons.addWidget(self.engine_update_button)
        engine_buttons.addWidget(self.engine_rollback_button)
        layout.addLayout(engine_buttons)
        area.addWidget(frame)
        area.addStretch()

    def apply_theme(self):
        light = self.settings.get('theme') == 'light'
        self.setStyleSheet(LIGHT_STYLE if light else STYLE)
        for combo in self.findChildren(SoftComboBox):
            combo.setProperty('lightTheme', light)
            combo.update()

    def save_worker_count(self):
        count=self.workers_choice.value()
        def done(result):
            value=int(result.get('workers',count))
            self.settings['workers']=value
            settings_save(self.settings)
            self.workers_choice.setValue(value)
            QMessageBox.information(self,'Kapcatch',
                f'Eşzamanlı indirme sayısı {value} olarak kaydedildi.')
        self.work(lambda: api('/api/settings/concurrency',
                              {'user_confirmed':True,'workers':count}),
                  done,self.failure)

    def set_theme(self, index):
        self.settings['theme'] = 'light' if index == 1 else 'dark'
        settings_save(self.settings)
        self.apply_theme()

    def repair_installation(self):
        def inspect():
            diagnosis = installation_report(ROOT, require_manifest=getattr(sys, 'frozen', False))
            if not diagnosis['ok']:
                raise RuntimeError(
                    'Kurulum bütünlüğü kontrolü başarısız:\\n'
                    + '\\n'.join(diagnosis['issues'])
                    + '\\nDoğrulanmış kurulum dosyasıyla onarım yapılmalı.'
                )
            paired = []
            for browser in ('Chrome', 'Edge'):
                extension_id = str(self.settings.get(browser.lower() + '_id') or '')
                if EXT_ID.fullmatch(extension_id):
                    browser_pair(browser, extension_id)
                    paired.append(browser)
            return paired
        def done(paired):
            QMessageBox.information(self, 'Kapcatch',
                'Dosyalar kontrol edildi. Tarayıcı eşleştirmeleri: '
                + (', '.join(paired) if paired else 'Henüz kaydedilmedi'))
        self.work(inspect, done)

    def _no_active_downloads(self):
        tasks = api('/api/tasks')
        if any(task.get('status') in ('pending', 'downloading', 'processing')
               for task in tasks):
            raise RuntimeError('Aktif indirmeler varken motor değiştirilemez.')

    def check_engine_release(self):
        self.engine_check_button.setEnabled(False)
        self.engine_update_button.setEnabled(False)
        self.engine_update_status.setText('Resmî yt-dlp sürümü kontrol ediliyor...')
        def done(result):
            self.engine_check_button.setEnabled(True)
            self.available_engine_update = result
            self.engine_update_button.setEnabled(True)
            self.engine_update_status.setText('Mevcut resmî yt-dlp yayımı: ' + result['version'])
        def failed(error):
            self.engine_check_button.setEnabled(True)
            self.engine_update_status.setText('yt-dlp sürüm kontrolü başarısız: ' + error)
        self.work(check_yt_dlp_release, done, failed)

    def install_engine_release(self):
        release = self.available_engine_update
        if not release:
            return
        answer = QMessageBox.question(
            self, 'Kapcatch yt-dlp güncellemesi',
            'Resmî yt-dlp ' + release['version'] + ' dosyası SHA-256 doğrulanarak '
            'indirilsin mi? Mevcut indirmeler bitmiş olmalı. Yeni motor '
            'Kapcatch motoru yeniden başlatıldığında etkinleşir.',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.engine_update_button.setEnabled(False)
        state_dir = TOKEN.parent
        def action():
            self._no_active_downloads()
            return install_yt_dlp_sidecar(release, state_dir)
        def done(result):
            self.engine_update_button.setEnabled(True)
            self.engine_update_status.setText(
                'yt-dlp ' + result['version'] + ' doğrulandı. '
                'Yeni sürüm için Kapcatch motorunu yeniden başlatın.')
        def failed(error):
            self.engine_update_button.setEnabled(True)
            self.engine_update_status.setText('yt-dlp güncellemesi başarısız: ' + error)
        self.work(action, done, failed)

    def rollback_engine_release(self):
        answer = QMessageBox.question(
            self, 'Paketli yt-dlp motoruna dönüş',
            'Doğrulanan harici yt-dlp dosyası kaldırılsın mı? '
            'Kapcatch motoru yeniden başladığında paket içindeki sürüm kullanılır.',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        def action():
            self._no_active_downloads()
            remove_yt_dlp_sidecar(TOKEN.parent)
        self.work(action,
                  lambda _: self.engine_update_status.setText(
                      'Paketli yt-dlp seçildi; motor yeniden başlatıldığında etkinleşir.'))

    def check_release(self):
        self.update_check_btn.setEnabled(False)
        self.update_install_btn.setEnabled(False)
        self.update_status.setText('Resmî sürüm kontrol ediliyor...')
        def done(release):
            self.update_check_btn.setEnabled(True)
            self.available_update = release if release.get('update_available') else None
            self.update_install_btn.setEnabled(self.available_update is not None)
            if self.available_update:
                self.update_status.setText('Yeni sürüm: ' + str(release['latest']))
            else:
                self.update_status.setText('Güncel sürüm: ' + str(release.get('current', '0.4.0')))
        def failed(error):
            self.update_check_btn.setEnabled(True)
            self.update_status.setText('Güncelleme denetlenemedi: ' + error)
        self.work(lambda: check_update(installed_version()), done, failed)

    def prepare_release(self):
        update = self.available_update
        if update is None:
            return
        answer = QMessageBox.question(
            self, 'Kapcatch güncelleme',
            f"Kapcatch {update['latest']} kurulum dosyası doğrulanarak indirilsin mi? "
            "Kurulum ayrıca onaylanacak.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.update_install_btn.setEnabled(False)
        self.update_status.setText('Kurulum paketi SHA-256 doğrulaması için indiriliyor...')
        target = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'Kapcatch' / 'updates'
        def download_checked():
            tasks = api('/api/tasks')
            if any(task.get('status') in ('pending', 'downloading', 'processing')
                   for task in tasks):
                raise RuntimeError('Aktif indirmeler bitmeden güncelleme yapılamaz.')
            return stage_installer(update, target)
        def done(path):
            self.staged_installer = path
            self.update_install_btn.setEnabled(True)
            self.update_status.setText('SHA-256 kontrolü tamamlandı. Windows yayıncı imzası kurulumdan önce doğrulanacak: ' + path.name)
            answer = QMessageBox.question(
                self, 'Doğrulanan güncelleme hazır',
                'SHA-256 doğrulandı. Yayıncı dijital imzası da doğrulanırsa Windows kurulumunu başlatmak istiyor musun? '
                'Kapcatch kurulum sırasında kapanabilir.',
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            self.work(lambda: api('/api/update/prepare', {}),
                      lambda _: self.launch_verified_installer(path))
        def failed(error):
            self.update_install_btn.setEnabled(True)
            self.update_status.setText('Güncelleme hazırlanamadı: ' + error)
        self.work(download_checked, done, failed)

    def launch_verified_installer(self, path):
        try:
            verify_staged_installer(path, self.available_update or {})
            verify_publisher_signature(path)
            subprocess.Popen([str(path)], cwd=str(path.parent),
                             creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except (OSError, ValueError, RuntimeError) as error:
            self.work(lambda: api('/api/update/abort', {}), lambda _: None,
                      lambda _: None)
            self.failure('Windows kurucusu başlatılamadı: ' + str(error))
            return
        self.close()

    def invalidate_analysis(self):
        self.format_url = None
        self.selected_media = None
        self.download_btn.setEnabled(False)

    def update_download_state(self):
        audio_selected = self.format.currentText() in ('mp3', 'm4a')
        self.bitrate.setVisible(audio_selected)
        self.bitrate_label.setVisible(audio_selected)
        is_image = bool(self.selected_media and self.selected_media.get('type') == 'image')
        ready = bool(self.format_url and self.url.text().strip() == self.format_url)
        audio = self.format.currentText() in ('mp3', 'm4a')
        self.download_btn.setEnabled(not self.running and (is_image or (ready and (audio or bool(self.formats)))))

    def pick_folder(self):
        selection = QFileDialog.getExistingDirectory(self, 'İndirme klasörü', self.folder.text())
        if selection:
            self.folder.setText(selection)
            self.settings['output_dir'] = selection
            settings_save(self.settings)

    def inspect(self):
        address = self.url.text().strip()
        if not address.startswith('https://') or self.running:
            return
        self.running = True
        self.inspect_btn.setEnabled(False)
        self.download_btn.setEnabled(False)
        self.source_title.setText('Biçimler aranıyor...')
        def complete(data):
            self.running = False
            self.inspect_btn.setEnabled(True)
            self.quality.clear()
            self.formats = data.get('formats') or []
            for fmt in self.formats:
                height = fmt.get('height')
                if isinstance(height, int):
                    self.quality.addItem(str(height) + 'p' + (' · MP4' if fmt.get('directMp4') else ''), height)
            if not self.formats:
                self.quality.addItem('Kalite bulunamadı', None)
            self.source_title.setText(data.get('title') or 'Medya bilgisi alındı')
            self.format_url = address
            self.update_download_state()
        def fail(error):
            self.running = False
            self.inspect_btn.setEnabled(True)
            self.source_title.setText('Analiz yapılamadı')
            self.failure(error)
        self.work(lambda: api('/api/formats', {'url': address}, timeout=65), complete, fail)

    def use_media(self):
        selected = self.media_list.currentItem()
        if selected is None:
            return
        media = selected.data(Qt.ItemDataRole.UserRole) or {}
        if not media.get('downloadable', True):
            self.failure('Bu içerik indirmeye uygun görünmüyor.')
            return
        self.url.setText(media.get('pageUrl') or media.get('url') or '')
        self.selected_media = media
        self.show_page(0)
        if media.get('type') == 'image':
            self.quality.clear()
            self.quality.addItem('Özgün görsel', None)
            self.source_title.setText(media.get('title') or 'Görsel')
            self.download_btn.setEnabled(True)
        else:
            self.inspect()

    def download(self):
        if self.running:
            return
        image = self.selected_media if self.selected_media and self.selected_media.get('type') == 'image' else None
        if not image and (not self.format_url or self.url.text().strip() != self.format_url):
            return
        quality = self.quality.currentData()
        audio = self.format.currentText() in ('mp3', 'm4a')
        if not image and not audio and not isinstance(quality, int):
            self.failure('Önce bir kalite seçin.')
            return
        folder = self.folder.text().strip()
        if not Path(folder).is_dir():
            self.failure('Geçerli kayıt klasörü seçin.')
            return
        output = self.format.currentText()
        self.download_btn.setEnabled(False)
        # A task is created only from this explicit click handler.
        payload = {
            'user_confirmed': True,
            'title': (image.get('title') if image else self.source_title.text())[:240],
            'url': image.get('url') if image else self.format_url,
            'page_url': image.get('pageUrl') if image else self.format_url,
            'media_type': 'image' if image else ('audio' if output in ('mp3', 'm4a') else 'video'),
            'output_format': 'mp4' if image else output, 'output_dir': folder,
            'max_height': None if image or output in ('mp3', 'm4a') else quality,
            'audio_bitrate': self.bitrate.currentData() if output in ('mp3', 'm4a') else None,
        }
        def complete(_):
            self.download_btn.setEnabled(True)
            self.show_page(2)
            self.refresh()
        self.work(lambda: api('/api/task', payload), complete,
                  lambda error: (self.download_btn.setEnabled(True), self.failure(error)))

    def download_http_file(self):
        address = self.http_url.text().strip()
        folder = self.folder.text().strip()
        if not address.startswith(('http://', 'https://')):
            self.failure('Doğrudan HTTP/HTTPS dosya bağlantısı girin.')
            return
        if not Path(folder).is_dir():
            self.failure('Önce geçerli bir kayıt klasörü seçin.')
            return
        payload = {
            'user_confirmed': True, 'media_type': 'file',
            'url': address, 'output_dir': folder,
            'http_connections': self.http_connections.value(),
        }
        self.work(lambda: api('/api/task', payload),
                  lambda _: (self.http_url.clear(), self.refresh()),
                  self.failure)

    def move_pending(self, direction):
        selected=self.active_list.currentItem()
        if selected is None:
            self.failure('Önce bekleyen bir görevi seçin.')
            return
        task=selected.data(Qt.ItemDataRole.UserRole) or {}
        if task.get('status')!='pending':
            self.failure('Yalnızca bekleyen görevlerin sırası değiştirilebilir.')
            return
        task_id=task.get('id')
        if task_id and direction in ('up','down'):
            self.work(lambda: api('/api/task/'+task_id+'/move',
                                  {'user_confirmed':True,'direction':direction}),
                      lambda _: self.refresh(),self.failure)

    def pause_http(self):
        selected = self.active_list.currentItem()
        if not selected:
            return
        task = selected.data(Qt.ItemDataRole.UserRole) or {}
        if task.get('media_type') != 'file':
            self.failure('Gerçek duraklatma yalnızca HTTP dosya aktarımlarında destekleniyor.')
            return
        task_id = task.get('id')
        if task_id:
            self.work(lambda: api('/api/task/' + task_id + '/pause',
                                  {'user_confirmed': True}),
                      lambda _: self.refresh(), self.failure)

    def cancel(self):
        selected = self.active_list.currentItem()
        if selected:
            task = selected.data(Qt.ItemDataRole.UserRole) or {}
            task_id = task.get('id')
            if task_id:
                self.work(lambda: api('/api/task/' + task_id + '/cancel', {}), lambda _: self.refresh())

    def open_browser(self, name):
        self.work(lambda: open_browser_extensions(name), lambda _: None)

    def resume_interrupted(self):
        selected = self.active_list.currentItem()
        if not selected:
            return
        task = selected.data(Qt.ItemDataRole.UserRole) or {}
        if task.get('status') not in ('awaiting_confirmation', 'paused'):
            self.failure('Bu görev yeniden başlatma onayı beklemiyor.')
            return
        task_id = task.get('id')
        if task_id:
            self.work(lambda: api('/api/task/' + task_id + '/resume',
                                  dict(user_confirmed=True)), lambda _: self.refresh())

    def retry_task(self):
        selected = self.history_list.currentItem()
        if selected is None:
            return
        task = selected.data(Qt.ItemDataRole.UserRole) or {}
        if task.get('status') not in ('failed', 'cancelled'):
            self.failure('Yalnızca başarısız veya iptal edilmiş görev yeniden denenebilir.')
            return
        folder = task.get('output_dir') or self.folder.text().strip()
        if not Path(folder).is_dir():
            self.failure('Önce geçerli bir kayıt klasörü belirleyin.')
            return
        # A retry is a NEW explicitly approved task, not a resume of a failed task.
        payload = dict(user_confirmed=True, url=task.get('url'),
                       title=task.get('title'),
                       page_url=task.get('page_url'),
                       media_type=task.get('media_type', 'video'),
                       output_dir=folder, format_spec=task.get('format_spec'),
                       output_format=task.get('output_format') or 'mp4',
                       max_height=task.get('max_height'),
                       audio_bitrate=task.get('audio_bitrate'),
                       file_name=task.get('file_name'),
                       http_connections=task.get('http_connections') or 4)
        self.work(lambda: api('/api/task', payload), lambda _: (self.show_page(2), self.refresh()))

    def open_output_folder(self):
        selected = self.history_list.currentItem()
        if selected is None:
            return
        task = selected.data(Qt.ItemDataRole.UserRole) or {}
        path = Path(str(task.get('output_file') or ''))
        if not path.is_file():
            self.failure('İndirilen dosya artık bulunmuyor.')
            return
        if sys.platform == 'win32':
            os.startfile(str(path.parent))
        else:
            self.failure('Klasörü açma Windows üzerinde kullanılabilir.')

    def open_output_file(self):
        selected = self.history_list.currentItem()
        if selected is None:
            return
        task = selected.data(Qt.ItemDataRole.UserRole) or {}
        path = Path(str(task.get('output_file') or ''))
        if not path.is_file():
            self.failure('İndirilen dosya artık bulunmuyor.')
            return
        if sys.platform == 'win32':
            os.startfile(str(path))
        else:
            self.failure('Dosya açma yalnızca Windows üzerinde kullanılabilir.')

    def pair(self, name, extension_id):
        def complete(_):
            self.settings[name.lower() + '_id'] = extension_id
            settings_save(self.settings)
            QMessageBox.information(self, 'Kapcatch', name + ' bağlantısı kaydedildi; eklentiyi yenileyin.')
        self.work(lambda: browser_pair(name, extension_id), complete)

    def refresh(self):
        if self._closing or self._refresh_inflight:
            return
        # Never stack another batch on top of an unfinished API poll.
        self._refresh_inflight = 3

        def schedule_refresh(action, success, failure):
            def complete(result):
                try:
                    success(result)
                finally:
                    self._refresh_inflight = max(0, self._refresh_inflight - 1)
            def failed(error):
                try:
                    failure(error)
                finally:
                    self._refresh_inflight = max(0, self._refresh_inflight - 1)
            self.work(action, complete, failed)

        def check_health():
            health = api('/api/health')
            try:
                api('/api/media')
                health['media_sync'] = True
            except Exception:
                health['media_sync'] = False
            return health
        def show_health(data):
            if not data.get('media_sync'):
                self.status.setText('● Eski motor · medya eşitleme desteklenmiyor')
            else:
                self.status.setText('● Motor bağlı · ' + str(data.get('version', '')))
        schedule_refresh(check_health, show_health,
                         lambda _: self.status.setText('● Motor bağlantısı yok'))
        def media_done(data):
            items = data.get('items', [])
            signature = json.dumps(items, sort_keys=True, ensure_ascii=False)
            if signature == self._media_signature:
                return
            self._media_signature = signature
            self.media = items
            self.draw_media()
        schedule_refresh(lambda: api('/api/media'), media_done, lambda _: None)

        def tasks_done(tasks):
            if not isinstance(tasks, list):
                return
            signature = json.dumps(tasks, sort_keys=True, ensure_ascii=False)
            if signature == self._tasks_signature:
                return
            self._tasks_signature = signature
            old_active = self.active_list.currentItem()
            old_history = self.history_list.currentItem()
            active_id = (old_active.data(Qt.ItemDataRole.UserRole) or {}).get('id') if old_active else None
            history_id = (old_history.data(Qt.ItemDataRole.UserRole) or {}).get('id') if old_history else None
            self.active_list.clear()
            self.history_list.clear()
            active = completed = failed = 0
            first_progress = 0
            unknown_progress = False
            for task in tasks:
                state = task.get('status')
                percent = task.get('progress')
                pct = f"{round(percent)}%" if isinstance(percent, (int, float)) else "—"
                speed = str(task.get('speed') or '')
                eta = str(task.get('eta') or '')
                size = ''
                received = task.get('bytes_received')
                total = task.get('total_bytes')
                if isinstance(received, int) and received >= 0:
                    size = f" · {received / 1048576:.1f} MiB"
                    if isinstance(total, int) and total > 0:
                        size += f" / {total / 1048576:.1f} MiB"
                entry = QListWidgetItem(str(task.get('url') or 'Medya')[:120])
                entry.setData(Qt.ItemDataRole.UserRole, task)
                entry.setToolTip(str(task.get('error') or task.get('message') or '')[:400])
                terminal = state in ('completed', 'cancelled', 'failed')
                entry.setSizeHint(QSize(0, 78 if terminal else 99))
                target = self.history_list if terminal else self.active_list
                target.addItem(entry)
                target.setItemWidget(entry, TaskCard(task, show_progress=not terminal))
                if task.get('id') == (history_id if terminal else active_id):
                    target.setCurrentItem(entry)
                if terminal:
                    completed += state == 'completed'
                    failed += state == 'failed'
                else:
                    active += 1
                    if isinstance(percent, (int, float)):
                        first_progress = int(percent)
                    elif state == 'downloading':
                        unknown_progress = True
            self.progress.setRange(0, 0 if unknown_progress else 100)
            if not unknown_progress:
                self.progress.setValue(first_progress)
            self.counter.setText(f'Aktif: {active}   ·   Tamamlanan: {completed}   ·   Başarısız: {failed}')
        schedule_refresh(lambda: api('/api/tasks'), tasks_done, lambda _: None)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName('Kapcatch')
    window = Kapcatch()
    window.show()
    selected = [name for name, flag in (('Chrome', '--setup-chrome'),
                                        ('Edge', '--setup-edge')) if flag in sys.argv]
    if selected:
        window.show_page(4)
        # The installer may open extension pages, but Chrome/Edge must ask
        # the user before enabling an unpacked extension.
        for index, browser in enumerate(selected):
            QTimer.singleShot(800 + index * 600,
                              lambda name=browser: window.open_browser(name))
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
