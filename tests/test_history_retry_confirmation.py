"""History retry must not turn a selection into automatic user consent."""
import ast
from pathlib import Path

SOURCE = (Path(__file__).resolve().parents[1] / 'desktop' / 'kapcatch_qt.py').read_text(encoding='utf8')

def test_failed_task_retry_needs_explicit_yes():
    module = ast.parse(SOURCE)
    cls = next(node for node in module.body if isinstance(node, ast.ClassDef) and node.name == 'Kapcatch')
    method = next(node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == 'retry_task')
    snippet = ast.get_source_segment(SOURCE, method)
    assert 'QMessageBox.question(' in snippet
    assert 'QMessageBox.StandardButton.No' in snippet
    assert 'response != QMessageBox.StandardButton.Yes' in snippet
    assert 'user_confirmed=True' in snippet
