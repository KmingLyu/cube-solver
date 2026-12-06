"""使用者設定：轉動記號、解法顯示方式、顏色配置、視窗大小與版面，存成資料夾裡的 settings.ini。"""

from pathlib import Path

from PySide6.QtCore import QRect, QSettings

from cube_solver.colors.scheme import STANDARD_ID

DISPLAY_MODES = ("custom", "standard", "both")
"""解法顯示方式：自訂代號、標準記號、兩者並列。"""
DEFAULT_NOTATION = "standard"
DEFAULT_DISPLAY = "both"


class UiSettings:
    """讀寫介面設定。用 INI 檔而不是系統預設位置，讓所有使用者資料都在同一個資料夾。"""

    def __init__(self, path: Path) -> None:
        self._qs = QSettings(str(path), QSettings.Format.IniFormat)

    @property
    def notation(self) -> str:
        """上次選的轉動記號（檢查是否仍存在由介面負責）。"""
        return str(self._qs.value("notation", DEFAULT_NOTATION))

    @notation.setter
    def notation(self, value: str) -> None:
        self._qs.setValue("notation", value)
        self._qs.sync()

    @property
    def display(self) -> str:
        """上次選的解法顯示方式；不認得的值改用預設。"""
        value = str(self._qs.value("display", DEFAULT_DISPLAY))
        return value if value in DISPLAY_MODES else DEFAULT_DISPLAY

    @display.setter
    def display(self, value: str) -> None:
        self._qs.setValue("display", value)
        self._qs.sync()

    @property
    def color_scheme(self) -> str:
        """上次選的顏色配置 id（檢查是否仍存在且合法由介面負責）。"""
        return str(self._qs.value("color_scheme", STANDARD_ID))

    @color_scheme.setter
    def color_scheme(self, value: str) -> None:
        self._qs.setValue("color_scheme", value)
        self._qs.sync()

    @property
    def window_rect(self) -> QRect | None:
        """上次關閉時的視窗位置與大小；沒有或無效時為 None。

        不用 `saveGeometry()`：它還原時會依當下的螢幕調整大小，結果不好預測。
        """
        value = self._qs.value("window_rect")
        return value if isinstance(value, QRect) and value.isValid() else None

    @window_rect.setter
    def window_rect(self, value: QRect) -> None:
        self._qs.setValue("window_rect", value)
        self._qs.sync()

    @property
    def left_width(self) -> int | None:
        """左欄寬度（收起前的寬度）；沒有或無效時為 None。"""
        try:
            value = int(self._qs.value("left_width", 0))
        except (TypeError, ValueError):
            return None
        return value if value > 0 else None

    @left_width.setter
    def left_width(self, value: int) -> None:
        self._qs.setValue("left_width", int(value))
        self._qs.sync()

    @property
    def left_collapsed(self) -> bool:
        """左欄是否收起。"""
        return str(self._qs.value("left_collapsed", "false")).lower() == "true"

    @left_collapsed.setter
    def left_collapsed(self, value: bool) -> None:
        self._qs.setValue("left_collapsed", "true" if value else "false")
        self._qs.sync()

    @property
    def solve_settings_collapsed(self) -> bool:
        """求解頁的設定區是否摺疊。"""
        return str(self._qs.value("solve_settings_collapsed", "false")).lower() == "true"

    @solve_settings_collapsed.setter
    def solve_settings_collapsed(self, value: bool) -> None:
        self._qs.setValue("solve_settings_collapsed", "true" if value else "false")
        self._qs.sync()
