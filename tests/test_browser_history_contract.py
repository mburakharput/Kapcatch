"""Offline regression contract for additional browser rows and history actions.

The interactive Qt behavior is exercised separately on Windows by the Qt suite.
"""
import ast
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / 'desktop' / 'kapcatch_qt.py'
TEXT = SOURCE.read_text(encoding='utf-8')
MODULE = ast.parse(TEXT)


def function(name):
    return next(item for item in MODULE.body if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name == name)


def method(name):
    cls = next(item for item in MODULE.body if isinstance(item, ast.ClassDef) and item.name == 'Kapcatch')
    return next(item for item in cls.body if isinstance(item, ast.FunctionDef) and item.name == name)


def test_browser_support_registry_and_binary_paths_have_explicit_allowlist():
    assignments = {node.targets[0].id: ast.literal_eval(node.value)
                   for node in MODULE.body if isinstance(node, ast.Assign)
                   and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                   and node.targets[0].id in ('BROWSER_BINARIES', 'BROWSER_REGISTRY')}
    expected = {'Chrome', 'Edge', 'Brave', 'Vivaldi', 'Opera', 'Opera GX'}
    assert set(assignments['BROWSER_BINARIES']) == expected
    assert set(assignments['BROWSER_REGISTRY']) == expected
    assert assignments['BROWSER_REGISTRY']['Edge'] == r'Microsoft\Edge'
    assert all(assignments['BROWSER_REGISTRY'][key] == r'Google\Chrome'
               for key in ('Brave', 'Vivaldi', 'Opera', 'Opera GX'))


def test_browser_logos_come_from_installed_browser_binary():
    src = ast.get_source_segment(TEXT, function('browser_display_icon'))
    assert 'browser_executable(browser)' in src
    assert 'QFileIconProvider' in src
    assert 'QFileInfo' in src


def test_other_browsers_are_one_selector_not_four_full_rows():
    src = ast.get_source_segment(TEXT, method('make_browsers'))
    assert "('Chrome', 'Edge')" in src
    assert "('Brave', 'Vivaldi', 'Opera', 'Opera GX')" in src
    assert 'extra_browser_select' in src
    assert 'extra_browser_entry' in src
    assert 'browser_grid.addLayout(picker_row, 4, 0, 1, 4)' in src
    assert 'browser_grid.addWidget(widget, 5, column)' in src
    assert 'layout.addLayout(browser_grid)' in src


def test_history_actions_follow_selection_and_file_availability():
    src = ast.get_source_segment(TEXT, method('update_history_actions'))
    assert "('failed', 'cancelled')" in src
    assert 'Path(output).is_file()' in src
    assert 'Path(folder).is_dir()' in src
    assert 'history_file.setEnabled' in src
    assert 'history_folder.setEnabled' in src


def test_history_actions_refresh_after_polls():
    src = ast.get_source_segment(TEXT, method('refresh'))
    assert 'self.update_history_actions()' in src
