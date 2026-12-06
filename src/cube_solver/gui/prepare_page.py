"""「準備方塊」頁的左欄：由上到下就是操作順序——選輸入方式 → 輸入 → 下一步：求解。

只放控制項；解析、預覽與記號轉換在 `MainWindow`。
"""

from PySide6.QtWidgets import (
    QHBoxLayout,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from cube_solver.gui import theme
from cube_solver.gui.widgets import SegmentedControl, role_label, section_label

INPUT_LABELS = ["打亂序列", "Facelet 字串"]


def _column() -> tuple[QWidget, QVBoxLayout]:
    widget = QWidget()
    col = QVBoxLayout(widget)
    col.setContentsMargins(0, 0, 0, 0)
    col.setSpacing(theme.SPACE_SM)
    return widget, col


class PreparePage(QWidget):
    """輸入方塊狀態。輸入方式的開關放在輸入欄位正上方（親密性），主要按鈕緊接在輸入之後。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.input_switch = SegmentedControl(INPUT_LABELS)

        # 打亂序列
        self.scramble_edit = QPlainTextEdit()
        self.scramble_edit.setPlaceholderText("R U R' F2 D")
        self.scramble_edit.setFixedHeight(96)
        self.scramble_message = role_label("", "error")
        self.scramble_message.setWordWrap(True)
        self.scramble_message.hide()
        self.random_button = QPushButton("隨機打亂")
        scramble_page, col = _column()
        col.addWidget(section_label("打亂序列"))
        col.addWidget(self.scramble_edit)
        col.addWidget(self.scramble_message)
        col.addWidget(role_label("可用自訂代號，也可以包含整顆轉動 x、y、z。", "caption"))
        col.addSpacing(theme.SPACE_SM)
        row = QHBoxLayout()
        row.addWidget(self.random_button)
        row.addStretch(1)
        col.addLayout(row)

        # facelet 字串
        self.facelet_edit = QPlainTextEdit()
        self.facelet_edit.setPlaceholderText("UUUUUUUUURRRRRRRRRFFFFFFFFF…")
        self.facelet_edit.setFixedHeight(96)
        self.facelet_message = role_label("", "error")
        self.facelet_message.setWordWrap(True)
        self.facelet_message.hide()
        facelet_page, col = _column()
        col.addWidget(section_label("Facelet 字串"))
        col.addWidget(self.facelet_edit)
        col.addWidget(self.facelet_message)
        caption = role_label("54 個字元，依 U R F D L B 面的順序，每面由左上到右下。", "caption")
        caption.setWordWrap(True)
        col.addWidget(caption)
        col.addStretch(1)

        self.input_tabs = QStackedWidget()
        """輸入方式：0 打亂序列、1 facelet（與 `input_switch` 雙向同步）。"""
        self.input_tabs.addWidget(scramble_page)
        self.input_tabs.addWidget(facelet_page)
        self.input_tabs.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self.input_tabs.currentChanged.connect(self.input_switch.setCurrentIndex)
        self.input_switch.currentChanged.connect(self.input_tabs.setCurrentIndex)

        # 這一頁唯一的主要按鈕：放在流程的最後、緊接著輸入（不放到視窗另一角）
        self.next_page_button = QPushButton("下一步：求解")
        self.next_page_button.setProperty("role", "primary")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(theme.SPACE_SM)
        layout.addWidget(section_label("輸入方式"))
        switch_row = QHBoxLayout()
        switch_row.addWidget(self.input_switch)
        switch_row.addStretch(1)
        layout.addLayout(switch_row)
        layout.addSpacing(theme.SPACE_LG)
        layout.addWidget(self.input_tabs)
        layout.addSpacing(theme.SPACE_XL)
        layout.addWidget(self.next_page_button)
        layout.addStretch(1)
