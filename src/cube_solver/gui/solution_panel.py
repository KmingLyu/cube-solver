"""「求解」頁的左側：狀態訊息、總步數、摘要、各段的步驟小方塊與「複製解法」。

層次靠字級與留白（設計原則「對比」與「親密性」）：總步數最大、段名次之、步驟與說明最小；
段與段之間的間距大於段內，不用框線。
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from cube_solver.gui import icons, theme
from cube_solver.gui.stage_text import StageView, StepItem
from cube_solver.gui.widgets import FlowLayout, role_label

EMPTY_HINT = "選好解法後按「開始求解」，結果會顯示在這裡。"


class SolutionPanel(QWidget):
    """解法面板；`stepClicked(start)` 在點選某一步時發出（`start` 為播放位置）。"""

    stepClicked = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.message_label = role_label("", "caption")
        self.message_label.setWordWrap(True)

        self.total_label = role_label("", "hero")
        self.unit_label = role_label("步", "caption")
        self.copy_button = QToolButton()
        self.copy_button.setProperty("role", "ghost")
        self.copy_button.setText("複製解法")
        self.copy_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.copy_button.setIcon(icons.icon("copy", theme.current().text_secondary))
        self.copy_button.setProperty("icon_name", "copy")
        self.summary_label = role_label("", "caption")
        self.summary_label.setWordWrap(True)
        self.optimality_label = role_label("", "caption")
        self.optimality_label.setWordWrap(True)
        self.empty_label = role_label(EMPTY_HINT, "muted")
        self.empty_label.setWordWrap(True)

        hero = QHBoxLayout()
        hero.setSpacing(theme.SPACE_SM)
        hero.addWidget(self.total_label, 0, Qt.AlignmentFlag.AlignBaseline)
        hero.addWidget(self.unit_label, 0, Qt.AlignmentFlag.AlignBaseline)
        hero.addStretch(1)
        hero.addWidget(self.copy_button, 0, Qt.AlignmentFlag.AlignVCenter)
        self._header = QWidget()
        header = QVBoxLayout(self._header)
        # 右邊留與段落相同的邊距，複製按鈕才會和各段步數的右緣對齊
        header.setContentsMargins(0, 0, theme.SPACE_SM, 0)
        header.setSpacing(theme.SPACE_XS)
        header.addLayout(hero)
        header.addWidget(self.summary_label)
        header.addWidget(self.optimality_label)

        self._stages = QWidget()
        self._stages_layout = QVBoxLayout(self._stages)
        self._stages_layout.setContentsMargins(0, 0, theme.SPACE_SM, 0)
        self._stages_layout.setSpacing(theme.SPACE_LG)
        self._stages_layout.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(self._stages)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(theme.SPACE_SM)
        layout.addWidget(self.message_label)
        layout.addWidget(self.empty_label)
        layout.addWidget(self._header)
        layout.addSpacing(theme.SPACE_MD)
        layout.addWidget(scroll, 1)

        self._steps: list[tuple[StepItem, QToolButton]] = []
        self.show_stages([], "", "", "")

    def step_buttons(self) -> list[QToolButton]:
        """所有步驟小方塊（依顯示順序；兩者並列時含標準記號那一列）。"""
        return [button for _, button in self._steps]

    def show_stages(self, views: list[StageView], total: str, summary: str, note: str) -> None:
        """顯示解法；`views` 為空代表沒有解法（顯示提示）。"""
        has = bool(views)
        self._header.setVisible(has)
        self.empty_label.setVisible(not has)
        self.total_label.setText(total)
        self.summary_label.setText(summary)
        self.optimality_label.setText(note)
        self.optimality_label.setVisible(bool(note))
        # 清掉舊的段落（最後一個是 stretch，保留）
        while self._stages_layout.count() > 1:
            item = self._stages_layout.takeAt(0)
            if item is not None and (widget := item.widget()) is not None:
                widget.deleteLater()
        self._steps = []
        for i, view in enumerate(views):
            self._stages_layout.insertWidget(i, self._stage_block(view))

    def _stage_block(self, view: StageView) -> QWidget:
        block = QWidget()
        col = QVBoxLayout(block)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(theme.SPACE_SM)
        head = QHBoxLayout()
        name = QLabel(view.name)
        name.setProperty("role", "title")
        head.addWidget(name)
        head.addStretch(1)
        head.addWidget(role_label(f"{view.length} 步", "muted"))
        col.addLayout(head)
        if not view.rows:
            col.addWidget(role_label("（不需要轉動）", "muted"))
        for row in view.rows:
            holder = QWidget()
            flow = FlowLayout(holder, spacing=theme.SPACE_XS)
            for item in row.items:
                button = QToolButton()
                button.setText(item.label)
                button.setProperty("role", "step")
                button.setProperty("secondary", row.secondary)
                button.setCheckable(True)
                button.setCursor(Qt.CursorShape.PointingHandCursor)
                button.clicked.connect(lambda _c=False, s=item.start: self.stepClicked.emit(s))
                flow.addWidget(button)
                self._steps.append((item, button))
            col.addWidget(holder)
        return block

    def set_current(self, index: int | None) -> None:
        """標示播放位置 `index`（下一個要執行的轉動）所在的步驟；None 或結尾時都不標示。"""
        for item, button in self._steps:
            button.setChecked(index is not None and item.covers(index))
