"""Release-gate expectations for the accepted single-block navigation design."""
import ast
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1] / 'desktop'
SOURCE = (ROOT / 'kapcatch_qt.py').read_text(encoding='utf-8')
ICONS = (ROOT / 'navigation_icons.py').read_text(encoding='utf-8')


def themes():
    tree = ast.parse(SOURCE)
    return {target.id: node.value.value
            for node in tree.body if isinstance(node, ast.Assign)
            and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)
            for target in node.targets if isinstance(target, ast.Name)
            and target.id in ('STYLE', 'LIGHT_STYLE')}


def nav_rules(theme):
    return {selector.strip(): dict((key.strip(), value.strip())
                                   for key, value in re.findall(r'([\w-]+)\s*:\s*([^;{}]+);', declarations))
            for selector, declarations in re.findall(r'([^{}]+)\{([^{}]*)\}', theme)
            if 'QPushButton#nav' in selector}


def test_both_themes_have_distinct_selected_fill_and_white_icon():
    colors = {'STYLE': '#345cbb', 'LIGHT_STYLE': '#2455c7'}
    assert set(themes()) == set(colors)
    for name, fill in colors.items():
        selected = nav_rules(themes()[name])['QPushButton#nav:checked']
        assert selected['background'] == fill
        assert selected['color'] == '#ffffff'
        assert selected['border'] == '0'
    assert "QColor('#ffffff' if selected else" in ICONS
    assert 'selected=button.isChecked()' in SOURCE


def test_selected_navigation_has_no_left_stripe_double_border_or_focus_outline():
    for theme in themes().values():
        rules = nav_rules(theme)
        for selector in ('QPushButton#nav:checked',
                         'QPushButton#nav:checked:hover',
                         'QPushButton#nav:checked:pressed',
                         'QPushButton#nav:checked:focus',
                         'QPushButton#nav:checked[clickFeedback="true"]'):
            props = rules[selector]
            assert props.get('border') == '0', (selector, props)
            assert 'border-left' not in props, (selector, props)
            assert props.get('outline', '0px') in ('0', '0px'), (selector, props)
            if 'padding' in props:
                assert props['padding'] == '11px 10px', (selector, props)
        normal = rules['QPushButton#nav']
        assert normal['border'] == '0'
        assert normal['border-radius'] == '9px'
        assert rules['QPushButton#nav:checked']['font-weight'] == '600'


def test_nav_hover_and_feedback_remain_distinct_without_extra_edges():
    for theme in themes().values():
        rules = nav_rules(theme)
        selected = rules['QPushButton#nav:checked']
        hover = rules['QPushButton#nav:checked:hover']
        feedback = rules['QPushButton#nav:checked[clickFeedback="true"]']
        assert len({selected['background'], hover['background'], feedback['background']}) == 3
        assert feedback['color'] == '#ffffff'
    assert 'button.setChecked(i == index)' in SOURCE
