"""共用小元件：步驟導覽、分段按鈕、分隔線、流式排版與標籤。

這些元件只設定 `role` property，外觀全部由 `theme.py` 決定。
"""

from PySide6.QtCore import QEvent, QMargins, QPoint, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QEnterEvent, QIcon, QMouseEvent, QPainter, QPaintEvent, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLayoutItem,
    QSplitter,
    QSplitterHandle,
    QToolButton,
    QWidget,
)

from cube_solver.gui import theme


class _ExclusiveButtons(QWidget):
    """一排互斥的按鈕（一次只選一個）；分段按鈕與步驟導覽共用這部分邏輯。"""

    currentChanged = Signal(int)
    """選中的項目改變時發出（程式設定與點選都會）。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.group = QButtonGroup(self)
        """互斥的按鈕群組（外部可接 `buttonClicked`）。"""
        self.group.setExclusive(True)
        self.buttons: list[QToolButton] = []
        self._index = 0
        self.group.idToggled.connect(self._on_toggled)

    def _add_button(self, text: str, role: str) -> QToolButton:
        button = QToolButton()
        button.setText(text)
        button.setCheckable(True)
        button.setProperty("role", role)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.group.addButton(button, len(self.buttons))
        self.buttons.append(button)
        if len(self.buttons) == 1:
            button.setChecked(True)
        return button

    def _on_toggled(self, index: int, checked: bool) -> None:
        if checked and index != self._index:
            self._index = index
            self.currentChanged.emit(index)

    def currentIndex(self) -> int:  # noqa: N802  # 與 Qt 的命名一致
        """目前選中的項目。"""
        return self._index

    def setCurrentIndex(self, index: int) -> None:  # noqa: N802
        """選取某項；與目前相同時不發出 signal。"""
        self.buttons[index].setChecked(True)


class SegmentedControl(_ExclusiveButtons):
    """分段按鈕：「這一頁的選項」。淡色軌道上選中的那段浮起來（不用外框）。"""

    def __init__(self, labels: list[str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        # 純 QWidget 預設不畫 QSS 背景，要開這個旗標軌道底色才會出現
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setProperty("role", "segmented")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)
        for label in labels:
            layout.addWidget(self._add_button(label, "segment"))


def step_badge(number: int, current: bool) -> QIcon:
    """步驟編號的圓點：目前這一步是強調色實心、白字，其他是淡灰底、次要文字色。"""
    tokens = theme.current()
    size = 20
    icon = QIcon()
    for ratio in (1.0, 2.0):
        pixmap = QPixmap(QSize(size, size) * ratio)
        pixmap.setDevicePixelRatio(ratio)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(tokens.accent if current else tokens.control))
        painter.drawEllipse(QRectF(1, 1, size - 2, size - 2))
        font = painter.font()
        font.setPixelSize(11)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(tokens.on_accent if current else tokens.text_secondary))
        painter.drawText(QRectF(0, 0, size, size), Qt.AlignmentFlag.AlignCenter, str(number))
        painter.end()
        icon.addPixmap(pixmap)
    return icon


class StepTabs(_ExclusiveButtons):
    """步驟導覽：「去哪一頁」。編號圓點 ＋ 名稱，目前頁有強調色底線，頁與頁之間以「›」表示先後。

    樣式刻意與分段按鈕不同：兩者層級不同（導覽 vs. 頁面內的選項），外觀就要明顯不同。
    """

    def __init__(self, labels: list[str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(theme.SPACE_MD)
        for i, label in enumerate(labels):
            if i:
                arrow = QLabel("›")
                arrow.setProperty("role", "muted")
                layout.addWidget(arrow)
            button = self._add_button(label, "steptab")
            button.setProperty("step", i + 1)
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            button.setIconSize(QSize(20, 20))
            layout.addWidget(button)
        self.group.idToggled.connect(lambda _i, _c: self._refresh_badges())
        self._refresh_badges()

    def _refresh_badges(self) -> None:
        for i, button in enumerate(self.buttons):
            button.setIcon(step_badge(i + 1, button.isChecked()))

    def changeEvent(self, event: QEvent) -> None:  # noqa: N802  # Qt 的命名
        """主題切換時重畫編號圓點。"""
        if event.type() == QEvent.Type.PaletteChange:
            self._refresh_badges()
        super().changeEvent(event)


class PaneHandle(QSplitterHandle):
    """分隔線：平常不畫（少用線條），滑鼠滑過或拖曳時在中央畫一條 2px 的強調色細線。

    可抓的範圍是整個 handle 寬度（8px），所以不必畫出來也好抓。
    """

    def __init__(self, orientation: Qt.Orientation, parent: QSplitter) -> None:
        super().__init__(orientation, parent)
        self.highlighted = False
        """滑鼠在上面或正在拖曳。"""
        self._pressed = False
        self.setCursor(
            Qt.CursorShape.SplitHCursor
            if orientation == Qt.Orientation.Horizontal
            else Qt.CursorShape.SplitVCursor
        )

    def _set_highlighted(self, value: bool) -> None:
        if value != self.highlighted:
            self.highlighted = value
            self.update()

    def enterEvent(self, event: QEnterEvent) -> None:  # noqa: N802  # Qt 的命名
        self._set_highlighted(True)
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:  # noqa: N802
        # 拖曳中滑鼠可能暫時離開 handle，線要一直顯示到放開為止
        self._set_highlighted(self._pressed)
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        self._pressed = True
        self._set_highlighted(True)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        self._pressed = False
        self._set_highlighted(self.underMouse())
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        splitter = self.splitter()
        if isinstance(splitter, PaneSplitter):
            splitter.handleDoubleClicked.emit()
        super().mouseDoubleClickEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        if not self.highlighted:
            return
        painter = QPainter(self)
        color = QColor(theme.current().accent)
        if self.orientation() == Qt.Orientation.Horizontal:
            painter.fillRect(QRectF(self.width() / 2 - 1, 0, 2, self.height()), color)
        else:
            painter.fillRect(QRectF(0, self.height() / 2 - 1, self.width(), 2), color)
        painter.end()


class PaneSplitter(QSplitter):
    """可拖拉的分隔區：handle 平常隱形、滑過才出現細線；雙擊 handle 發出 `handleDoubleClicked`。"""

    handleDoubleClicked = Signal()

    def __init__(self, orientation: Qt.Orientation, parent: QWidget | None = None) -> None:
        super().__init__(orientation, parent)
        self.setHandleWidth(8)

    def createHandle(self) -> QSplitterHandle:  # noqa: N802  # Qt 的命名
        return PaneHandle(self.orientation(), self)

    def drag_handle(self, position: int) -> None:
        """把第一條分隔線移到 `position`（與拖曳相同的規則，含最小寬度與收起）。"""
        self.moveSplitter(position, 1)


class FlowLayout(QLayout):
    """流式排版：由左到右排，寬度不夠就換行（解法的步驟小方塊用）。

    Qt 沒有內建，這是官方範例的精簡版。
    """

    def __init__(self, parent: QWidget | None = None, spacing: int = theme.SPACE_XS) -> None:
        super().__init__(parent)
        self._items: list[QLayoutItem] = []
        self._spacing = spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item: QLayoutItem) -> None:  # noqa: N802
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int) -> QLayoutItem | None:  # noqa: N802
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int) -> QLayoutItem | None:  # noqa: N802
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self) -> Qt.Orientation:  # noqa: N802
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        return self._arrange(QRect(0, 0, width, 0), apply=False)

    def setGeometry(self, rect: QRect) -> None:  # noqa: N802
        super().setGeometry(rect)
        self._arrange(rect, apply=True)

    def sizeHint(self) -> QSize:  # noqa: N802
        return self.minimumSize()

    def minimumSize(self) -> QSize:  # noqa: N802
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        m: QMargins = self.contentsMargins()
        return size + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _arrange(self, rect: QRect, apply: bool) -> int:
        """排列（或只計算）子元件，回傳需要的高度。"""
        m = self.contentsMargins()
        area = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, line_height = area.x(), area.y(), 0
        for item in self._items:
            hint = item.sizeHint()
            next_x = x + hint.width()
            # 這一行放不下（且不是行首）就換行
            if next_x > area.right() + 1 and line_height > 0:
                x = area.x()
                y += line_height + self._spacing
                next_x = x + hint.width()
                line_height = 0
            if apply:
                item.setGeometry(QRect(QPoint(x, y), hint))
            x = next_x + self._spacing
            line_height = max(line_height, hint.height())
        return y + line_height - rect.y() + m.bottom()


def section_label(text: str) -> QLabel:
    """區塊標題：小字、粗一級、次要文字色。用它（加上留白）取代群組外框。"""
    label = QLabel(text)
    label.setProperty("role", "section")
    return label


class SelectAllLabel(QLabel):
    """點一下就全選的唯讀文字標籤（方便整段複製）。

    放開滑鼠時如果沒有選取任何文字，代表這是單純的點擊而不是拖曳，就全選；
    拖曳選取一段時已經有選取，保留使用者選的範圍。要搭配 TextSelectableByMouse 使用。
    """

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802  # Qt 的命名
        """先交給 QLabel 處理選取，沒選到東西才全選。"""
        super().mouseReleaseEvent(event)
        if event.button() == Qt.MouseButton.LeftButton and not self.hasSelectedText():
            self.setSelection(0, len(self.text()))


def role_label(text: str, role: str) -> QLabel:
    """套用某個文字 role（caption、muted、error、warning、hero、title）的標籤。"""
    label = QLabel(text)
    label.setProperty("role", role)
    return label
