"""使用者設定：轉動記號、解法顯示方式與顏色配置，存成資料夾裡的 settings.ini。"""

from pathlib import Path

from PySide6.QtCore import QSettings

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
