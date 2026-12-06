"""依主題著色的 SVG 圖示。

SVG 的筆畫與填色寫成 `currentColor`，載入時換成主題的文字色，
所以同一份檔案在淺色與深色模式下都清楚；主題切換時重新呼叫 `icon()` 即可。
"""

from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

ICON_DIR = Path(__file__).resolve().parent / "assets" / "icons"
NAMES = ("play", "pause", "prev", "next", "to-start", "to-end", "reset-view", "copy")
"""所有可用的圖示名稱（檔名去掉 .svg）。"""
ICON_SIZE = QSize(20, 20)


def _render(svg: bytes, size: QSize, ratio: float) -> QPixmap:
    """把 SVG 畫成指定大小與裝置像素比的 pixmap（Retina 螢幕用 2×）。"""
    pixmap = QPixmap(size * ratio)
    pixmap.setDevicePixelRatio(ratio)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    QSvgRenderer(QByteArray(svg)).render(painter, QRectF(0, 0, size.width(), size.height()))
    painter.end()
    return pixmap


def icon(name: str, color: str, size: QSize = ICON_SIZE) -> QIcon:
    """讀取圖示並著色；名稱不存在時丟 `KeyError`。"""
    if name not in NAMES:
        raise KeyError(name)
    svg = (ICON_DIR / f"{name}.svg").read_text(encoding="utf-8").replace("currentColor", color)
    result = QIcon()
    for ratio in (1.0, 2.0):
        result.addPixmap(_render(svg.encode("utf-8"), size, ratio))
    return result
