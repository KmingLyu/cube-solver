"""啟動時的進度視窗：在背景建表（只有第一次）並暖身（載入表、編譯 numba）。"""

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QLabel, QProgressBar, QVBoxLayout

from cube_solver.gui import theme
from cube_solver.gui.solve_worker import FunctionThread


class StartupDialog(QDialog):
    """顯示建表進度；完成後呼叫 `on_ready`，失敗時呼叫 `on_error`。"""

    def __init__(
        self,
        prepare: Callable[[Callable[[str], None]], None],
        on_ready: Callable[[], None],
        on_error: Callable[[Exception], None],
        first_run: bool,
    ) -> None:
        """
        Args:
            prepare: 實際的準備工作，參數是回報進度的函式。
            on_ready: 準備完成後在主執行緒呼叫。
            on_error: 準備失敗時在主執行緒呼叫。
            first_run: 是否需要建表；用來決定說明文字。
        """
        super().__init__()
        self.setWindowTitle("魔術方塊求解器")
        self.setWindowFlag(Qt.WindowType.WindowCloseButtonHint, False)
        title = "第一次啟動：正在建立查表（約 1 分鐘，只有這一次）" if first_run else "載入中…"
        self.title_label = QLabel(title)
        self.detail_label = QLabel()
        self.detail_label.setWordWrap(True)
        self.detail_label.setProperty("role", "caption")
        bar = QProgressBar()
        bar.setRange(0, 0)  # 不確定總量：顯示來回跑的進度條
        layout = QVBoxLayout(self)
        layout.setContentsMargins(theme.SPACE_LG, theme.SPACE_LG, theme.SPACE_LG, theme.SPACE_LG)
        layout.setSpacing(theme.SPACE_SM)
        layout.addWidget(self.title_label)
        layout.addWidget(bar)
        layout.addWidget(self.detail_label)
        self.setMinimumWidth(420)

        self._on_ready = on_ready
        self._on_error = on_error
        self._thread = FunctionThread(lambda t: prepare(t.progress.emit))
        self._thread.progress.connect(self.detail_label.setText)
        self._thread.succeeded.connect(self._succeeded)
        self._thread.failed.connect(self._failed)

    def start(self) -> None:
        """顯示視窗並開始背景工作。"""
        self.show()
        self._thread.start()

    def _succeeded(self, _result: object) -> None:
        self._thread.wait()
        self.accept()
        self._on_ready()

    def _failed(self, error: Exception) -> None:
        self._thread.wait()
        self.reject()
        self._on_error(error)
