"""「求解」頁左欄上方的設定表單：解法、策略、限定轉法（收在彈出面板），下面是唯一的主要按鈕「開始求解」。

由上到下就是操作順序：先設定、再求解，結果接在下面（`SolutionPanel`）。
"""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLineEdit,
    QMenu,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

from cube_solver.gui import theme
from cube_solver.gui.widgets import role_label, section_label

FACES = "URFDLB"
STRATEGIES = [("ida", "IDA*（保證最佳，較慢）"), ("kociemba", "Kociemba（快速，不保證最佳）")]


class PopupField(QComboBox):
    """外觀是下拉選單、點了打開自訂面板（`menu`）的欄位；顯示的文字由程式設定。"""

    def __init__(self, menu: QMenu, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._menu = menu
        self.addItem("")

    def text(self) -> str:
        """目前顯示的文字。"""
        return self.currentText()

    def setText(self, text: str) -> None:  # noqa: N802  # 與 Qt 的命名一致
        """設定顯示的文字。"""
        self.setItemText(0, text)

    def showPopup(self) -> None:  # noqa: N802
        """不顯示選項清單，改在欄位下方打開設定面板。"""
        self._menu.setMinimumWidth(self.width())
        self._menu.popup(self.mapToGlobal(self.rect().bottomLeft()))


class SolveBar(QWidget):
    """求解設定；`restrictionChanged` 在限定轉法有任何變動時發出。"""

    restrictionChanged = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.method_combo = QComboBox()
        self.strategy_label = role_label("策略", "caption")
        self.strategy_combo = QComboBox()
        for value, label in STRATEGIES:
            self.strategy_combo.addItem(label, value)

        # 限定轉法平常收起來：大多數人用不到，攤開會讓頂部列太擠
        self.face_checks: dict[str, QCheckBox] = {}
        faces_row = QHBoxLayout()
        faces_row.setSpacing(theme.SPACE_MD)
        for face in FACES:
            check = QCheckBox(face)
            check.setChecked(True)
            check.toggled.connect(self.restrictionChanged)
            self.face_checks[face] = check
            faces_row.addWidget(check)
        self.allowed_edit = QLineEdit()
        self.allowed_edit.setPlaceholderText("<R,U> 或 R U2 F")
        self.allowed_edit.textChanged.connect(self.restrictionChanged)
        self.rotations_check = QCheckBox("允許整顆轉動（x/y/z）")
        panel = QWidget()
        col = QVBoxLayout(panel)
        col.setContentsMargins(theme.SPACE_MD, theme.SPACE_MD, theme.SPACE_MD, theme.SPACE_MD)
        col.setSpacing(theme.SPACE_SM)
        col.addWidget(section_label("可以轉的面"))
        col.addLayout(faces_row)
        col.addSpacing(theme.SPACE_SM)
        col.addWidget(section_label("或直接輸入（優先）"))
        col.addWidget(self.allowed_edit)
        col.addSpacing(theme.SPACE_SM)
        col.addWidget(self.rotations_check)
        menu = QMenu(self)
        action = QWidgetAction(menu)
        action.setDefaultWidget(panel)
        menu.addAction(action)
        # 做成下拉選單的樣子（與上面兩個完全一致），點了打開設定面板
        self.restrict_button = PopupField(menu)

        self.solve_button = QPushButton("開始求解")
        self.solve_button.setProperty("role", "primary")
        self.solve_button.setDefault(True)

        self.solve_button.setMinimumHeight(34)

        # 標籤一欄、控制項一欄（左緣對齊）；控制項撐滿欄寬，主要按鈕也一樣寬，左右兩緣都對齊
        form = QGridLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setHorizontalSpacing(theme.SPACE_MD)
        form.setVerticalSpacing(theme.SPACE_SM)
        form.setColumnStretch(1, 1)
        for row, (label, control) in enumerate(
            [
                (role_label("解法", "caption"), self.method_combo),
                (self.strategy_label, self.strategy_combo),
                (role_label("限定轉法", "caption"), self.restrict_button),
            ]
        ):
            form.addWidget(label, row, 0)
            form.addWidget(control, row, 1)
            control.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addLayout(form)
        layout.addSpacing(theme.SPACE_MD)
        layout.addWidget(self.solve_button)

        self.restrictionChanged.connect(self._update_restrict_text)
        self._update_restrict_text()

    def allowed_moves(self) -> str | None:
        """限定轉法：文字優先；沒填文字時用勾選的面；全部勾選代表不限定。"""
        text = self.allowed_edit.text().strip()
        if text:
            return text
        faces = [f for f, check in self.face_checks.items() if check.isChecked()]
        if len(faces) == len(FACES):
            return None
        return f"<{','.join(faces)}>"

    def _update_restrict_text(self) -> None:
        allowed = self.allowed_moves()
        self.restrict_button.setText(allowed if allowed else "不限定")
