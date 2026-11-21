import ast
"""Styles and widget wiring stay covered even in source-only environments."""
from pathlib import Path

DESKTOP = Path(__file__).resolve().parents[1] / 'desktop'
MAIN = (DESKTOP / 'kapcatch_qt.py').read_text(encoding='utf-8')
CARDS = (DESKTOP / 'batch_cards.py').read_text(encoding='utf-8')
CHECK = (DESKTOP / 'visible_checkbox.py').read_text(encoding='utf-8')


def test_all_themes_have_wide_scrollbars_and_hover_feedback():
    assert MAIN.count('width:17px') == 2
    assert MAIN.count('height:17px') == 2
    assert MAIN.count('min-height:48px') == 2
    assert MAIN.count('min-width:48px') == 2
    assert MAIN.count('QScrollBar::handle:vertical:hover') == 2
    assert MAIN.count('QScrollBar::handle:horizontal:hover') == 2


def test_checked_and_unchecked_media_indicators_are_explicit():
    assert "self.check = VisibleCheckBox('Seç')" in CARDS
    assert 'def paintEvent(self, event):' in CHECK
    assert 'self.isChecked()' in CHECK
    assert 'painter.drawPath(path)' in CHECK
    assert 'super().paintEvent(event)' not in CHECK
    assert 'label_x = rect.right() + 1 + gap' in CHECK
    assert 'painter.drawText(label_rect' in CHECK
    assert 'CE_CheckBoxLabel, option, painter' not in CHECK
    assert CHECK.count('painter.drawRoundedRect(box, 4, 4)') == 1
    assert 'if self.hasFocus():' in CHECK
    assert 'Qt.PenStyle.DashLine' in CHECK


def test_theme_change_recolors_all_indicators_and_new_cards():
    assert 'for checkbox in self.findChildren(VisibleCheckBox):' in MAIN
    assert 'checkbox.set_light_theme(light)' in MAIN
    assert "widget.check.set_light_theme(self.settings.get('theme') == 'light')" in MAIN
    assert "self.batch_playlist = VisibleCheckBox(" in MAIN


def test_button_pressed_and_keyboard_focus_feedback_in_both_themes():
    for style in (MAIN.split('STYLE = """',1)[1].split('"""',1)[0],
                  MAIN.split('LIGHT_STYLE = """',1)[1].split('"""',1)[0]):
        assert 'QPushButton:pressed {' in style
        assert 'QPushButton#primary:pressed {' in style
        assert 'QPushButton#nav:pressed' in style
        assert 'QPushButton:focus {' in style
        assert 'QPushButton:disabled:pressed' in style


# Global click feedback and browser picker source contract.

def test_all_desktop_pushbuttons_use_feedback_subclass():
    tree = ast.parse(MAIN)
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)]
    assert not [node for node in calls if node.func.id == 'QPushButton']
    assert len([node for node in calls if node.func.id == 'FeedbackButton']) >= 30
    assert 'class FeedbackButton(QPushButton):' in MAIN
    assert 'self._feedback_timer.start(240)' in MAIN

def test_both_themes_have_click_feedback_and_tab_press():
    from ast import literal_eval
    tree = ast.parse(MAIN)
    values = {n.targets[0].id: n.value.value for n in tree.body
              if isinstance(n, ast.Assign) and len(n.targets) == 1
              and isinstance(n.targets[0], ast.Name) and n.targets[0].id in ('STYLE', 'LIGHT_STYLE')}
    assert set(values) == {'STYLE', 'LIGHT_STYLE'}
    for theme in values.values():
        assert 'QPushButton[clickFeedback="true"]' in theme
        assert 'QPushButton#nav[clickFeedback="true"]' in theme
        assert 'QPushButton#primary[clickFeedback="true"]' in theme
        assert 'QTabBar#settingsTabs::tab:pressed' in theme

def test_browser_picker_uses_chevron_and_has_accessible_prompt():
    assert "self.extra_browser_select = SoftComboBox()" in MAIN
    assert "self.extra_browser_select.setObjectName('browserSelect')" in MAIN
    assert "self.extra_browser_select.setFixedWidth(285)" in MAIN
    assert 'painter.fillRect(self.width() - 34' in MAIN
    assert "self.extra_browser_select.currentIndexChanged.connect(self.select_extra_browser)" in MAIN
