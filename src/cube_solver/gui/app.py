"""啟動桌面程式：進度視窗（建表／暖身）→ 主視窗。"""

import sys
from collections.abc import Callable

from PySide6.QtWidgets import QApplication, QMessageBox

from cube_solver import api, paths
from cube_solver.gui.cube_view import CubeView
from cube_solver.gui.main_window import MainWindow
from cube_solver.gui.settings import UiSettings
from cube_solver.gui.startup import StartupDialog


def _prepare(progress: Callable[[str], None]) -> None:
    """建表（缺表時）並暖身：表載入記憶體、numba 函式編譯好，之後求解才快。"""
    api.ensure_tables(progress=progress)
    progress("暖身：載入查表並編譯搜尋函式…")
    api.warm_up()


def run() -> int:
    """開啟桌面程式並進入事件迴圈，回傳結束碼。

    呼叫前必須先 `paths.configure()`（決定資料位置與 numba 快取位置）。
    """
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName(paths.APP_NAME)
    windows: list[MainWindow] = []  # 保留參照，避免視窗被回收

    def ready() -> None:
        window = MainWindow(CubeView(), UiSettings(paths.settings_file()), tables_ready=True)
        window.show()
        windows.append(window)

    def failed(error: Exception) -> None:
        QMessageBox.critical(None, "魔術方塊求解器", f"無法準備查表：{error}")
        app.quit()

    dialog = StartupDialog(_prepare, ready, failed, first_run=not api.tables_ready())
    dialog.start()
    return app.exec()
