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

from PySide6.QtCore import QUrl, QObject, QRunnable, QThreadPool, QTimer, Qt, Signal, QSize, Slot, QFileInfo
from PySide6.QtGui import QDesktopServices, QIcon, QPixmap, QPainter, QPen, QColor, QPalette
from media_cards import MediaCard, fetch_thumbnail, safe_thumbnail_url
from verified_updates import check_update, stage_installer, verify_staged_installer
from app_version import installed_version
from task_cards import TaskCard
from batch_cards import BatchCard
from visible_checkbox import VisibleCheckBox
from platform_icons import platform_icon
from platform_catalog import PLATFORM_GROUPS, official_platform_url
from navigation_icons import navigation_icon
from settings_icons import settings_icon
from url_paste import BatchUrlTextEdit
from installation_doctor import installation_report
from engine_updates import check_yt_dlp_release, install_yt_dlp_sidecar, remove_yt_dlp_sidecar
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QTextEdit, QCheckBox,
    QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget, QProgressBar, QSpinBox, QTabBar, QPlainTextEdit, QFileIconProvider,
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
QMainWindow, QWidget#root, QWidget#contentPane, QWidget#pageContent,
QStackedWidget#pages, QScrollArea#pageScroll, QWidget#pageViewport {
 background:#0b1220; color:#edf3ff; }
