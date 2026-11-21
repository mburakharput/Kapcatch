"""Theme surface and icon contracts; safe to run without a Qt installation."""
from pathlib import Path

DESKTOP = Path(__file__).resolve().parents[1] / 'desktop'
SOURCE = (DESKTOP / 'kapcatch_qt.py').read_text(encoding='utf-8')
ICONS = (DESKTOP / 'navigation_icons.py').read_text(encoding='utf-8')


def test_every_scroll_surface_inherits_selected_theme():
    for name in ('root', 'contentPane', 'pageContent', 'pages', 'pageScroll', 'pageViewport'):
        assert f'#{name}' in SOURCE
    for color in ('#0b1220', '#f6f8fc'):
        assert SOURCE.count('background:' + color) >= 1
    assert "widget.setObjectName('pageContent')" in SOURCE
    assert "scroll.viewport().setObjectName('pageViewport')" in SOURCE


def test_all_editor_and_check_controls_are_themed():
    for widget in ('QTextEdit', 'QPlainTextEdit', 'QCheckBox', 'QLineEdit', 'QComboBox', 'QListWidget'):
        assert SOURCE.count(widget) >= 2
    assert 'QPalette.ColorRole.PlaceholderText' in SOURCE
    assert 'self.setStyleSheet(LIGHT_STYLE if light else STYLE)' in SOURCE


def test_navigation_uses_local_vector_icons_and_recolors_on_switch():
    for name in ('Ana Sayfa', 'Medyalar', 'Toplu İndirme', 'İndirmeler',
                 'Geçmiş', 'Tarayıcılar', 'Platformlar', 'Ayarlar'):
        assert repr(name) in ICONS
    assert 'button.setIcon(navigation_icon(' in SOURCE
    assert 'QPainter' in ICONS
    assert 'button.setIcon(navigation_icon(self.names[index]' in SOURCE
    assert 'button.setIcon(navigation_icon(self.names[i]' in SOURCE


def test_empty_lists_use_bounded_height_and_history_updates():
    assert 'self.media_list.setFixedHeight(160)' in SOURCE
    assert 'self.empty_history' in SOURCE
    assert 'self.history_list.setFixedHeight(min(380,' in SOURCE
    assert 'self.empty_history.setVisible(history_count == 0)' in SOURCE


def test_worker_count_combo_is_unambiguous():
    assert 'self.workers_choice=SoftComboBox()' in SOURCE
    assert 'self.workers_choice.setCurrentIndex(' in SOURCE
    assert 'count=int(self.workers_choice.currentData())' in SOURCE


def test_browser_and_platform_navigation_icons_use_distinct_geometries():
    browser_icon = ICONS.split("elif name == 'Tarayıcılar':", 1)[1].split("elif name == 'Platformlar':", 1)[0]
    platform_icon = ICONS.split("elif name == 'Platformlar':", 1)[1].split("elif name == 'Ayarlar':", 1)[0]
    assert 'drawEllipse' in browser_icon
    assert 'rect(QRectF(2.4, 2.4, 7, 7)' in platform_icon
    assert 'play = QPainterPath()' in platform_icon
    assert 'drawArc' not in platform_icon
