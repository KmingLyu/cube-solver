"""3D 方塊的繪製與轉層動畫（pyqtgraph 的 OpenGL 元件）。

26 顆小方塊各是一個 mesh，固定在「家」的位置；畫面上的顏色來自 `CubeModel`。
轉動時只對受影響那一層的 mesh 套用旋轉，角度隨時間內插；轉完後把新的狀態寫回，
各 mesh 回到家的位置並重新上色。這樣不必追蹤每顆小方塊跑到哪裡。

座標換算：模型是 y 朝上（x→R、y→U、z→F），pyqtgraph 是 z 朝上，
所以模型的 (x, y, z) 畫在 (x, -z, y)。這是一個旋轉（行列式為 1），轉動方向不會反過來。
"""

import time
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pyqtgraph.opengl as gl
from PySide6.QtCore import QEvent, QTimer
from PySide6.QtGui import QColor, QVector3D

from cube_solver.colors.scheme import RGBA, STANDARD, ColorScheme
from cube_solver.gui import theme
from cube_solver.gui.cube_model import CubeModel, Vec, turn_for

Rgba = tuple[float, float, float, float]
INNER = (0.08, 0.08, 0.08, 1.0)
"""小方塊內側（沒有貼紙）的顏色。"""
UNFILLED = (0.55, 0.55, 0.58, 1.0)
"""顏色編輯時還沒填的格子（灰色）。"""
HALF = 0.47
"""小方塊的半邊長；小於 0.5，讓相鄰小方塊之間有一點縫隙。"""
FRAME_MS = 16
"""動畫每一格的間隔（約 60 fps）。"""
DEFAULT_CAMERA = {"distance": 9, "elevation": 28, "azimuth": -60}
"""預設視角：可以同時看到上、前、右三面。「重設視角」回到這裡。"""

_DIRECTIONS: tuple[Vec, ...] = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
_AXES_GL = ((1, 0, 0), (0, 0, 1), (0, -1, 0))
"""模型的 x、y、z 軸在 pyqtgraph 中的方向。"""


def background_rgb(tokens: theme.Tokens) -> tuple[int, int, int]:
    """主題 → 3D 背景色（0～255 的 RGB）。淺色模式用淺灰、深色模式用近黑，讓方塊跟著主題。"""
    color = QColor(tokens.view)
    return (color.red(), color.green(), color.blue())


@dataclass
class _Animation:
    """進行中的一步動畫。"""

    pose: Callable[[float], None]
    """依進度（0～1）擺放受影響的小方塊。"""
    start: float
    duration: float
    after: CubeModel
    done: Callable[[], None]


def face_rgba(scheme: ColorScheme) -> dict[str, Rgba]:
    """面代號 → 繪圖顏色。貼紙記的是「原本屬於哪一面」，換配色只要換這張對照表。"""
    return {face: RGBA[color] for face, color in scheme.faces.items()}


def to_gl(v: tuple[float, float, float]) -> tuple[float, float, float]:
    """模型座標（y 朝上）→ pyqtgraph 座標（z 朝上）。"""
    x, y, z = v
    return (x, -z, y)


def _cube_mesh() -> tuple[np.ndarray, np.ndarray]:
    """一顆小方塊的頂點與三角形；每個方向 2 個三角形，順序與 `_DIRECTIONS` 相同。"""
    vertices: list[tuple[float, float, float]] = []
    faces: list[tuple[int, int, int]] = []
    for nx, ny, nz in _DIRECTIONS:
        # 找出與法向量垂直的兩個方向，組成該面的 4 個角
        normal = np.array([nx, ny, nz], dtype=float)
        u = np.array([ny != 0 or nz != 0, nx != 0, 0], dtype=float)
        u = u / np.linalg.norm(u)
        w = np.cross(normal, u)
        base = len(vertices)
        for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            p = HALF * (normal + a * u + b * w)
            vertices.append(to_gl((p[0], p[1], p[2])))
        faces += [(base, base + 1, base + 2), (base, base + 2, base + 3)]
    return np.array(vertices), np.array(faces)


