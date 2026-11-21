"""在背景執行緒跑耗時的工作（求解、建表），結果用 signal 送回主執行緒。

為什麼用執行緒就夠了？搜尋的熱點是 numba 的 `nogil` 函式，執行時會釋放 GIL，
主執行緒的事件迴圈與動畫可以繼續跑；表也已經在記憶體裡，不必像子行程那樣重新載入。
"""

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QThread, Signal


class FunctionThread(QThread):
    """在新的執行緒呼叫一個函式。

    signal 是在背景執行緒發出的；接收者（視窗）在主執行緒，Qt 會自動排進主執行緒的事件迴圈，
    所以接收端可以放心更新介面。
    """

    succeeded = Signal(object)
    """函式的回傳值。"""
    failed = Signal(object)
    """函式丟出的例外。"""
    progress = Signal(str)
    """進度訊息（給建表用）。"""

    def __init__(self, fn: Callable[["FunctionThread"], Any]) -> None:
        """
        Args:
            fn: 要執行的函式；參數是這個 thread 本身，可用 `thread.progress.emit()` 回報進度。
        """
        super().__init__()
        self._fn = fn

    def run(self) -> None:  # noqa: D102  （Qt 的 QThread.run）
        try:
            result = self._fn(self)
        except Exception as e:  # 任何錯誤都交給介面顯示，不讓背景執行緒默默結束
            self.failed.emit(e)
        else:
            self.succeeded.emit(result)
