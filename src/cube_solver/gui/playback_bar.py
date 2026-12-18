"""3D 方塊下方的播放區：分段時間軸、播放鍵、目前步數與速度。"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QShowEvent
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from cube_solver.gui import icons, theme
from cube_solver.gui.player import MAX_SPEED, MIN_SPEED
from cube_solver.gui.widgets import role_label

SPEED_STEP = 0.25
"""速度滑桿的刻度：0.25× 一格。"""

STEP_LABEL_SAMPLE = "999 / 999"
"""步數標籤至少要放得下的文字（三位數）。"""

SPEED_SLIDER_MIN_WIDTH = 64
SPEED_SLIDER_MAX_WIDTH = 120


def icon_button(name: str, tip: str) -> QToolButton:
    """只有圖示的按鈕；`toolTip` 與 `accessibleName` 說明用途（也方便測試找到它）。"""
    button = QToolButton()
    button.setProperty("role", "icon")
    button.setProperty("icon_name", name)
    button.setToolTip(tip)
    button.setAccessibleName(tip)
    button.setIcon(icons.icon(name, theme.current().text))
    button.setIconSize(icons.ICON_SIZE)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


class PlaybackBar(QWidget):
    """播放控制。時間軸的分段由主視窗依解法建立（`timeline` 版面）。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        # 分段時間軸：每段一條細色塊，寬度依步數；目前這段用強調色
        self.timeline = QHBoxLayout()
        self.timeline.setSpacing(2)
        self.timeline_buttons: list[QPushButton] = []

        self.start_button = icon_button("to-start", "回到開頭")
        self.prev_button = icon_button("prev", "上一步")
        self.play_button = icon_button("play", "播放")
        self.next_button = icon_button("next", "下一步")
        self.end_button = icon_button("to-end", "跳到結尾")
        self.step_label = role_label("", "muted")
        self._reserve_step_width()
        self.speed_slider = QSlider(Qt.Orientation.Horizontal)
        self.speed_slider.setRange(round(MIN_SPEED / SPEED_STEP), round(MAX_SPEED / SPEED_STEP))
        self.speed_slider.setValue(round(1 / SPEED_STEP))
        # 空間不夠時由滑桿先縮短（120 → 64），播放鍵與步數維持原樣
        self.speed_slider.setMinimumWidth(SPEED_SLIDER_MIN_WIDTH)
        self.speed_slider.setMaximumWidth(SPEED_SLIDER_MAX_WIDTH)
        self.speed_label = QLabel("1×")
        self.speed_label.setMinimumWidth(36)

        controls = QHBoxLayout()
        controls.setSpacing(theme.SPACE_XS)
        for button in (
            self.start_button,
            self.prev_button,
            self.play_button,
            self.next_button,
            self.end_button,
        ):
            controls.addWidget(button)
        controls.addSpacing(theme.SPACE_MD)
        controls.addWidget(self.step_label)
        controls.addStretch(1)
        controls.addWidget(role_label("速度", "caption"))
        controls.addWidget(self.speed_slider)
        controls.addWidget(self.speed_label)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(theme.SPACE_SM)
        layout.addLayout(self.timeline)
        layout.addLayout(controls)

    def _reserve_step_width(self) -> None:
        """先留好三位數「999 / 999」的寬度：右欄很窄時步數才不會被截斷。

        字級來自主題的 QSS，要先 ensurePolished() 套上樣式，量到的寬度才準。
        """
        self.step_label.ensurePolished()
        self.step_label.setMinimumWidth(
            self.step_label.fontMetrics().horizontalAdvance(STEP_LABEL_SAMPLE)
        )

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802  # Qt 的命名
        """顯示時重量一次：建立之後才套用（或切換）主題時，字級可能不同。"""
        self._reserve_step_width()
        super().showEvent(event)

    def set_playing(self, playing: bool) -> None:
        """播放中顯示暫停圖示，反之顯示播放圖示。"""
        name, tip = ("pause", "暫停") if playing else ("play", "播放")
        self.play_button.setProperty("icon_name", name)
        self.play_button.setIcon(icons.icon(name, theme.current().text))
        self.play_button.setToolTip(tip)
        self.play_button.setAccessibleName(tip)

    def build_timeline(self, stages: list[tuple[str, int]], on_click) -> None:  # noqa: ANN001
        """依各段（名稱、步數）重建時間軸；點某段呼叫 `on_click(段的 index)`。"""
        for button in self.timeline_buttons:
            self.timeline.removeWidget(button)
            button.deleteLater()
        self.timeline_buttons = []
        for i, (name, count) in enumerate(stages):
            button = QPushButton(name)
            button.setProperty("role", "stagebar")
            button.setCheckable(True)
            button.setToolTip(f"{name}：{count} 步")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _checked=False, i=i: on_click(i))
            self.timeline.addWidget(button, max(1, count))
            self.timeline_buttons.append(button)
