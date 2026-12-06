"""desktop-ui：主題（外觀跟隨系統、文字對比度、樣式只來自主題定義）。"""

import re
from collections.abc import Iterator

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from cube_solver.gui import theme


@pytest.fixture
def app(qapp: QApplication) -> Iterator[QApplication]:
    """套用主題會改到整個 App；測完還原成 Qt 預設，避免影響其他測試。"""
    instance = qapp
    palette, sheet = instance.palette(), instance.styleSheet()
    yield instance
    instance.setStyleSheet(sheet)
    instance.setPalette(palette)
    theme.reset_current()


@pytest.mark.parametrize("tokens", [theme.LIGHT, theme.DARK], ids=["light", "dark"])
def test_text_contrast(tokens: theme.Tokens) -> None:
    """一般文字與次要文字對畫布、側欄底色的對比度都至少 4.5:1（WCAG AA）。"""
    for fg in (tokens.text, tokens.text_secondary):
        for bg in (tokens.canvas, tokens.sidebar):
            assert theme.contrast_ratio(fg, bg) >= 4.5, (fg, bg)


def test_contrast_ratio_extremes() -> None:
    """黑白為 21:1，同色為 1:1。"""
    assert theme.contrast_ratio("#000000", "#ffffff") == pytest.approx(21.0)
    assert theme.contrast_ratio("#777777", "#777777") == pytest.approx(1.0)


def test_dark_palette(app: QApplication) -> None:
    """以深色套用主題：視窗背景為深色、文字為淺色。"""
    tokens = theme.apply(app, Qt.ColorScheme.Dark)
    assert tokens is theme.DARK
    assert theme.current() is theme.DARK
    palette = app.palette()
    assert palette.color(QPalette.ColorRole.Window).lightness() < 80
    assert palette.color(QPalette.ColorRole.WindowText).lightness() > 180


def test_light_is_default_for_unknown(app: QApplication) -> None:
    """系統沒有表明深淺色時用淺色。"""
    assert theme.apply(app, Qt.ColorScheme.Unknown) is theme.LIGHT
    assert app.palette().color(QPalette.ColorRole.Window) == QColor(theme.LIGHT.canvas)


def test_stylesheet_roles() -> None:
    """QSS 由 token 產生，含各種 role 的規則。"""
    sheet = theme.stylesheet(theme.LIGHT)
    for role in ("primary", "ghost", "section", "error", "segment", "step"):
        assert f'[role="{role}"]' in sheet
    assert theme.LIGHT.accent in sheet
    assert theme.stylesheet(theme.DARK) != sheet


@pytest.mark.parametrize("tokens", [theme.LIGHT, theme.DARK], ids=["light", "dark"])
def test_scrollbar_style(tokens: theme.Tokens) -> None:
    """細圓角捲軸：垂直與水平都有樣式，沒有箭頭按鈕，滑塊顏色來自主題。"""
    sheet = theme.stylesheet(tokens)
    assert "QScrollBar:vertical" in sheet
    assert "QScrollBar:horizontal" in sheet
    rule = re.search(r"QScrollBar::add-line[^{]*\{([^}]*)\}", sheet)
    assert rule is not None
    assert "width: 0" in rule.group(1) and "height: 0" in rule.group(1)
    handle = re.search(r"QScrollBar::handle:vertical \{([^}]*)\}", sheet)
    assert handle is not None and tokens.control_hover in handle.group(1)
