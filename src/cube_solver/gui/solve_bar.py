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
    QToolButton,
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
    collapsedChanged = Signal(bool)
    """設定摺疊或展開時發出（參數為是否摺疊）。"""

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
        # 設定可以摺疊成一行摘要，讓下面的解法列表變高；「開始求解」在摺疊範圍之外，永遠看得到
        self.form_box = QWidget()
        self.form_box.setLayout(form)
        self.settings_toggle = QToolButton()
        self.settings_toggle.setProperty("role", "ghost")
        self.summary_button = QPushButton()
        """摺疊時顯示的摘要（解法・策略・限定轉法），點了就展開。"""
        self.summary_button.setProperty("role", "summary")
        self.summary_button.setToolTip("展開求解設定")
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.addWidget(section_label("求解設定"))
        header.addStretch(1)
        header.addWidget(self.settings_toggle)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addLayout(header)
        layout.addSpacing(theme.SPACE_SM)
        layout.addWidget(self.form_box)
        layout.addWidget(self.summary_button)
        layout.addSpacing(theme.SPACE_MD)
        layout.addWidget(self.solve_button)

        self.restrictionChanged.connect(self._update_restrict_text)
        self.restrictionChanged.connect(self._update_summary)
        self.method_combo.currentIndexChanged.connect(self._update_summary)
        self.strategy_combo.currentIndexChanged.connect(self._update_summary)
        self.settings_toggle.clicked.connect(lambda: self.set_collapsed(not self.is_collapsed()))
        self.summary_button.clicked.connect(lambda: self.set_collapsed(False))
        self._collapsed = False
        self._update_restrict_text()
        self._apply_collapsed()

    # ── 摺疊 ──────────────────────────────────────────────────────

    def is_collapsed(self) -> bool:
        """設定是否摺疊成一行摘要。"""
        return self._collapsed

    def set_collapsed(self, collapsed: bool) -> None:
        """摺疊或展開設定；狀態改變時發出 `collapsedChanged`。"""
        if collapsed == self._collapsed:
            return
        self._collapsed = collapsed
        self._apply_collapsed()
        self.collapsedChanged.emit(collapsed)

    def _apply_collapsed(self) -> None:
        self.form_box.setHidden(self._collapsed)
        self.summary_button.setHidden(not self._collapsed)
        self.settings_toggle.setText("展開" if self._collapsed else "收起")
        self._update_summary()

    def summary(self) -> str:
        """設定的一行摘要，例如「CFOP・IDA*・不限定」（策略只取括號前的名稱）。"""
        strategy = self.strategy_combo.currentText().split("（")[0]
        allowed = self.allowed_moves() or "不限定"
        return "・".join([self.method_combo.currentText(), strategy, allowed])

    def _update_summary(self) -> None:
        self.summary_button.setText(self.summary())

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
