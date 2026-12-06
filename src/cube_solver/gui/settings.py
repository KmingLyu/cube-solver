"""使用者設定：轉動記號、解法顯示方式、顏色配置與視窗大小，存成資料夾裡的 settings.ini。"""

from pathlib import Path

from PySide6.QtCore import QByteArray, QRect, QSettings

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
    def splitter(self) -> QByteArray | None:
        """左右兩欄的比例（`QSplitter.saveState()` 的結果）；沒有時為 None。"""
        return self._bytes("splitter")

    @splitter.setter
    def splitter(self, value: QByteArray) -> None:
        self._qs.setValue("splitter", value)
        self._qs.sync()

    def _bytes(self, key: str) -> QByteArray | None:
        value = self._qs.value(key)
        return value if isinstance(value, QByteArray) and not value.isEmpty() else None