QScrollArea#pageScroll { border:0; }
QScrollBar:vertical { background:#19283f; width:17px; margin:0; border:1px solid #30415d; border-radius:8px; }
QScrollBar::handle:vertical { background:#6882ab; border-radius:7px; min-height:48px; margin:1px; }
QScrollBar::handle:vertical:hover, QScrollBar::handle:vertical:pressed { background:#91add8; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; border:0; }
QScrollBar:horizontal { background:#19283f; height:17px; margin:0; border:1px solid #30415d; border-radius:8px; }
QScrollBar::handle:horizontal { background:#6882ab; border-radius:7px; min-width:48px; margin:1px; }
QScrollBar::handle:horizontal:hover, QScrollBar::handle:horizontal:pressed { background:#91add8; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width:0; border:0; }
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
QLineEdit,QComboBox,QSpinBox,QListWidget,QPlainTextEdit,QTextEdit { background:#0e192a; border:1px solid #405270;
 border-radius:8px; padding:8px; color:#f5f8ff; selection-background-color:#4e71e9; }
QPushButton { background:#293b57; border:1px solid #405474; border-radius:9px;
 color:#f3f7ff; padding:9px 12px; }
QPushButton:hover { background:#365277; }
QPushButton:pressed { background:#122844; border:2px solid #a3bbff; padding:8px 11px; }
QPushButton#primary:hover { background:#6683ff; }
QPushButton#primary:pressed { background:#2948c4; border:2px solid #d4ddff; padding:8px 11px; }
QPushButton#nav:pressed { background:#274a9d; border:0; padding:11px 10px; }
QPushButton#shortcut:pressed { background:#142c54; border:2px solid #91aeff; }
QPushButton:focus { border:2px solid #9cb9ff; padding:8px 11px; }
QPushButton:disabled:pressed { background:#1b293d; border:1px solid #334561; }
QPushButton:disabled { color:#9aaecb; background:#1b293d; border-color:#334561; }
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
QPushButton#nav { background:transparent; color:#d8e5fb; border:0;
 border-radius:9px; text-align:left; padding:11px 10px; min-height:20px; }
QPushButton#nav:hover:!checked { background:#293c5b; color:#ffffff; }
QPushButton#nav:checked { background:#345cbb; color:#ffffff; border:0; font-weight:600; padding:11px 10px; }
QPushButton#nav:checked:hover { background:#406ed0; color:#ffffff; border:0; padding:11px 10px; }
QPushButton#nav:checked:pressed { background:#274a9d; color:#ffffff; border:0; padding:11px 10px; }
QPushButton#nav:focus:!checked { border:2px solid #9cb9ff; padding:9px 8px; }
QPushButton#nav:checked:focus { border:0; padding:11px 10px; outline:0px; }
QPushButton#shortcut { background:#203353; border:1px solid #3a5279; padding:12px 16px; }
QProgressBar { border:0; border-radius:5px; background:#314058; height:8px; color:transparent; }
QProgressBar::chunk { background:#5779ff; border-radius:5px; }
QListWidget::item { border-radius:12px; margin:3px; border:0; }
QListWidget#activeDownloads, QListWidget#recentDownloadResults { outline:0; }
QListWidget#activeDownloads::item:focus, QListWidget#recentDownloadResults::item:focus { outline:0; border:0; }
QListWidget::item:selected { background:#2c4069; }
QTabBar#batchPlatforms::tab { background:#223451; color:#e8efff; border:1px solid #405474;
 border-radius:9px; padding:9px 13px; margin-right:6px; }
QTabBar#batchPlatforms::tab:selected { background:#4c6af3; color:white; font-weight:600; }
QPlainTextEdit#batchUrls { background:#14233a; color:#c7d7ef; border:1px solid #405474;
 border-radius:9px; padding:7px; }
QWidget#mediaCard { background:transparent; }
QLabel#thumb { background:#233653; border:1px solid #3c5477; border-radius:9px; font-size:21pt; }
QLabel#mediaTitle { color:#edf3ff; }
QLabel#mediaMeta { color:#acbedb; }
QLabel#taskTitle { color:#edf3ff; font-weight:600; }
QLabel#taskState,QLabel#taskMeta { color:#acbedb; }
QCheckBox { color:#edf3ff; spacing:8px; background:transparent; }
QCheckBox::indicator { width:21px; height:21px; }
QCheckBox:disabled { color:#9aaecb; }
QSpinBox { min-width:96px; min-height:24px; padding-right:26px; }
QSpinBox::up-button, QSpinBox::down-button { width:20px; border-left:1px solid #405270; background:#293b57; }
QSpinBox::up-arrow, QSpinBox::down-arrow { width:8px; height:8px; }
QLabel:disabled { color:#9aaecb; }
QListWidget::item:disabled { color:#9aaecb; }

QTabBar#settingsTabs::tab { background:#243653; color:#dce8fc; border:1px solid #405474;
 border-radius:9px; padding:11px 9px; margin-right:5px; min-width:80px; }
QTabBar#settingsTabs::tab:selected { background:#4c6af3; color:white; font-weight:600; }
QTabBar#settingsTabs::tab:hover:!selected { background:#304665; }
QPushButton[clickFeedback="true"] { background:#38588b; border:2px solid #b4caff; color:#ffffff; padding:8px 11px; }
QPushButton#primary[clickFeedback="true"] { background:#2444b3; border:2px solid #dfebff; }
QPushButton#nav[clickFeedback="true"] { background:#304c89; border:0; padding:11px 10px; }
QPushButton#nav:checked[clickFeedback="true"] { background:#274a9d; color:#ffffff; border:0; padding:11px 10px; }
QPushButton#shortcut[clickFeedback="true"] { background:#345487; border:2px solid #b4caff; padding:11px 15px; }
QTabBar#batchPlatforms::tab:pressed, QTabBar#settingsTabs::tab:pressed { background:#294ab2; color:white; }
QWidget#settingsPanel { background:transparent; }
"""


LIGHT_STYLE = """
QMainWindow, QWidget#root, QWidget#contentPane, QWidget#pageContent,
QStackedWidget#pages, QScrollArea#pageScroll, QWidget#pageViewport {
 background:#f6f8fc; color:#152238; }
QScrollArea#pageScroll { border:0; }
QScrollBar:vertical { background:#e4ebf5; width:17px; margin:0; border:1px solid #cbd6e5; border-radius:8px; }
QScrollBar::handle:vertical { background:#8098b8; border-radius:7px; min-height:48px; margin:1px; }
QScrollBar::handle:vertical:hover, QScrollBar::handle:vertical:pressed { background:#516e96; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; border:0; }
QScrollBar:horizontal { background:#e4ebf5; height:17px; margin:0; border:1px solid #cbd6e5; border-radius:8px; }
QScrollBar::handle:horizontal { background:#8098b8; border-radius:7px; min-width:48px; margin:1px; }
QScrollBar::handle:horizontal:hover, QScrollBar::handle:horizontal:pressed { background:#516e96; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width:0; border:0; }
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
QLineEdit,QComboBox,QSpinBox,QListWidget,QPlainTextEdit,QTextEdit { background:#fff; border:1px solid #cbd6e5;
 border-radius:8px; padding:8px; color:#172339; selection-background-color:#4e71e9; }
QPushButton { background:#e4ebf5; border:1px solid #cbd6e5; border-radius:9px;
 color:#172339; padding:9px 12px; }
QPushButton:hover { background:#d4e0f0; }
QPushButton:pressed { background:#a9c3e7; border:2px solid #315ced; padding:8px 11px; }
QPushButton#primary:hover { background:#385be8; }
QPushButton#primary:pressed { background:#2342b7; border:2px solid #172f89; padding:8px 11px; }
QPushButton#nav:pressed { background:#1b3f99; color:white; border:0; padding:11px 10px; }
QPushButton#shortcut:pressed { background:#bbceeb; border:2px solid #315ced; }
QPushButton:focus { border:2px solid #315ced; padding:8px 11px; }
QPushButton:disabled:pressed { background:#edf1f7; border:1px solid #d5dfed; }
QPushButton:disabled { color:#687a94; background:#edf1f7; border-color:#d5dfed; }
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
QPushButton#nav { background:transparent; color:#243a5a; border:0;
 border-radius:9px; text-align:left; padding:11px 10px; min-height:20px; }
QPushButton#nav:hover:!checked { background:#d5e2f7; color:#152c55; }
QPushButton#nav:checked { background:#2455c7; color:#ffffff; border:0; font-weight:600; padding:11px 10px; }
QPushButton#nav:checked:hover { background:#3569db; color:#ffffff; border:0; padding:11px 10px; }
QPushButton#nav:checked:pressed { background:#1b3f99; color:#ffffff; border:0; padding:11px 10px; }
QPushButton#nav:focus:!checked { border:2px solid #315ced; padding:9px 8px; }
QPushButton#nav:checked:focus { border:0; padding:11px 10px; outline:0px; }
QPushButton#shortcut { background:#edf3fc; border:1px solid #cdd9e9; padding:12px 16px; }
QProgressBar { border:0; border-radius:5px; background:#e5ecf5; height:8px; color:transparent; }
QProgressBar::chunk { background:#5779ff; border-radius:5px; }
QListWidget::item { border-radius:12px; margin:3px; border:0; }
QListWidget#activeDownloads, QListWidget#recentDownloadResults { outline:0; }
QListWidget#activeDownloads::item:focus, QListWidget#recentDownloadResults::item:focus { outline:0; border:0; }
QListWidget::item:selected { background:#dce6fa; }
QTabBar#batchPlatforms::tab { background:#edf3fc; color:#172339; border:1px solid #cbd6e5;
 border-radius:9px; padding:9px 13px; margin-right:6px; }
QTabBar#batchPlatforms::tab:selected { background:#4c6af3; color:white; font-weight:600; }
QPlainTextEdit#batchUrls { background:#f8faff; color:#334562; border:1px solid #cbd6e5;
 border-radius:9px; padding:7px; }
QWidget#mediaCard { background:transparent; }
QLabel#thumb { background:#edf2f9; border:1px solid #cdd9e9; border-radius:9px; font-size:21pt; }
QLabel#mediaTitle { color:#14213a; }
QLabel#mediaMeta { color:#52617a; }
QLabel#taskTitle { color:#152238; font-weight:600; }
QLabel#taskState,QLabel#taskMeta { color:#52617a; }
QCheckBox { color:#152238; spacing:8px; background:transparent; }
QCheckBox::indicator { width:21px; height:21px; }
QCheckBox:disabled { color:#687a94; }
QSpinBox { min-width:96px; min-height:24px; padding-right:26px; }
QSpinBox::up-button, QSpinBox::down-button { width:20px; border-left:1px solid #cbd6e5; background:#e4ebf5; }
QSpinBox::up-arrow, QSpinBox::down-arrow { width:8px; height:8px; }
QLabel:disabled { color:#687a94; }
QListWidget::item:disabled { color:#687a94; }

QTabBar#settingsTabs::tab { background:#edf2fa; color:#233655; border:1px solid #cbd6e5;
 border-radius:9px; padding:11px 9px; margin-right:5px; min-width:80px; }
QTabBar#settingsTabs::tab:selected { background:#4c6af3; color:white; font-weight:600; }
QTabBar#settingsTabs::tab:hover:!selected { background:#dce7f7; }
QPushButton[clickFeedback="true"] { background:#bbd1fc; border:2px solid #2755ca; color:#102754; padding:8px 11px; }
QPushButton#primary[clickFeedback="true"] { background:#2444b3; color:white; border:2px solid #132b87; }
QPushButton#nav[clickFeedback="true"] { background:#b6cafa; border:0; padding:11px 10px; }
QPushButton#nav:checked[clickFeedback="true"] { background:#1b3f99; color:#ffffff; border:0; padding:11px 10px; }
QPushButton#shortcut[clickFeedback="true"] { background:#c2d6f9; border:2px solid #315ced; padding:11px 15px; }
QTabBar#batchPlatforms::tab:pressed, QTabBar#settingsTabs::tab:pressed { background:#315bdb; color:white; }
QWidget#settingsPanel { background:transparent; }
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


# The Windows executable supplies the genuine installed browser logo.
# Native Messaging shares the Chrome registry for Chromium forks on Windows;
# Opera's documented compatibility also uses the Chrome host registration.
BROWSER_BINARIES = {
    'Chrome': ('Google/Chrome/Application/chrome.exe',),
    'Edge': ('Microsoft/Edge/Application/msedge.exe',),
    'Brave': ('BraveSoftware/Brave-Browser/Application/brave.exe',),
    'Vivaldi': ('Vivaldi/Application/vivaldi.exe',),
    'Opera': ('Programs/Opera/launcher.exe', 'Opera/launcher.exe'),
    'Opera GX': ('Programs/Opera GX/launcher.exe', 'Opera GX/launcher.exe'),
}
BROWSER_REGISTRY = {
    'Chrome': r'Google\Chrome',
    'Edge': r'Microsoft\Edge',
    'Brave': r'Google\Chrome',
    'Vivaldi': r'Google\Chrome',
    'Opera': r'Google\Chrome',
    'Opera GX': r'Google\Chrome',
}


def browser_executable(browser):
    paths = BROWSER_BINARIES.get(browser)
    if paths is None:
        raise ValueError('Desteklenmeyen tarayıcı')
    bases = [os.environ.get('LOCALAPPDATA'), os.environ.get('PROGRAMFILES'),
             os.environ.get('PROGRAMFILES(X86)')]
    for base in bases:
        if base:
            for relative in paths:
                candidate = Path(base) / relative
                if candidate.is_file():
                    return candidate
    return None


def browser_display_icon(browser):
    executable = browser_executable(browser)
    if executable:
        return QFileIconProvider().icon(QFileInfo(str(executable)))
    return QIcon()  # No substitute pretending to be an official brand logo.


def open_browser_extensions(browser):
    binary = browser_executable(browser)
    if not binary:
        raise RuntimeError(browser + ' bilgisayarda bulunamadı')
    page = 'edge://extensions/' if browser == 'Edge' else ('opera://extensions/' if browser.startswith('Opera') else 'chrome://extensions/')
    subprocess.Popen([str(binary), page], stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))


def browser_pair(browser, extension_id):
    import winreg
    if browser not in BROWSER_REGISTRY or not EXT_ID.fullmatch(extension_id):
        raise ValueError('Geçersiz tarayıcı veya eklenti kimliği')
    if not browser_executable(browser):
        raise RuntimeError(browser + ' bilgisayarda kurulu değil')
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
    # Atomic replacement prevents a partially written native-host manifest.
    manifest = json.dumps({
        'name': 'com.prism.manager', 'description': 'Kapcatch native host',
        'path': str(NATIVE), 'type': 'stdio', 'allowed_origins': sorted(origins),
    }, indent=2)
    temporary = target.with_suffix('.json.tmp')
    try:
        temporary.write_text(manifest, encoding='utf-8')
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    vendor = BROWSER_REGISTRY[browser]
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


class FeedbackButton(QPushButton):
    """Visual click acknowledgement for all desktop actions; no change to dispatch."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._feedback_timer = QTimer(self)
        self._feedback_timer.setSingleShot(True)
        self._feedback_timer.timeout.connect(self._clear_feedback)
        self.clicked.connect(self._flash_feedback)

    def _flash_feedback(self, *_):
        if not self.isEnabled():
            return
        self._feedback_timer.stop()
        self.setProperty('clickFeedback', True)
        self._refresh_feedback_style()
        self._feedback_timer.start(240)

    def _clear_feedback(self):
        self.setProperty('clickFeedback', False)
        self._refresh_feedback_style()

    def _refresh_feedback_style(self):
        # Dynamic properties require a style refresh; avoid modifying global QSS.
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()


class SoftComboBox(QComboBox):
    """Soft anti-aliased chevron instead of the platform's sharp arrow."""

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        light = bool(self.property('lightTheme'))
        # A shaded, separated arrow affordance makes a dropdown recognizable.
        painter.fillRect(self.width() - 34, 2, 32, max(0, self.height() - 4),
                         QColor('#e1eaff' if light else '#293e61'))
        painter.setPen(QPen(QColor('#bdcce4' if light else '#425778'), 1))
        painter.drawLine(self.width() - 35, 5, self.width() - 35, self.height() - 5)
        color = QColor('#254fb9' if light else '#d9e7ff')
        if not self.isEnabled():
            color.setAlpha(110)
        pen = QPen(color, 2.5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        center_x = self.width() - 19
        center_y = self.height() / 2
        from PySide6.QtCore import QPointF
        painter.drawLine(QPointF(center_x - 5, center_y - 2.5),
                         QPointF(center_x, center_y + 3))
        painter.drawLine(QPointF(center_x, center_y + 3),
                         QPointF(center_x + 5, center_y - 2.5))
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
        self.names = ['Ana Sayfa', 'Medyalar', 'Toplu İndirme', 'İndirmeler', 'Geçmiş', 'Tarayıcılar', 'Platformlar', 'Ayarlar']
        self.buttons = []
        for index, name in enumerate(self.names):
            button = FeedbackButton(name)
            button.setIcon(navigation_icon(name, light=self.settings.get('theme') == 'light', selected=False))
            button.setIconSize(QSize(19, 19))
            button.setObjectName('nav')
            button.setCheckable(True)
            button.clicked.connect(lambda _, i=index: self.show_page(i))
            nav.addWidget(button)
            self.buttons.append(button)
        nav.addStretch()
        nav.addWidget(label('Kapcatch 0.4 • ' + ('Kaynak testi' if SOURCE_MODE else 'Windows'), 'muted'))
        horizontal.addWidget(sidebar)
        center = QWidget()
        center.setObjectName('contentPane')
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
        self.stack.setObjectName('pages')
        layout.addWidget(self.stack, 1)
        horizontal.addWidget(center, 1)
        self.make_home()
        self.make_media()
        self.make_batch()
        self.make_downloads()
        self.make_history()
        self.make_browsers()
        self.make_platforms()
        self.make_settings()

    def page(self):
        """Each page scrolls vertically at 800×600 rather than clipping controls."""
        scroll = QScrollArea()
        scroll.setObjectName('pageScroll')
        scroll.viewport().setObjectName('pageViewport')
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        widget = QWidget()
        widget.setObjectName('pageContent')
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
            button.setIcon(navigation_icon(self.names[i],
                light=self.settings.get('theme') == 'light', selected=i == index))
        if index in (1, 3, 4):
            self.refresh()

    def make_home(self):
        area = self.page()
        area.addWidget(label('Bağlantıyı ekleyin, kalitesini seçin ve indirin.', 'muted'))
        frame, form = card('Yeni indirme')
        row = QHBoxLayout()
        self.url = QLineEdit()
        self.url.setPlaceholderText('https://x.com/... veya başka bir medya bağlantısı')
        self.url.textChanged.connect(self.invalidate_analysis)
        self.inspect_btn = FeedbackButton('Analiz et')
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
        browse = FeedbackButton('Klasör seç')
        browse.clicked.connect(self.pick_folder)
        row.addWidget(self.folder, 1)
        row.addWidget(browse)
        form.addLayout(row)
        self.download_btn = FeedbackButton('↓ İndir')
        self.download_btn.setObjectName('primary')
        self.download_btn.setEnabled(False)
        self.download_btn.clicked.connect(self.download)
        form.addWidget(self.download_btn, alignment=Qt.AlignmentFlag.AlignRight)
        area.addWidget(frame)
        summary, summary_layout = card('İndirme durumu')
        self.counter = label('İndirme görevleri yükleniyor...', 'muted')
        summary_layout.addWidget(self.counter)
        shortcuts = QHBoxLayout()
        media_shortcut = FeedbackButton('▧  Algılanan medyalar')
        media_shortcut.setObjectName('shortcut')
        media_shortcut.clicked.connect(lambda: self.show_page(1))
        downloads_shortcut = FeedbackButton('↓  İndirme kuyruğu')
        downloads_shortcut.setObjectName('shortcut')
        downloads_shortcut.clicked.connect(lambda: self.show_page(3))
        shortcuts.addWidget(media_shortcut)
        shortcuts.addWidget(downloads_shortcut)
        shortcuts.addStretch()
        summary_layout.addLayout(shortcuts)
        area.addWidget(summary)
        area.addStretch()

    def make_batch(self):
        area = self.page()
        area.addWidget(label('Bağlantıları analiz edin; medya indirmesi yalnızca onayınızdan sonra kuyruğa alınır.', 'muted'))
        form, layout = card('Çoklu bağlantı analizi')
        self.batch_text = BatchUrlTextEdit()
        self.batch_text.setPlaceholderText('Bağlantıları yapıştırın (başlık değil URL). Satır, virgül veya boşluk kullanabilirsiniz.')
        self.batch_text.setMinimumHeight(105)
        self.batch_text.setMaximumHeight(170)
        self.batch_text.textChanged.connect(self.invalidate_batch)
        layout.addWidget(self.batch_text)
        controls = QHBoxLayout()
        self.batch_playlist = VisibleCheckBox('Oynatma listelerini aç (en fazla 50 öğe)')
        self.batch_playlist.require_full_label()
        self.batch_playlist.toggled.connect(self.invalidate_batch)
        self.batch_analyze_btn = FeedbackButton('Bağlantıları analiz et')
        self.batch_analyze_btn.setObjectName('primary')
        self.batch_analyze_btn.clicked.connect(self.analyze_batch)
        controls.addWidget(self.batch_playlist)
        controls.addStretch()
        controls.addWidget(self.batch_analyze_btn)
        layout.addLayout(controls)
        area.addWidget(form)
        # Tabs filter already analyzed cards; they do not re-analyze or create downloads.
        # A compact, scrollable tab bar is usable in narrower Windows windows.
        self.batch_tabs = QTabBar()
        self.batch_tabs.setObjectName('batchPlatforms')
        self.batch_tabs.setExpanding(False)
        self.batch_tabs.setUsesScrollButtons(True)
        self.batch_tabs.setDrawBase(False)
        self.batch_tabs.addTab(platform_icon('all'), 'Tümü')
        self.batch_tabs.setTabData(0, 'all')
        self.batch_tabs.currentChanged.connect(self.filter_batch_platform)
        area.addWidget(self.batch_tabs)
        self.batch_urls = QPlainTextEdit()
        self.batch_urls.setObjectName('batchUrls')
        self.batch_urls.setReadOnly(True)
        self.batch_urls.setMaximumHeight(92)
        self.batch_urls.setPlaceholderText('Analiz edilen platform bağlantıları burada görünecek.')
        self.batch_urls.setVisible(False)
        area.addWidget(self.batch_urls)
        self.batch_status = label('En fazla 30 bağlantı. Analiz sırasında indirme başlamaz.', 'muted')
        area.addWidget(self.batch_status)
        selection = QHBoxLayout()
        select_all = FeedbackButton('Tümünü seç')
        select_all.clicked.connect(lambda: [c.check.setChecked(True) for c in self.batch_cards if c.isVisible() and c.check.isEnabled()])
        select_none = FeedbackButton('Seçimi kaldır')
        select_none.clicked.connect(lambda: [c.check.setChecked(False) for c in self.batch_cards if c.isVisible()])
        selection.addWidget(select_all)
        selection.addWidget(select_none)
        selection.addStretch()
        area.addLayout(selection)
        self.batch_card_layout = QVBoxLayout()
        area.addLayout(self.batch_card_layout)
        self.batch_cards = []
        self.batch_enqueue_btn = FeedbackButton('Seçilenleri kuyruğa ekle')
        self.batch_enqueue_btn.setObjectName('primary')
        self.batch_enqueue_btn.setEnabled(False)
        self.batch_enqueue_btn.clicked.connect(self.enqueue_batch)
        # One common output folder for every selected card; individual quality
        # and format choices remain on each card.
        batch_actions = QHBoxLayout()
        batch_actions.addWidget(label('Kayıt klasörü'))
        self.batch_folder = QLineEdit(self.folder.text())
        self.batch_folder.setObjectName('batchFolder')
        self.batch_folder.setPlaceholderText('Seçilen medyaların kaydedileceği klasör')
        batch_actions.addWidget(self.batch_folder, 1)
        batch_browse = FeedbackButton('Klasör seç')
        batch_browse.clicked.connect(self.pick_batch_folder)
        batch_actions.addWidget(batch_browse)
        batch_actions.addWidget(self.batch_enqueue_btn)
        area.addLayout(batch_actions)
        area.addStretch()

    def rebuild_batch_platforms(self):
        """Show only encountered networks; preserve card selections across tabs."""
        from batch_platform_tabs import platform_group, platform_tab_label, PLATFORM_ORDER
        previous = self.batch_tabs.tabData(self.batch_tabs.currentIndex())
        groups = {platform_group(card.item) for card in self.batch_cards}
        self.batch_tabs.blockSignals(True)
        while self.batch_tabs.count():
            self.batch_tabs.removeTab(0)
        keys = ['all', *[key for key in PLATFORM_ORDER if key in groups]]
        for key in keys:
            count = len(self.batch_cards) if key == 'all' else sum(
                platform_group(card.item) == key for card in self.batch_cards)
            index = self.batch_tabs.addTab(platform_icon(key), f'{platform_tab_label(key)}  {count}')
            self.batch_tabs.setTabData(index, key)
        active = keys.index(previous) if previous in keys else 0
        self.batch_tabs.setCurrentIndex(active)
        self.batch_tabs.blockSignals(False)
        self.filter_batch_platform(active)

    def filter_batch_platform(self, index):
        if index < 0:
            return
        from batch_platform_tabs import platform_group
        key = self.batch_tabs.tabData(index)
        links = []
        for widget in self.batch_cards:
            visible = key == 'all' or platform_group(widget.item) == key
            widget.setVisible(visible)
            if visible and widget.item.get('url'):
                links.append(widget.item['url'])
        self.batch_urls.setVisible(bool(links))
        self.batch_urls.setPlainText('\n'.join(dict.fromkeys(links)))

    def invalidate_batch(self):
        self.batch_revision = getattr(self, "batch_revision", 0) + 1
        self.batch_enqueue_btn.setEnabled(False)
        for widget in self.batch_cards:
            widget.check.setEnabled(False)
        self.batch_status.setText('Bağlantılar değişti; yeniden analiz edin.')

    def analyze_batch(self):
        content = self.batch_text.toPlainText().strip()
        if not content:
            self.failure('En az bir medya bağlantısı girin.')
            return
        if not re.search(r'https?://', content, flags=re.IGNORECASE):
            self.batch_status.setText('Bağlantı bulunamadı. Videonun adresini kopyalayıp yapıştırın (başlığını değil).')
            return
        self.batch_analyze_btn.setEnabled(False)
        self.batch_enqueue_btn.setEnabled(False)
        self.batch_status.setText('İçerikler indirilmeksizin analiz ediliyor…')
        revision = getattr(self, "batch_revision", 0)
        playlist = self.batch_playlist.isChecked()
        def done(data):
            if revision != getattr(self, "batch_revision", 0):
                self.batch_analyze_btn.setEnabled(True)
                return
            self.batch_analyze_btn.setEnabled(True)
            while self.batch_card_layout.count():
                obj = self.batch_card_layout.takeAt(0)
                if obj.widget():
                    obj.widget().deleteLater()
            self.batch_cards = []
            items = list(data.get('items', [])) + list(data.get('errors', []))
            for item in items:
                widget = BatchCard(item, self.folder.text())
                widget.check.set_light_theme(self.settings.get('theme') == 'light')
                self.batch_cards.append(widget)
                self.batch_card_layout.addWidget(widget)
                thumbnail = safe_thumbnail_url(item.get('thumbnail'))
                if thumbnail:
                    self.work(lambda address=thumbnail: fetch_thumbnail(address),
                              lambda image, target=widget: target.apply_thumbnail(image)
                              if target in self.batch_cards else None,
                              lambda error: None, pool=self.thumb_pool)
            self.rebuild_batch_platforms()
            valid = sum('error' not in x for x in items)
            self.batch_enqueue_btn.setEnabled(bool(valid))
            self.batch_status.setText(f'{valid} içerik bulundu; {len(items)-valid} bağlantı incelenemedi.')
        def failed(error):
            self.batch_analyze_btn.setEnabled(True)
            if revision != getattr(self, "batch_revision", 0):
                return
            self.batch_status.setText('Analiz tamamlanamadı: ' + error[:250])
            self.failure(error)
        self.work(lambda: api('/api/batch/analyze', {
            'text': content, 'playlist': playlist}, timeout=210), done, failed)

    def pick_batch_folder(self):
        selected = QFileDialog.getExistingDirectory(
            self, 'Toplu indirme klasörü', self.batch_folder.text())
        if selected:
            self.batch_folder.setText(selected)

    def enqueue_batch(self):
        try:
            items = [data for widget in self.batch_cards
                     if (data := widget.payload(self.batch_folder.text().strip()))]
        except ValueError as exc:
            self.failure(str(exc))
            return
        if not items:
            self.failure('İndirilecek en az bir içerik seçin.')
            return
        if QMessageBox.question(self, 'Toplu indirme onayı',
                f'{len(items)} medya mevcut indirme kuyruğuna eklensin mi?',
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        self.batch_enqueue_btn.setEnabled(False)
        def done(data):
            self.batch_enqueue_btn.setEnabled(True)
            accepted = len(data.get('accepted', []))
            skipped = len(data.get('skipped', []))
            self.batch_status.setText(f'{accepted} görev kuyruğa alındı; {skipped} tekrar/geçersiz bağlantı atlandı.')
            if accepted:
                self.show_page(3)
                self.refresh()
        def failed(error):
            self.batch_enqueue_btn.setEnabled(True)
            self.failure(error)
        self.work(lambda: api('/api/batch/enqueue', {
            'user_confirmed': True, 'items': items}, timeout=90), done, failed)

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
        self.media_list.setMinimumHeight(120)
        self.media_list.setMaximumHeight(380)
        self.media_list.setFixedHeight(160)
        self.media_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.media_list.setSpacing(6)
        self.media_list.itemDoubleClicked.connect(lambda _: self.use_media())
        layout.addWidget(self.media_list)
        buttons = QHBoxLayout()
        use = FeedbackButton('Seçileni analiz et')
        use.clicked.connect(self.use_media)
        buttons.addWidget(use)
        archive = FeedbackButton('Seçilen görselleri ZIP indir')
        archive.clicked.connect(self.download_image_zip)
        if SOURCE_MODE and not NATIVE.is_file():
            archive.setEnabled(False)
            archive.setToolTip('ZIP indirmesi Native Host EXE oluşturulduktan sonra kullanılabilir')
        buttons.addWidget(archive)
        buttons.addStretch()
        layout.addLayout(buttons)
        area.addWidget(frame)
        area.addStretch()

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
        if not self.media_list.count():
            if self.media:
                self.media_list.addItem('Bu içerik türünde henüz medya yok.')
            else:
                self.media_list.addItem(
                    'Henüz medya algılanmadı. '
                    + ('Kaynak testi ayrı port kullanıyor; tarayıcı eklentisiyle eşitleme için '
                       'Native Host kurulumu gerekli.' if SOURCE_MODE else
                       'Tarayıcı eklentisi bağlantısını kontrol edin.'))
        self.media_list.setFixedHeight(min(380, max(130, self.media_list.count() * 104 + 12)))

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
        area.addWidget(label('Aktif görevleri buradan izleyin ve yönetin.', 'muted'))
        frame, layout = card('İndirme kuyruğu')
        self.empty_downloads = label('Henüz aktif indirme yok. Ana Sayfa veya Toplu İndirme üzerinden görev ekleyebilirsiniz.', 'muted')
        layout.addWidget(self.empty_downloads)
        self.active_list = QListWidget()
        self.active_list.setObjectName('activeDownloads')
        self.active_list.setMinimumHeight(120)
        self.active_list.setMaximumHeight(360)
        self.active_list.setVisible(False)
        layout.addWidget(self.active_list)
        self.recent_results_title = label('Son indirme sonuçları', 'section')
        self.recent_results_title.setVisible(False)
        layout.addWidget(self.recent_results_title)
        self.recent_results = QListWidget()
        self.recent_results.setObjectName('recentDownloadResults')
        self.recent_results.setMinimumHeight(100)
        self.recent_results.setMaximumHeight(320)
        self.recent_results.setVisible(False)
        layout.addWidget(self.recent_results)
        self.active_list.itemSelectionChanged.connect(self.update_queue_actions)
        self.queue_action_hint = label('Görev işlemleri için listeden bir indirme seçin.', 'muted')
        layout.addWidget(self.queue_action_hint)

        # Narrow Windows layouts must not squeeze five actions into one row.
        controls = QVBoxLayout()
        controls.setSpacing(8)
        first_row = QHBoxLayout()
        self.continue_task_button = FeedbackButton('Devam et')
        self.continue_task_button.clicked.connect(self.resume_interrupted)
        first_row.addWidget(self.continue_task_button)
        self.cancel_task_button = FeedbackButton('İptal et')
        self.cancel_task_button.clicked.connect(self.cancel)
        first_row.addWidget(self.cancel_task_button)
        self.pause_http_button = FeedbackButton('HTTP duraklat')
        self.pause_http_button.clicked.connect(self.pause_http)
        first_row.addWidget(self.pause_http_button)
        first_row.addStretch()
        controls.addLayout(first_row)
        second_row = QHBoxLayout()
        self.move_up_button = FeedbackButton('Sırada öne al')
        self.move_up_button.clicked.connect(lambda: self.move_pending('up'))
        second_row.addWidget(self.move_up_button)
        self.move_down_button = FeedbackButton('Sırada geri al')
        self.move_down_button.clicked.connect(lambda: self.move_pending('down'))
        second_row.addWidget(self.move_down_button)
        second_row.addStretch()
        controls.addLayout(second_row)
        layout.addLayout(controls)
        area.addWidget(frame)

        http_frame, http_layout = card('Doğrudan dosya indirme')
        http_layout.addWidget(label('HTTP/HTTPS dosya bağlantıları içindir; sosyal medya videoları için Toplu İndirme bölümünü kullanın.', 'muted'))
        self.http_url = QLineEdit()
        self.http_url.setPlaceholderText('https://ornek.com/dosya.zip')
        http_layout.addWidget(self.http_url)
        http_row = QHBoxLayout()
        http_row.addWidget(label('Bağlantı sayısı (1–8)'))
        self.http_connections = QComboBox()
        self.http_connections.setObjectName('httpConnections')
        for count in (1, 2, 4, 8):
            self.http_connections.addItem(f'{count} bağlantı', count)
        self.http_connections.setCurrentIndex(2)  # Preserve previous default: 4.
        self.http_connections.setToolTip('HTTP Range destekli dosyalar için eşzamanlı bağlantı sayısı')
        self.http_connections.setMinimumWidth(145)
        self.http_connections.setMinimumHeight(40)
        http_row.addWidget(self.http_connections)
        http_row.addStretch()
        http_button = FeedbackButton('HTTP dosyasını indir')
        http_button.setObjectName('primary')
        http_button.clicked.connect(self.download_http_file)
        http_row.addWidget(http_button)
        http_layout.addLayout(http_row)
        area.addWidget(http_frame)
        area.addStretch()
        self.update_queue_actions()

    def update_queue_actions(self):
        selected = self.active_list.currentItem()
        task = selected.data(Qt.ItemDataRole.UserRole) or {} if selected else {}
        status = task.get('status')
        active = bool(selected)
        self.continue_task_button.setEnabled(status in ('awaiting_confirmation', 'paused'))
        self.cancel_task_button.setEnabled(active and status not in ('completed', 'failed', 'cancelled'))
        self.pause_http_button.setEnabled(task.get('media_type') == 'file' and status == 'downloading')
        self.move_up_button.setEnabled(status == 'pending')
        self.move_down_button.setEnabled(status == 'pending')
        self.queue_action_hint.setText('Seçili görev: ' + str(task.get('title') or task.get('url') or '')[:100]
                                       if active else 'Görev işlemleri için listeden bir indirme seçin.')

    def update_queue_layout(self, active_count):
        has_tasks = active_count > 0
        self.empty_downloads.setVisible(not has_tasks and self.recent_results.count() == 0)
        self.active_list.setVisible(has_tasks)
        # Keep the queue compact with a scrollbar for many tasks.
        if has_tasks:
            self.active_list.setFixedHeight(min(360, max(152, active_count * 144 + 8)))
        # Each TaskCard owns its progress bar; do not render a second queue-level bar.
        self.update_queue_actions()

    def make_history(self):
        area = self.page()
        frame, layout = card('Tamamlanan ve başarısız görevler')
        self.history_list = QListWidget()
        self.history_list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.history_list.setMinimumHeight(120)
        self.history_list.setMaximumHeight(380)
        self.history_list.setFixedHeight(140)
        self.history_list.setVisible(False)
        self.empty_history = label('Henüz tamamlanan veya başarısız indirme bulunmuyor.', 'muted')
        layout.addWidget(self.empty_history)
        layout.addWidget(self.history_list)
        actions = QHBoxLayout()
        self.history_retry = FeedbackButton('Seçili görevi yeniden dene')
        self.history_retry.clicked.connect(self.retry_task)
        actions.addWidget(self.history_retry)
        self.history_folder = FeedbackButton('Kayıt klasörünü aç')
        self.history_folder.clicked.connect(self.open_output_folder)
        actions.addWidget(self.history_folder)
        self.history_file = FeedbackButton('Dosyayı aç')
        self.history_file.clicked.connect(self.open_output_file)
        actions.addWidget(self.history_file)
        actions.addStretch()
        layout.addLayout(actions)
        self.history_list.currentItemChanged.connect(lambda *_: self.update_history_actions())
        self.update_history_actions()
        area.addWidget(frame)
        area.addStretch()

    def update_history_actions(self):
        selected = self.history_list.currentItem()
        task = selected.data(Qt.ItemDataRole.UserRole) or {} if selected else {}
        state = task.get('status')
        self.history_retry.setEnabled(state in ('failed', 'cancelled'))
        output = str(task.get('output_file') or '')
        file_exists = bool(output and Path(output).is_file())
        folder = str(task.get('output_dir') or '')
        folder_exists = bool((output and Path(output).parent.is_dir()) or
                             (folder and Path(folder).is_dir()))
        self.history_folder.setEnabled(bool(selected and folder_exists))
        self.history_file.setEnabled(bool(selected and file_exists))

    def make_browsers(self):
        area = self.page()
        frame, layout = card('Tarayıcı bağlantıları')
        layout.addWidget(label('Eklenti kimliğini tarayıcının eklentiler sayfasından alın. '
                               'Eşleştirme yalnızca açık kullanıcı işlemiyle yapılır.', 'muted'))
        if SOURCE_MODE:
            layout.addWidget(label('Kaynak testi: Native Host EXE derlenmediyse tarayıcı bağlantısı etkinleştirilemez.', 'muted'))
        browser_grid = QGridLayout()
        browser_grid.setHorizontalSpacing(12)
        browser_grid.setVerticalSpacing(10)
        browser_grid.setColumnMinimumWidth(0, 110)
        browser_grid.setColumnStretch(1, 1)
        self.browser_entries = {}
        for row_number, name in enumerate(('Chrome', 'Edge')):
            self.add_browser_row(browser_grid, row_number, name)
        # One shared grid keeps all browser identity, ID, and action columns
        # exactly aligned, including when the optional third row is shown.
        browser_grid.addWidget(label('Diğer Chromium tarayıcıları', 'section'), 2, 0, 1, 4)
        browser_grid.addWidget(label('Kurulu tarayıcıyı seçerek aynı bağlantı alanını açabilirsiniz.', 'muted'), 3, 0, 1, 4)
        picker_row = QHBoxLayout()
        self.extra_browser_select = SoftComboBox()
        self.extra_browser_select.setObjectName('browserSelect')
        self.extra_browser_select.setFixedWidth(285)
        self.extra_browser_select.setToolTip('Diğer Chromium tarayıcılarını seçmek için açın')
        self.extra_browser_select.addItem('Tarayıcı seçin', '')
        for browser in ('Brave', 'Vivaldi', 'Opera', 'Opera GX'):
            icon = browser_display_icon(browser)
            self.extra_browser_select.addItem(icon, browser + ('' if browser_executable(browser) else ' (kurulu değil)'), browser)
        picker_row.addWidget(self.extra_browser_select)
        picker_row.addStretch()
        browser_grid.addLayout(picker_row, 4, 0, 1, 4)

        self.extra_browser_identity = QWidget()
        extra_identity_layout = QHBoxLayout(self.extra_browser_identity)
        extra_identity_layout.setContentsMargins(0, 0, 0, 0)
        extra_identity_layout.setSpacing(7)
        self.extra_browser_icon = QLabel()
        self.extra_browser_icon.setFixedSize(23, 23)
        self.extra_browser_name = label('')
        extra_identity_layout.addWidget(self.extra_browser_icon)
        extra_identity_layout.addWidget(self.extra_browser_name)
        self.extra_browser_entry = QLineEdit()
        self.extra_browser_entry.setPlaceholderText('Eklenti kimliği (32 karakter)')
        self.extra_browser_open = FeedbackButton('Eklentileri aç')
        self.extra_browser_connect = FeedbackButton('Bağla')
        self.extra_browser_open.clicked.connect(lambda: self.open_browser(self.extra_browser_select.currentData()))
        self.extra_browser_connect.clicked.connect(lambda: self.pair(self.extra_browser_select.currentData(), self.extra_browser_entry.text().strip()))
        self.extra_browser_select.currentIndexChanged.connect(self.select_extra_browser)
        self.extra_browser_row_widgets = (
            self.extra_browser_identity, self.extra_browser_entry,
            self.extra_browser_open, self.extra_browser_connect,
        )
        for column, widget in enumerate(self.extra_browser_row_widgets):
            browser_grid.addWidget(widget, 5, column)
            widget.setVisible(False)
        layout.addLayout(browser_grid)
        layout.addWidget(label('Eklenti: ' + str(EXTENSION), 'muted'))
        copy_button = FeedbackButton('Eklenti klasör yolunu kopyala')
        copy_button.clicked.connect(lambda: QApplication.clipboard().setText(str(EXTENSION)))
        layout.addWidget(copy_button, alignment=Qt.AlignmentFlag.AlignLeft)
        area.addWidget(frame)
        area.addStretch()

    def add_browser_row(self, grid, index, name):
        identity = QWidget()
        identity_layout = QHBoxLayout(identity)
        identity_layout.setContentsMargins(0, 0, 0, 0)
        identity_layout.setSpacing(7)
        icon_label = QLabel()
        icon_label.setFixedSize(23, 23)
        icon = browser_display_icon(name)
        if not icon.isNull():
            icon_label.setPixmap(icon.pixmap(22, 22))
        identity_layout.addWidget(icon_label)
        identity_layout.addWidget(label(name))
        entry = QLineEdit(self.settings.get(name.lower().replace(' ', '_') + '_id', ''))
        entry.setPlaceholderText(name + ' eklenti kimliği (32 karakter)')
        self.browser_entries[name] = entry
        open_button = FeedbackButton('Eklentileri aç')
        open_button.clicked.connect(lambda _, n=name: self.open_browser(n))
        button = FeedbackButton(name + ' bağla')
        button.clicked.connect(lambda _, n=name, e=entry: self.pair(n, e.text().strip()))
        button.setEnabled(bool(browser_executable(name) and NATIVE.is_file()))
        if not button.isEnabled():
            button.setToolTip('Eşleştirme için kurulu tarayıcı ve Native Host EXE gerekli')
        grid.addWidget(identity, index, 0)
        grid.addWidget(entry, index, 1)
        grid.addWidget(open_button, index, 2)
        grid.addWidget(button, index, 3)

    def select_extra_browser(self, _index):
        browser = self.extra_browser_select.currentData()
        has_browser = bool(browser)
        for widget in self.extra_browser_row_widgets:
            widget.setVisible(has_browser)
        self.extra_browser_entry.clear()
        self.extra_browser_open.setEnabled(False)
        self.extra_browser_connect.setEnabled(False)
        self.extra_browser_connect.setToolTip('')
        self.extra_browser_open.setToolTip('')
        if not has_browser:
            self.extra_browser_name.setText('')
            self.extra_browser_icon.clear()
            return
        self.extra_browser_name.setText(browser)
        icon = browser_display_icon(browser)
        if icon.isNull():
            self.extra_browser_icon.clear()
        else:
            self.extra_browser_icon.setPixmap(icon.pixmap(22, 22))
        self.extra_browser_entry.setText(self.settings.get(browser.lower().replace(' ', '_') + '_id', ''))
        self.extra_browser_entry.setPlaceholderText(browser + ' eklenti kimliği (32 karakter)')
        self.extra_browser_connect.setText(browser + ' bağla')
        installed = bool(browser_executable(browser))
        self.extra_browser_open.setEnabled(installed)
        self.extra_browser_connect.setEnabled(installed and NATIVE.is_file())
        if not installed:
            self.extra_browser_open.setToolTip('Seçilen tarayıcı bu bilgisayarda bulunamadı')
        self.extra_browser_connect.setToolTip('Önce Native Host EXE gerekli' if installed and not NATIVE.is_file() else '')

    def make_platforms(self):
        """Fixed, categorized catalogue; clicks open only an official home page."""
        area = self.page()
        area.addWidget(label('Desteklenen platformları keşfedin. Simgeye veya isme tıklayarak '
                             'resmî ana sayfayı tarayıcınızda açabilirsiniz.', 'muted'))
        for group_name, entries in PLATFORM_GROUPS:
            frame, layout = card(group_name)
            grid = QGridLayout()
            grid.setHorizontalSpacing(12)
            grid.setVerticalSpacing(10)
            grid.setColumnStretch(0, 1)
            grid.setColumnStretch(1, 1)
            for pos, (name, key, url) in enumerate(entries):
                button = FeedbackButton(name)
                button.setObjectName('platformLink')
                button.setIcon(platform_icon(key))
                button.setIconSize(QSize(25, 25))
                button.setCursor(Qt.CursorShape.PointingHandCursor)
                button.setMinimumHeight(48)
                button.setToolTip(name + ' — resmî ana sayfayı aç: ' + url)
                button.setAccessibleName(name + ' ana sayfasını aç')
                button.clicked.connect(lambda _=False, platform=key: self.open_platform_home(platform))
                grid.addWidget(button, pos // 2, pos % 2)
            layout.addLayout(grid)
            area.addWidget(frame)
        area.addWidget(label('Not: Platform desteği genel bağlantı tanımayı ifade eder; gizli içerik, '
                             'oturum gerektiren medya ve bazı yayın biçimleri indirilemeyebilir.', 'muted'))
        area.addStretch()

    def open_platform_home(self, platform: str):
        """Open only a catalogue URL; never navigate to a user-supplied address."""
        url = official_platform_url(platform)
        QDesktopServices.openUrl(QUrl(url))

    def make_settings(self):
        """Five focused pages; original actions are retained, not duplicated."""
        area = self.page()
        area.addWidget(label('Uygulama ve indirme tercihlerini ilgili sekmeden yönetin.', 'muted'))
        self.settings_tabs = QTabBar()
        self.settings_tabs.setObjectName('settingsTabs')
        self.settings_tabs.setExpanding(True)
        self.settings_tabs.setDrawBase(False)
        self.settings_tabs.setUsesScrollButtons(True)
        self.settings_tab_names = ('Genel', 'İndirme', 'Motorlar', 'Güncelleme', 'Gelişmiş')
        for title in self.settings_tab_names:
            self.settings_tabs.addTab(title)
        area.addWidget(self.settings_tabs)
        self.settings_panels = QStackedWidget()
        self.settings_panels.setObjectName('settingsPanels')
        area.addWidget(self.settings_panels)
        self.settings_tabs.currentChanged.connect(self.change_settings_tab)

        def panel(title, description):
            container = QWidget()
            container.setObjectName('settingsPanel')
            outer = QVBoxLayout(container)
            outer.setContentsMargins(0, 0, 0, 0)
            outer.setSpacing(12)
            frame, form = card(title)
            form.addWidget(label(description, 'muted'))
            outer.addWidget(frame)
            self.settings_panels.addWidget(container)
            return form

        def form_row(form, title, field, hint=None):
            line = QHBoxLayout()
            line.setSpacing(12)
            title_label = label(title)
            title_label.setMinimumWidth(145)
            line.addWidget(title_label)
            line.addWidget(field, 1)
            form.addLayout(line)
            if hint:
                form.addWidget(label(hint, 'muted'))

        # General: only preferences actually supported by this source version.
        general = panel('Genel Ayarlar', 'Görünüm ve uygulama bilgileri.')
        self.theme_choice = SoftComboBox()
        self.theme_choice.addItems(['Koyu tema', 'Açık tema'])
        self.theme_choice.setCurrentIndex(1 if self.settings.get('theme') == 'light' else 0)
        self.theme_choice.currentIndexChanged.connect(self.set_theme)
        form_row(general, 'Görünüm', self.theme_choice,
                 'Tema seçimi tüm ekranlara anında uygulanır ve kaydedilir.')
        general.addWidget(label('Dil: Türkçe', 'muted'))
        if SOURCE_MODE:
            general.addWidget(label('Çalışma modu: Kaynak testi · Python motoru · '
                                    + os.environ.get('KLIPIVO_PORT', '9999') + ' portu', 'muted'))
        else:
            general.addWidget(label('Motor: ' + str(MOTOR), 'muted'))

        # Download: persist the existing default folder without altering per-task overrides.
        downloads = panel('İndirme Ayarları', 'Kuyruk eşzamanlılığı ve varsayılan kayıt klasörü.')
        self.workers_choice=SoftComboBox()
        for count in range(1, 9):
            self.workers_choice.addItem(str(count), count)
        self.workers_choice.setCurrentIndex(max(0, min(7, int(self.settings.get('workers', 4)) - 1)))
        form_row(downloads, 'Eşzamanlı indirme', self.workers_choice,
                 'Aktif veya kuyruktaki görevler varken sayı değiştirilemez.')
        folder_row = QHBoxLayout()
        folder_row.setSpacing(9)
        self.settings_folder = QLineEdit(self.folder.text())
        self.settings_folder.setObjectName('settingsFolder')
        self.settings_folder.setReadOnly(True)
        folder_row.addWidget(self.settings_folder, 1)
        browse = FeedbackButton('Klasör seç')
        browse.clicked.connect(self.pick_settings_folder)
        folder_row.addWidget(browse)
        downloads.addWidget(label('Varsayılan kayıt klasörü'))
        downloads.addLayout(folder_row)
        downloads.addWidget(label('Bu tercih yeni görevlerde kullanılır; görevlerin geçmiş kayıtları değişmez.', 'muted'))
        apply_workers = FeedbackButton('Eşzamanlı indirmeyi uygula')
        apply_workers.setObjectName('primary')
        apply_workers.clicked.connect(self.save_worker_count)
        downloads.addWidget(apply_workers, alignment=Qt.AlignmentFlag.AlignRight)

        # Motor diagnostics are actions, not form settings.
        motors = panel('Motorlar', 'Bağlantıyı ve kurulum bileşenlerini denetleyin.')
        motors.addWidget(label('Motor bağlantısı üst sağdaki durum alanından izlenebilir.', 'muted'))
        check = FeedbackButton('Motor bağlantısını kontrol et')
        check.clicked.connect(self.refresh)
        motors.addWidget(check, alignment=Qt.AlignmentFlag.AlignLeft)
        repair = FeedbackButton('Kurulum bileşenlerini kontrol et / onar')
        repair.clicked.connect(self.repair_installation)
        motors.addWidget(repair, alignment=Qt.AlignmentFlag.AlignLeft)
        if SOURCE_MODE:
            motors.addWidget(label('Paketli motor ve Native Host, Windows derlemesi sonrasında kullanılabilir.', 'muted'))
        else:
            motors.addWidget(label('Native Host: ' + str(NATIVE), 'muted'))

        updates = panel('Uygulama Güncellemeleri', 'Yalnızca doğrulanmış resmi sürümler kullanılır.')
        self.update_status = label('Güncelleme denetlenmedi.', 'muted')
        updates.addWidget(self.update_status)
        update_buttons = QHBoxLayout()
        self.update_check_btn = FeedbackButton('Yeni sürümü kontrol et')
        self.update_check_btn.clicked.connect(self.check_release)
        self.update_install_btn = FeedbackButton('Güncellemeyi hazırla')
        self.update_install_btn.setEnabled(False)
        self.update_install_btn.clicked.connect(self.prepare_release)
        update_buttons.addWidget(self.update_check_btn)
        update_buttons.addWidget(self.update_install_btn)
        update_buttons.addStretch()
        updates.addLayout(update_buttons)
        updates.addWidget(label('İndirme veya kurulum açık kullanıcı onayı olmadan başlamaz.', 'muted'))

        advanced = panel('yt-dlp Motoru (Ayrı Bileşen)',
                         'İndirme motorunun ayrı güncellemesini denetleyin veya paketli sürüme dönün.')
        self.engine_update_status = label('Yeni yt-dlp sürümü henüz kontrol edilmedi.', 'muted')
        advanced.addWidget(self.engine_update_status)
        engine_buttons = QHBoxLayout()
        self.engine_check_button = FeedbackButton('yt-dlp güncellemesini kontrol et')
        self.engine_check_button.clicked.connect(self.check_engine_release)
        self.engine_update_button = FeedbackButton('yt-dlp güncellemesini yükle')
        self.engine_update_button.clicked.connect(self.install_engine_release)
        self.engine_update_button.setEnabled(False)
        self.engine_rollback_button = FeedbackButton('Paketli motora dön')
        self.engine_rollback_button.clicked.connect(self.rollback_engine_release)
        for button in (self.engine_check_button, self.engine_update_button, self.engine_rollback_button):
            engine_buttons.addWidget(button)
        advanced.addLayout(engine_buttons)
        area.addStretch()
        self.change_settings_tab(0)

    def change_settings_tab(self, index):
        if not 0 <= index < self.settings_panels.count():
            return
        self.settings_panels.setCurrentIndex(index)
        if self.settings_tabs.currentIndex() != index:
            self.settings_tabs.setCurrentIndex(index)
        self.refresh_settings_icons()
        # Scroll the settings page to the top when changing sections.
        page = self.stack.widget(self.names.index('Ayarlar'))
        if isinstance(page, QScrollArea):
            page.verticalScrollBar().setValue(0)

    def refresh_settings_icons(self):
        if not hasattr(self, 'settings_tabs'):
            return
        light = self.settings.get('theme') == 'light'
        for index, title in enumerate(self.settings_tab_names):
            self.settings_tabs.setTabIcon(index, settings_icon(title, light=light,
                                        selected=index == self.settings_tabs.currentIndex()))

    def pick_settings_folder(self):
        current = self.settings_folder.text()
        selection = QFileDialog.getExistingDirectory(self, 'Varsayılan kayıt klasörü', current)
        if selection:
            self.settings_folder.setText(selection)
            self.folder.setText(selection)
            if hasattr(self, 'batch_folder'):
                self.batch_folder.setText(selection)
            self.settings['output_dir'] = selection
            settings_save(self.settings)

    def apply_theme(self):
        light = self.settings.get('theme') == 'light'
        self.setStyleSheet(LIGHT_STYLE if light else STYLE)
        # Qt may otherwise retain light native editor palettes and placeholders.
        for editor in (*self.findChildren(QLineEdit), *self.findChildren(QTextEdit),
                       *self.findChildren(QPlainTextEdit), *self.findChildren(QSpinBox)):
            palette = editor.palette()
            palette.setColor(QPalette.ColorRole.Text, QColor('#152238' if light else '#edf3ff'))
            palette.setColor(QPalette.ColorRole.Base, QColor('#ffffff' if light else '#0e192a'))
            palette.setColor(QPalette.ColorRole.PlaceholderText, QColor('#65748b' if light else '#9daeca'))
            editor.setPalette(palette)
        for index, button in enumerate(self.buttons):
            button.setIcon(navigation_icon(self.names[index], light=light,
                                           selected=button.isChecked()))
        self.refresh_settings_icons()
        for checkbox in self.findChildren(VisibleCheckBox):
            checkbox.set_light_theme(light)
        for combo in self.findChildren(SoftComboBox):
            combo.setProperty('lightTheme', light)
            combo.update()

    def save_worker_count(self):
        count=int(self.workers_choice.currentData())
        def done(result):
            value=int(result.get('workers',count))
            self.settings['workers']=value
            settings_save(self.settings)
            self.workers_choice.setCurrentIndex(max(0, min(7, value - 1)))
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
            self.update_status.setText('PackPilot Ed25519 imzası ve SHA-256 doğrulandı: ' + path.name)
            answer = QMessageBox.question(
                self, 'Doğrulanan güncelleme hazır',
                'PackPilot Ed25519 imzası ve SHA-256 doğrulandı. Windows kurulumunu başlatmak istiyor musun? '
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
            if hasattr(self, 'settings_folder'):
                self.settings_folder.setText(selection)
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
            self.show_page(3)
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
            'http_connections': self.http_connections.currentData(),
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
        # A retry creates a fresh download. Obtain an explicit confirmation
        # for THIS new task rather than treating row selection as consent.
        response = QMessageBox.question(
            self, 'İndirmeyi yeniden dene',
            'Seçilen medya için yeni bir indirme görevi oluşturulsun mu?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if response != QMessageBox.StandardButton.Yes:
            return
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
        self.work(lambda: api('/api/task', payload), lambda _: (self.show_page(3), self.refresh()))

    def open_output_folder(self):
        selected = self.history_list.currentItem()
        if selected is None:
            return
        task = selected.data(Qt.ItemDataRole.UserRole) or {}
        path = Path(str(task.get('output_file') or ''))
        folder_path = str(task.get('output_file') or task.get('output_dir') or '')
        if not folder_path:
            self.failure('Kayıt klasörü belirtilmemiş.')
            return
        folder = path.parent if task.get('output_file') else Path(folder_path)
        if not folder.is_dir():
            self.failure('Kayıt klasörü bulunamıyor.')
            return
        if sys.platform == 'win32':
            os.startfile(str(folder))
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
            self.settings[name.lower().replace(' ', '_') + '_id'] = extension_id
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
            self.recent_results.clear()
            active = completed = failed = 0
            recent_terminal = []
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
                # An item widget draws the card; item text would paint underneath it.
                entry = QListWidgetItem('')
                entry.setData(Qt.ItemDataRole.UserRole, task)
                entry.setToolTip(str(task.get('error') or task.get('message') or '')[:400])
                terminal = state in ('completed', 'cancelled', 'failed')
                entry.setSizeHint(QSize(0, 104 if terminal else 136))
                target = self.history_list if terminal else self.active_list
                target.addItem(entry)
                target.setItemWidget(entry, TaskCard(task, show_progress=not terminal))
                if terminal:
                    recent_terminal.append(task)
                if task.get('id') == (history_id if terminal else active_id):
                    target.setCurrentItem(entry)
                if terminal:
                    completed += state == 'completed'
                    failed += state == 'failed'
                else:
                    active += 1
            # Keep the latest terminal outcomes visible here, not just in History.
            # Engine supplies current tasks, so this view also survives page changes.
            for task in reversed(recent_terminal[-8:]):
                recent_entry = QListWidgetItem('')
                recent_entry.setData(Qt.ItemDataRole.UserRole, task)
                recent_entry.setSizeHint(QSize(0, 104))
                self.recent_results.addItem(recent_entry)
                self.recent_results.setItemWidget(recent_entry, TaskCard(task, show_progress=False))
            recent_count = self.recent_results.count()
            self.recent_results_title.setVisible(recent_count > 0)
            self.recent_results.setVisible(recent_count > 0)
            if recent_count:
                self.recent_results.setFixedHeight(min(320, max(120, recent_count * 112 + 8)))
            history_count = self.history_list.count()
            self.empty_history.setVisible(history_count == 0)
            self.history_list.setVisible(history_count > 0)
            if history_count:
                self.history_list.setFixedHeight(min(380, max(130, history_count * 112 + 8)))
            self.update_queue_layout(active)
            self.update_history_actions()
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
        window.show_page(5)
        # The installer may open extension pages, but Chrome/Edge must ask
        # the user before enabling an unpacked extension.
        for index, browser in enumerate(selected):
            QTimer.singleShot(800 + index * 600,
                              lambda name=browser: window.open_browser(name))
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