class CubeView(gl.GLViewWidget):
    """可用滑鼠拖曳旋轉視角的 3D 方塊。"""

    def __init__(self) -> None:
        super().__init__()
        self.reset_camera()
        self.setBackgroundColor(background_rgb(theme.current()))
        self.setMinimumSize(360, 360)
        self._vertices, self._faces = _cube_mesh()
        self._items: dict[Vec, gl.GLMeshItem] = {}
        for x in (-1, 0, 1):
            for y in (-1, 0, 1):
                for z in (-1, 0, 1):
                    if (x, y, z) == (0, 0, 0):
                        continue  # 正中心看不到，不畫
                    item = gl.GLMeshItem(
                        vertexes=self._vertices,
                        faces=self._faces,
                        faceColors=np.array([INNER] * len(self._faces)),
                        smooth=False,
                        # 不畫三角形的邊（否則每張貼紙會出現對角線）；小方塊之間的縫隙就是黑框
                        glOptions="opaque",
                    )
                    self.addItem(item)
                    self._items[(x, y, z)] = item
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._anim: _Animation | None = None
        self._colors = face_rgba(STANDARD)
        self._model = CubeModel()
        self.set_model(self._model)

    # ── 靜態顯示 ──────────────────────────────────────────────────

    def set_model(self, model: CubeModel) -> None:
        """立刻顯示某個狀態（沒有動畫）；進行中的動畫會被取消。"""
        self._timer.stop()
        self._anim = None
        self._model = model.copy()  # 換配色時要用目前的狀態重畫
        for pos, stickers in model.cubies().items():
            colors = []
            for direction in _DIRECTIONS:
                if direction in stickers:
                    # 找不到面代號（顏色編輯中還沒填的 `.`）就畫成灰色
                    color = self._colors.get(stickers[direction], UNFILLED)
                else:
                    color = INNER
                colors += [color, color]  # 每面 2 個三角形
            item = self._items[pos]
            item.setMeshData(
                vertexes=self._vertices, faces=self._faces, faceColors=np.array(colors)
            )
            item.resetTransform()
            item.translate(*to_gl(pos))

    def changeEvent(self, event: QEvent) -> None:  # noqa: N802  # Qt 的命名
        """App 的 palette 換了（主題切換）就跟著換背景色。"""
        if event.type() == QEvent.Type.PaletteChange:
            self.setBackgroundColor(background_rgb(theme.current()))
        super().changeEvent(event)

    def set_colors(self, scheme: ColorScheme) -> None:
        """換顏色配置並用目前的狀態重畫（方塊狀態不變）。"""
        self._colors = face_rgba(scheme)
        self.set_model(self._model)

    def reset_camera(self) -> None:
        """視角回到預設方位：旋轉、縮放與平移都還原，不影響方塊狀態與動畫。"""
        self.opts["center"] = QVector3D(0, 0, 0)
        self.setCameraPosition(**DEFAULT_CAMERA)

    # ── 動畫 ──────────────────────────────────────────────────────

    def is_animating(self) -> bool:
        """是否正在播放一步的動畫。"""
        return self._anim is not None

    def animate(
        self, token: str, duration: float, after: CubeModel, done: Callable[[], None]
    ) -> None:
        """播放一步轉動的動畫；結束時顯示 `after` 並呼叫 `done`。"""
        turn = turn_for(token)
        axis_gl = _AXES_GL[turn.axis]
        moving = [(pos, item) for pos, item in self._items.items() if pos[turn.axis] in turn.layers]
        total = 90.0 * turn.quarters

        def pose(progress: float) -> None:
            # 先移到家的位置，再繞「原點」轉：整層一起繞方塊中心旋轉
            eased = 0.5 - 0.5 * np.cos(np.pi * progress)  # 頭尾放慢，看起來比較自然
            for pos, item in moving:
                item.resetTransform()
                item.translate(*to_gl(pos))
                item.rotate(total * eased, *axis_gl, local=False)

        self._anim = _Animation(pose, time.perf_counter(), max(duration, 0.01), after, done)
        self._timer.start(FRAME_MS)

    def _tick(self) -> None:
        anim = self._anim
        if anim is None:
            return
        progress = min(1.0, (time.perf_counter() - anim.start) / anim.duration)
        anim.pose(progress)
        if progress >= 1.0:
            self.set_model(anim.after)  # 也會停止計時器、清掉 _anim
            anim.done()
