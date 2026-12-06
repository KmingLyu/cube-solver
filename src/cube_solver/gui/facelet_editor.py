"""顏色編輯器：用十字展開圖與色票填入方塊的樣子，取代手打 54 字元的 facelet 字串。

這個檔案分兩部分：
- `EditorState`：純 Python 的狀態、合法性檢查與復原堆疊（不依賴 widget，方便測試）
- 介面元件（展開圖、色票、按鈕列）在下方

格子的順序與 facelet 字串相同：U R F D L B 六面，每面由左上到右下。
每格記的是「這是哪一面中心的顏色」（URFDLB），未填為 `.`；顏色由顏色配置決定，
所以換配置只要重新上色，狀態本身不變。
"""

from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QIcon,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPen,
    QPixmap,
    QResizeEvent,
)
from PySide6.QtWidgets import (
    QButtonGroup,
    QGridLayout,
    QHBoxLayout,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from cube_solver import api
from cube_solver.colors import scheme
from cube_solver.errors import CubeSolverError
from cube_solver.gui import theme
from cube_solver.gui.widgets import role_label, section_label

FACES = "URFDLB"
UNFILLED = "."
"""未填的格子。"""
CENTER_INDICES = tuple(i * 9 + 4 for i in range(6))
"""6 個中心格在 facelet 字串中的位置；中心格決定各面的顏色，不能改。"""
CELL_COUNT = 54


@dataclass(frozen=True)
class Check:
    """即時檢查的結果。"""

    kind: str
    """`incomplete`（還有沒填的）、`over`（某色超過 9 格）、`invalid`（填滿但不合法）、`ok`。"""
    message: str

    @property
    def is_error(self) -> bool:
        """是否用錯誤樣式顯示（還沒填完只是提示，不算錯誤）。"""
        return self.kind in ("over", "invalid")


def initial_text() -> str:
    """只有中心格有顏色的狀態：方便照著實體方塊從頭填。"""
    cells = [UNFILLED] * CELL_COUNT
    for face, i in zip(FACES, CENTER_INDICES, strict=True):
        cells[i] = face
    return "".join(cells)


class EditorState:
    """54 格的編輯狀態，加上復原／重做。

    低階的 `set`、`clear`、`load` 不記錄復原；要記錄就包在 `step()` 裡
    （或用 `begin_step()`／`end_step()` 跨越多個事件，例如一次拖曳）。
    """

    def __init__(self) -> None:
        self._cells = list(initial_text())
        self._undo: list[str] = []
        self._redo: list[str] = []
        self._step_start: str | None = None

    # ── 讀取 ──────────────────────────────────────────────────────

    def text(self) -> str:
        """目前的 54 個字元（URFDLB 或 `.`）。"""
        return "".join(self._cells)

    def get(self, index: int) -> str:
        """某一格。"""
        return self._cells[index]

    def counts(self) -> dict[str, int]:
        """每種顏色（以面代號表示）已用幾格，含中心格。"""
        return {face: self._cells.count(face) for face in FACES}

    def missing(self) -> int:
        """還有幾格沒填。"""
        return self._cells.count(UNFILLED)

    def facelets(self) -> str | None:
        """填滿時回傳 facelet 字串，否則 None。"""
        return None if self.missing() else self.text()

    # ── 修改 ──────────────────────────────────────────────────────

    def set(self, index: int, face: str) -> bool:
        """填色；中心格不能改。回傳是否真的改變了。"""
        if index in CENTER_INDICES or self._cells[index] == face:
            return False
        self._cells[index] = face
        return True

    def clear(self, index: int) -> bool:
        """清除一格（變回未填）；中心格不能清。回傳是否真的改變了。"""
        return self.set(index, UNFILLED)

    def load(self, text: str) -> None:
        """整個換成 `text`（URFDLB 或 `.`）；中心格必須是 URFDLB 的順序。"""
        if len(text) != CELL_COUNT or any(c not in FACES + UNFILLED for c in text):
            raise ValueError("需要 54 個 URFDLB 或 . 的字元")
        if any(text[i] != face for face, i in zip(FACES, CENTER_INDICES, strict=True)):
            raise ValueError("中心格必須依序是 U R F D L B")
        self._cells = list(text)

    # ── 檢查 ──────────────────────────────────────────────────────

    def check(self, names: dict[str, str]) -> Check:
        """即時檢查。`names` 是「面 → 顏色名稱」（依目前顏色配置），用來寫訊息。

        先查超過 9 格（即使還沒填完，多填就是錯）；再查是否填完；填完才交給核心檢查合法性。
        """
        over = [(face, n) for face, n in self.counts().items() if n > 9]
        if over:
            detail = "、".join(f"{names[face]}色有 {n} 格" for face, n in over)
            return Check("over", f"{detail}，每種顏色只能有 9 格")
        missing = self.missing()
        if missing:
            return Check("incomplete", f"還差 {missing} 格沒填")
        try:
            api.parse_state(self.text())
        except CubeSolverError as e:
            return Check("invalid", str(e))
        return Check("ok", "已填好，可以求解")

    # ── 復原／重做 ────────────────────────────────────────────────

    def begin_step(self) -> None:
        """開始一步（記下修改前的狀態）。"""
        self._step_start = self.text()

    def end_step(self) -> None:
        """結束一步；狀態有變才推進復原堆疊，並清掉重做。"""
        before, self._step_start = self._step_start, None
        if before is not None and before != self.text():
            self._undo.append(before)
            self._redo.clear()

    @contextmanager
    def step(self) -> Generator[None]:
        """把區塊內的修改記成一步。"""
        self.begin_step()
        try:
            yield
        finally:
            self.end_step()

    def can_undo(self) -> bool:
        return bool(self._undo)

    def can_redo(self) -> bool:
        return bool(self._redo)

    def undo(self) -> bool:
        """復原一步；沒有可復原的回傳 False。"""
        if not self._undo:
            return False
        self._redo.append(self.text())
        self._cells = list(self._undo.pop())
        return True

    def redo(self) -> bool:
        """重做一步；沒有可重做的回傳 False。"""
        if not self._redo:
            return False
        self._undo.append(self.text())
        self._cells = list(self._redo.pop())
        return True


# ══ 介面元件 ═══════════════════════════════════════════════════════

FACE_ORIGINS = {"U": (0, 3), "L": (3, 0), "F": (3, 3), "R": (3, 6), "B": (3, 9), "D": (6, 3)}
"""十字展開圖中各面左上角在 12×9 格網的位置（列、欄）：U 在上，L F R B 一排，D 在下。"""
CELL_GAP = 3
"""同一面格子之間的間距。"""
FACE_GAP = 6
"""面與面之間多留的間距：靠留白分出六個面，不畫外框。"""
MIN_CELL, MAX_CELL = 18, 34


def _grid_position(index: int) -> tuple[int, int]:
    """facelet 位置 → 展開圖格網的（列、欄）。"""
    face, k = FACES[index // 9], index % 9
    row, col = FACE_ORIGINS[face]
    return row + k // 3, col + k % 3


def _rgb(color_key: str) -> QColor:
    return QColor.fromRgbF(*scheme.RGBA[color_key])


class NetView(QWidget):
    """十字展開圖：點一下上色、按住拖曳連續上色、右鍵清除；中心格不能改。

    整張圖自己畫，而不是 54 個按鈕：按鈕在拖曳時會抓住滑鼠，收不到經過其他格子的事件。
    """

    edited = Signal()
    """狀態被滑鼠改變了。"""

    def __init__(self, state: EditorState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._colors: dict[str, QColor] = {}
        self.current_face = "U"
        self._dragging = False
        self._rects: list[QRectF] = []
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        # 高度依寬度決定（格子大小跟著寬度變），版面才不會多分高度給它
        policy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)
        self._layout_cells(self._cell_size_for(12 * 28))

    def set_colors(self, colors: dict[str, QColor]) -> None:
        """面代號 → 顯示顏色（依顏色配置）。"""
        self._colors = colors
        self.update()

    # ── 幾何 ──────────────────────────────────────────────────────

    @staticmethod
    def _cell_size_for(width: int) -> int:
        # 12 欄格子 ＋ 11 個格間距 ＋ 3 個面間距要放進寬度裡
        usable = width - 11 * CELL_GAP - 3 * FACE_GAP
        return max(MIN_CELL, min(MAX_CELL, usable // 12))

    def _layout_cells(self, cell: int) -> None:
        self._cell = cell
        self._rects = []
        for index in range(CELL_COUNT):
            row, col = _grid_position(index)
            x = col * (cell + CELL_GAP) + (col // 3) * FACE_GAP
            y = row * (cell + CELL_GAP) + (row // 3) * FACE_GAP
            self._rects.append(QRectF(x, y, cell, cell))

    def _net_size(self, cell: int) -> QSize:
        return QSize(
            12 * cell + 11 * CELL_GAP + 3 * FACE_GAP, 9 * cell + 8 * CELL_GAP + 2 * FACE_GAP
        )

    def sizeHint(self) -> QSize:  # noqa: N802  # Qt 的命名
        return self._net_size(28)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return self._net_size(MIN_CELL)

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        return self._net_size(self._cell_size_for(width)).height()

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        cell = self._cell_size_for(self.width())
        self._layout_cells(cell)
        # 放在 QStackedWidget 裡時，heightForWidth 不會往上傳；直接要求需要的高度，
        # 格子變大時最下面一排才不會被切掉（高度只跟寬度有關，不會互相牽動）
        self.setMinimumHeight(self._net_size(cell).height())
        super().resizeEvent(event)

    def cell_rect(self, index: int) -> QRectF:
        """某一格在元件中的位置（測試用）。"""
        return self._rects[index]

    def cell_at(self, pos: QPointF) -> int | None:
        """滑鼠位置 → 格子 index（不在任何格子上時為 None）。"""
        for index, rect in enumerate(self._rects):
            if rect.contains(pos):
                return index
        return None

    def cell_color(self, index: int) -> QColor:
        """某一格目前畫的顏色。"""
        face = self._state.get(index)
        return self._colors.get(face, QColor(theme.current().control))

    # ── 繪圖 ──────────────────────────────────────────────────────

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        tokens = theme.current()
        empty_pen = QPen(QColor(tokens.text_muted), 1, Qt.PenStyle.DashLine)
        for index, rect in enumerate(self._rects):
            if self._state.get(index) == UNFILLED:
                # 未填：空心虛線框，和任何顏色（包括白色）都分得開
                painter.setPen(empty_pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), 4, 4)
                painter.setPen(Qt.PenStyle.NoPen)
                continue
            color = self.cell_color(index)
            # 同色、稍深的細邊：白色貼紙放在白色背景上也看得清楚
            painter.setPen(QPen(color.darker(120), 1))
            painter.setBrush(color)
            painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), 4, 4)
            painter.setPen(Qt.PenStyle.NoPen)
            if index in CENTER_INDICES:
                # 中心格畫一個小圓點：表示固定、不能改
                painter.setBrush(QColor(0, 0, 0, 60) if not tokens.dark else QColor(0, 0, 0, 90))
                r = rect.width() / 8
                painter.drawEllipse(rect.center(), r, r)
        painter.end()

    # ── 滑鼠 ──────────────────────────────────────────────────────

    def _paint_cell(self, index: int | None) -> None:
        if index is not None and self._state.set(index, self.current_face):
            self.update()
            self.edited.emit()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        index = self.cell_at(event.position())
        if event.button() == Qt.MouseButton.RightButton:
            if index is not None:
                with self._state.step():
                    changed = self._state.clear(index)
                if changed:
                    self.update()
                    self.edited.emit()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            # 按下到放開算一步：拖過很多格，復原一次就全部還原
            self._dragging = True
            self._state.begin_step()
            self._paint_cell(index)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        index = self.cell_at(event.position())
        if self._dragging:
            self._paint_cell(index)
        locked = index in CENTER_INDICES
        self.setCursor(
            Qt.CursorShape.ForbiddenCursor if locked else Qt.CursorShape.PointingHandCursor
        )

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            self._state.end_step()
            self.edited.emit()


def _swatch_icon(color: QColor, outline: QColor) -> QIcon:
    icon = QIcon()
    for ratio in (1.0, 2.0):
        pixmap = QPixmap(QSize(16, 16) * ratio)
        pixmap.setDevicePixelRatio(ratio)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(outline, 1))  # 白色在淺色背景上需要一圈淡邊才看得到
        painter.setBrush(color)
        painter.drawRoundedRect(QRectF(1.5, 1.5, 13, 13), 3, 3)
        painter.end()
        icon.addPixmap(pixmap)
    return icon


class FaceletEditor(QWidget):
    """顏色編輯器：色票 ＋ 展開圖 ＋ 檢查訊息 ＋ 按鈕列。

    由上到下是操作順序：選色 → 在展開圖上填 → 看檢查結果 → 需要時清除／重設／從打亂載入。
    """

    changed = Signal()
    """狀態改變（上色、清除、重設、載入、復原…）。"""
    loadFromScrambleRequested = Signal()
    """按了「從打亂載入」：由主視窗把目前打亂序列的結果交給 `load()`。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.state = EditorState()
        self._names: dict[str, str] = {}
        self.net = NetView(self.state)
        self.swatch_group = QButtonGroup(self)
        self.swatch_group.setExclusive(True)
        self.swatches: list[QToolButton] = []
        # 3 個一排、共兩排：一排 6 個在左欄放不下（文字會被截掉）
        swatch_grid = QGridLayout()
        swatch_grid.setHorizontalSpacing(theme.SPACE_XS)
        swatch_grid.setVerticalSpacing(theme.SPACE_XS)
        for i in range(len(FACES)):
            button = QToolButton()
            button.setCheckable(True)
            button.setProperty("role", "swatch")
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            button.setToolTip(f"按 {i + 1} 選這個顏色")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            self.swatch_group.addButton(button, i)
            swatch_grid.addWidget(button, i // 3, i % 3, Qt.AlignmentFlag.AlignLeft)
            self.swatches.append(button)
        swatch_grid.setColumnStretch(3, 1)
        self.swatches[0].setChecked(True)
        self.check_label = role_label("", "muted")
        self.check_label.setWordWrap(True)
        self.clear_button = QPushButton("清除全部")
        self.reset_button = QPushButton("重設為復原")
        self.load_button = QPushButton("從打亂載入")
        buttons = QHBoxLayout()
        buttons.setSpacing(theme.SPACE_SM)
        for button in (self.clear_button, self.reset_button, self.load_button):
            button.setProperty("role", "ghost")
            buttons.addWidget(button)
        buttons.addStretch(1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(theme.SPACE_SM)
        layout.addWidget(section_label("顏色"))
        layout.addLayout(swatch_grid)
        layout.addSpacing(theme.SPACE_SM)
        layout.addWidget(self.net)
        layout.addWidget(self.check_label)
        layout.addSpacing(theme.SPACE_SM)
        layout.addLayout(buttons)
        layout.addStretch(1)

        self.swatch_group.idClicked.connect(self.select_color)
        self.net.edited.connect(self.refresh)
        self.clear_button.clicked.connect(self.clear_all)
        self.reset_button.clicked.connect(self.reset_solved)
        self.load_button.clicked.connect(self.loadFromScrambleRequested)
        self.set_scheme(scheme.STANDARD)

    # ── 顏色配置與選色 ────────────────────────────────────────────

    def set_scheme(self, color_scheme: scheme.ColorScheme) -> None:
        """依顏色配置上色；編輯中的狀態不變。"""
        self._scheme = color_scheme
        self._names = {face: scheme.COLOR_NAMES[c] for face, c in color_scheme.faces.items()}
        self.net.set_colors({face: _rgb(c) for face, c in color_scheme.faces.items()})
        self.refresh(emit=False)

    def select_color(self, index: int) -> None:
        """選第 `index` 個色票（0～5，依 U R F D L B）。"""
        self.swatches[index].setChecked(True)
        self.net.current_face = FACES[index]

    def current_face(self) -> str:
        """目前選中的顏色（以面代號表示）。"""
        return self.net.current_face

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802  # Qt 的命名
        """數字鍵 1～6 選色（焦點在編輯器裡時）。"""
        key = event.key()
        if Qt.Key.Key_1 <= key <= Qt.Key.Key_6:
            self.select_color(key - Qt.Key.Key_1)
            return
        super().keyPressEvent(event)

    # ── 整體操作（各算一步，可以復原） ──────────────────────────────

    def load(self, text: str) -> None:
        """整個換成 `text`（URFDLB；可含 `.`）。"""
        with self.state.step():
            self.state.load(text)
        self.refresh()

    def clear_all(self) -> None:
        """只留中心格。"""
        self.load(initial_text())

    def reset_solved(self) -> None:
        """填成復原狀態。"""
        self.load("".join(face * 9 for face in FACES))

    def undo(self) -> bool:
        """復原一步。"""
        done = self.state.undo()
        self.refresh()
        return done

    def redo(self) -> bool:
        """重做一步。"""
        done = self.state.redo()
        self.refresh()
        return done

    # ── 檢查與顯示 ────────────────────────────────────────────────

    def show_error(self, text: str) -> None:
        """在檢查訊息處顯示一則錯誤（例如貼上或從打亂載入失敗）；下次修改時恢復成檢查結果。"""
        self.check_label.setText(text)
        theme.set_role(self.check_label, "error")

    def check(self) -> Check:
        """依目前顏色配置的顏色名稱做即時檢查。"""
        return self.state.check(self._names)

    def refresh(self, emit: bool = True) -> None:
        """更新色票的用量、檢查訊息與展開圖。"""
        counts = self.state.counts()
        tokens = theme.current()
        for button, face in zip(self.swatches, FACES, strict=True):
            color_key = self._scheme.faces[face]
            button.setText(f"{self._names[face]} {counts[face]}/9")
            button.setIcon(_swatch_icon(_rgb(color_key), QColor(tokens.control_hover)))
        result = self.check()
        self.check_label.setText(result.message)
        theme.set_role(self.check_label, "error" if result.is_error else "muted")
        self.net.update()
        if emit:
            self.changed.emit()
