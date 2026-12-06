"""偏好設定視窗：顏色配置、轉動記號、解法顯示方式。

這三項設定一次就很少再動，所以從主畫面移到這裡（⌘, ／ Ctrl+,）。
變更立即生效並保存，沒有確定／取消按鈕（macOS 的慣例）；邏輯仍在 `MainWindow`，
這裡只放控制項。
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QDialog, QGridLayout, QLabel, QWidget

from cube_solver.gui import theme
from cube_solver.gui.settings import DISPLAY_MODES
from cube_solver.gui.widgets import SegmentedControl, role_label

DISPLAY_LABELS = {"custom": "自訂代號", "standard": "標準記號", "both": "兩者並列"}


class PreferencesDialog(QDialog):
    """偏好設定（非模態；關閉只是隱藏，下次打開保留狀態）。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("偏好設定")
        self.setModal(False)

        self.color_combo = QComboBox()
        self.color_message = role_label("", "error")
        self.color_message.setWordWrap(True)
        self.color_message.hide()
        self.notation_combo = QComboBox()
        self.notation_message = role_label("", "error")
        self.notation_message.setWordWrap(True)
        self.notation_message.hide()
        self.display_switch = SegmentedControl([DISPLAY_LABELS[m] for m in DISPLAY_MODES])
        for button, mode in zip(self.display_switch.buttons, DISPLAY_MODES, strict=True):
            button.setProperty("mode", mode)
        self.display_buttons = self.display_switch.group
        """三種顯示方式的按鈕群組（按鈕的 `mode` property 為 custom／standard／both）。"""

        # 標籤一欄、控制項一欄，全部左緣對齊；說明緊貼在控制項下方（親密性），
        # 設定與設定之間用較大的間距分開，不用框線
        grid = QGridLayout(self)
        grid.setContentsMargins(theme.SPACE_XL, theme.SPACE_LG, theme.SPACE_XL, theme.SPACE_XL)
        grid.setHorizontalSpacing(theme.SPACE_MD)
        grid.setVerticalSpacing(theme.SPACE_XS)
        grid.setColumnStretch(1, 1)
        rows: list[tuple[str, QWidget, str, QLabel | None]] = [
            (
                "顏色配置",
                self.color_combo,
                "「標準」為白上綠前，解法照常套用預設拿法；自訂配置時打亂與解法都用你的拿法。",
                self.color_message,
            ),
            (
                "轉動記號",
                self.notation_combo,
                "套用至打亂輸入、隨機打亂與解法；沒有對應代號的轉法保留標準記號。",
                self.notation_message,
            ),
            ("解法顯示", self.display_switch, "兩者並列時，相同的那一行只顯示一次。", None),
        ]
        row = 0
        for i, (label, control, hint, message) in enumerate(rows):
            if i:
                grid.setRowMinimumHeight(row, theme.SPACE_LG)
                row += 1
            name = QLabel(label)
            grid.addWidget(name, row, 0, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            grid.addWidget(control, row, 1, Qt.AlignmentFlag.AlignLeft)
            row += 1
            caption = role_label(hint, "caption")
            caption.setWordWrap(True)
            grid.addWidget(caption, row, 1)
            row += 1
            if message is not None:
                grid.addWidget(message, row, 1)
                row += 1
        grid.setRowStretch(row, 1)  # 多出來的高度放在最下面，各列維持原本的高度
        self.color_combo.setMinimumWidth(240)
        self.notation_combo.setMinimumWidth(240)
        self.resize(520, 0)
