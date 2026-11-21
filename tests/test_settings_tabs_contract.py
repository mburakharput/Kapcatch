"""The tabbed settings view retains every existing action without a second backend."""
from pathlib import Path

DESKTOP = Path(__file__).resolve().parents[1] / 'desktop'
SOURCE = (DESKTOP / 'kapcatch_qt.py').read_text(encoding='utf8')
ICONS = (DESKTOP / 'settings_icons.py').read_text(encoding='utf8')


def test_five_named_exclusive_settings_tabs():
    assert "('Genel', 'İndirme', 'Motorlar', 'Güncelleme', 'Gelişmiş')" in SOURCE
    assert "self.settings_panels = QStackedWidget()" in SOURCE
    assert "self.settings_panels.setCurrentIndex(index)" in SOURCE
    assert "self.settings_tabs.currentChanged.connect(self.change_settings_tab)" in SOURCE


def test_each_tab_has_original_working_actions():
    for method in ('set_theme', 'save_worker_count', 'pick_settings_folder',
                   'repair_installation', 'check_release', 'prepare_release',
                   'check_engine_release', 'install_engine_release', 'rollback_engine_release'):
        assert f'connect(self.{method})' in SOURCE
    assert "api('/api/settings/concurrency'" in SOURCE
    assert "self.settings['output_dir'] = selection" in SOURCE


def test_theme_styles_and_local_vector_tab_icons():
    assert SOURCE.count('QTabBar#settingsTabs::tab:selected') == 2
    assert 'self.refresh_settings_icons()' in SOURCE
    assert 'settings_icon(title, light=light' in SOURCE
    assert 'QPainter' in ICONS and 'QPixmap' in ICONS
    for name in ('Genel','İndirme','Motorlar','Güncelleme','Gelişmiş'):
        assert f"name == '{name}'" in ICONS or f"# {name}" in ICONS


def test_only_real_supported_settings_are_shown():
    assert "general.addWidget(label('Dil: Türkçe'" in SOURCE
    assert 'İndirme sonrası davranış' not in SOURCE
    assert "self.settings_folder.setReadOnly(True)" in SOURCE
