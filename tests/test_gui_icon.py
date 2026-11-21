"""desktop-packaging：App 圖示（視窗圖示檔與載入）。"""

from PySide6.QtGui import QImage
from pytestqt.qtbot import QtBot

from cube_solver.gui import app


def test_icon_file_is_transparent_outside_tile() -> None:
    """圖示檔存在、可載入；圓角外（四個角落）完全透明，不會出現黑色背景。"""
    image = QImage(str(app.ICON_PATH))
    assert not image.isNull()
    assert image.hasAlphaChannel()
    w, h = image.width(), image.height()
    for x, y in [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]:
        assert image.pixelColor(x, y).alpha() == 0
    # 中間是不透明的方塊
    assert image.pixelColor(w // 2, h // 2).alpha() == 255


def test_app_icon(qtbot: QtBot) -> None:
    """app_icon() 回傳可用的圖示（啟動時設成視窗與 Dock 的圖示）。"""
    icon = app.app_icon()
    assert not icon.isNull()
    assert not icon.pixmap(64, 64).isNull()
