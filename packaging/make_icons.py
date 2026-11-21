"""由一張原始圖示產生 App 圖示：Mac 的 .icns、Windows 的 .ico、視窗用的 PNG。

用法（在專案根目錄，Mac 上執行；.icns 需要系統內建的 iconutil）：
    uv run python packaging/make_icons.py

輸入：packaging/icon-source.png（圓角方塊圖，圓角外為黑色背景，不透明）
輸出：
- packaging/icon.icns                     Mac App 圖示（依 Apple 規格四周留白）
- packaging/icon.ico                      Windows 圖示（16～256 px，內嵌 PNG）
- src/cube_solver/gui/assets/icon.png    執行時的視窗／Dock 圖示

只用 PySide6 與 numpy（專案已有的套件）。
"""

import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QRect, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "packaging" / "icon-source.png"
ICNS = ROOT / "packaging" / "icon.icns"
ICO = ROOT / "packaging" / "icon.ico"
WINDOW_PNG = ROOT / "src" / "cube_solver" / "gui" / "assets" / "icon.png"

DARK = 12
"""亮度低於這個值視為黑色背景。"""
MAC_CANVAS = 1024
MAC_TILE = 824
"""Apple 的 App 圖示格線：1024 畫布上，圓角方塊約 824，四周各留 100。"""
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)


def _to_array(img: QImage) -> np.ndarray:
    img = img.convertToFormat(QImage.Format.Format_RGBA8888)
    return np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.width(), 4).copy()


def _to_image(a: np.ndarray) -> QImage:
    h, w, _ = a.shape
    data = np.ascontiguousarray(a)
    return QImage(data.data, w, h, 4 * w, QImage.Format.Format_RGBA8888).copy()


def _background_mask(rgb: np.ndarray) -> np.ndarray:
    """從四邊往內、只走黑色像素：連到外框的黑色才是背景（方塊上的黑線不受影響）。"""
    dark = rgb.max(axis=2) < DARK
    mask = np.zeros_like(dark)
    # 起點：四條外框上的黑色像素
    mask[0, :], mask[-1, :] = dark[0, :], dark[-1, :]
    mask[:, 0], mask[:, -1] = dark[:, 0], dark[:, -1]
    while True:
        grown = mask.copy()
        grown[1:, :] |= mask[:-1, :]
        grown[:-1, :] |= mask[1:, :]
        grown[:, 1:] |= mask[:, :-1]
        grown[:, :-1] |= mask[:, 1:]
        grown &= dark
        if (grown == mask).all():
            return mask
        mask = grown


def make_transparent(img: QImage) -> QImage:
    """圓角外的黑色背景改成透明，並裁成剛好包住圓角方塊的正方形。

    圓角邊緣的像素是「白色方塊」與「黑色背景」混合出來的灰色；
    直接保留會在淺色背景上看到黑邊，所以把它還原成方塊的顏色，混合比例改放到透明度。
    """
    a = _to_array(img)
    rgb = a[..., :3].astype(float)
    bg = _background_mask(a[..., :3])
    # 緊貼背景的 2 px 是混色的邊緣
    near = bg.copy()
    for _ in range(2):
        near[1:, :] |= near[:-1, :].copy()
        near[:-1, :] |= near[1:, :].copy()
        near[:, 1:] |= near[:, :-1].copy()
        near[:, :-1] |= near[:, 1:].copy()
    edge = near & ~bg
    tile_color = np.median(rgb[~near & (rgb.max(axis=2) > 200)], axis=0)  # 方塊底色（近白）
    alpha = np.ones(bg.shape)
    alpha[bg] = 0.0
    lum = rgb.mean(axis=2)
    alpha[edge] = np.clip(lum[edge] / tile_color.mean(), 0.0, 1.0)
    rgb[edge] = tile_color
    out = np.dstack([rgb, alpha * 255]).round().astype(np.uint8)
    ys, xs = np.nonzero(~bg)
    top, bottom, left, right = ys.min(), ys.max(), xs.min(), xs.max()
    side = max(bottom - top, right - left) + 1
    square = np.zeros((side, side, 4), np.uint8)
    h, w = bottom - top + 1, right - left + 1
    oy, ox = (side - h) // 2, (side - w) // 2
    square[oy : oy + h, ox : ox + w] = out[top : bottom + 1, left : right + 1]
    return _to_image(square)


def scaled(img: QImage, size: int) -> QImage:
    return img.scaled(
        size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
    )


def mac_master(tile: QImage) -> QImage:
    """Apple 格線：1024 畫布，方塊 824、置中；Dock 裡才會跟其他 App 一樣大。"""
    canvas = QImage(MAC_CANVAS, MAC_CANVAS, QImage.Format.Format_RGBA8888)
    canvas.fill(Qt.GlobalColor.transparent)
    offset = (MAC_CANVAS - MAC_TILE) // 2
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    painter.drawImage(QRect(offset, offset, MAC_TILE, MAC_TILE), tile)
    painter.end()
    return canvas


def write_icns(master: QImage) -> None:
    """iconutil 需要固定檔名的 iconset 資料夾（16～512，各有 @2x）。"""
    with tempfile.TemporaryDirectory() as tmp:
        iconset = Path(tmp) / "icon.iconset"
        iconset.mkdir()
        for size in (16, 32, 128, 256, 512):
            scaled(master, size).save(str(iconset / f"icon_{size}x{size}.png"))
            scaled(master, size * 2).save(str(iconset / f"icon_{size}x{size}@2x.png"))
        subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(ICNS)], check=True)


def _png_bytes(img: QImage) -> bytes:
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buffer, b"PNG")
    return bytes(data.data())


def write_ico(tile: QImage) -> None:
    """ICO 檔：檔頭 ＋ 每個尺寸一筆目錄 ＋ 內嵌的 PNG（Windows Vista 起支援）。"""
    images = [_png_bytes(scaled(tile, s)) for s in ICO_SIZES]
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = len(header) + 16 * len(images)
    entries = b""
    for size, png in zip(ICO_SIZES, images, strict=True):
        dim = 0 if size >= 256 else size  # 256 在 ICO 目錄裡記為 0
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(png), offset)
        offset += len(png)
    ICO.write_bytes(header + entries + b"".join(images))


def main() -> None:
    QGuiApplication.instance() or QGuiApplication(sys.argv)  # Qt 的圖片外掛需要 application
    source = QImage(str(SOURCE))
    if source.isNull():
        sys.exit(f"讀不到 {SOURCE}")
    tile = make_transparent(source)
    WINDOW_PNG.parent.mkdir(parents=True, exist_ok=True)
    scaled(tile, 512).save(str(WINDOW_PNG))
    write_ico(tile)
    if sys.platform == "darwin":
        write_icns(mac_master(tile))
    else:
        print("不是 Mac：略過 .icns（需要 iconutil）")
    print("完成：", WINDOW_PNG.relative_to(ROOT), ICO.relative_to(ROOT), ICNS.relative_to(ROOT))


if __name__ == "__main__":
    main()
