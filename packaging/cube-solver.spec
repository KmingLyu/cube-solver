# PyInstaller 設定：在 Mac 上產出 CubeSolver.app，在 Windows 上產出 CubeSolver/CubeSolver.exe。
#
# 用法（在專案根目錄）：
#   uv run pyinstaller packaging/cube-solver.spec --noconfirm
#
# 不能跨平台打包：Mac 版要在 Mac 上打包，Windows 版要在 Windows 上打包。

import os
import sys

from PyInstaller.utils.hooks import collect_data_files

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))  # noqa: F821  （SPECPATH 由 PyInstaller 提供）
APP_NAME = "CubeSolver"
# App 圖示（由 packaging/make_icons.py 產生）：Mac 用 .icns、Windows 用 .ico
ICON = os.path.join(SPECPATH, "icon.icns" if sys.platform == "darwin" else "icon.ico")  # noqa: F821

a = Analysis(  # noqa: F821
    [os.path.join(SPECPATH, "launcher.py")],  # noqa: F821
    pathex=[os.path.join(ROOT, "src")],
    # 解法、記號、顏色配置的 YAML preset 與視窗圖示是資料檔，要一起帶走
    datas=collect_data_files("cube_solver", includes=["**/*.yaml", "gui/assets/*.png", "gui/assets/icons/*.svg"]),
    hiddenimports=["pyqtgraph.opengl", "cube_solver.gui.app"],
    # numba 的 cache=True 需要找得到原始碼檔：cube_solver 以 .py 原始碼收集（不放進壓縮包），
    # 快取再由 NUMBA_CACHE_DIR 導到使用者資料夾（見 cube_solver/paths.py）
    module_collection_mode={"cube_solver": "py"},
    # 用不到的大型模組，排除以縮小體積
    excludes=[
        "tkinter",
        "matplotlib",
        "IPython",
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
        "PySide6.QtQml",
        "PySide6.QtQuick",
        "PySide6.QtMultimedia",
        "PySide6.Qt3DCore",
    ],
    noarchive=False,
)


def _check_binary_sources(binaries: list[tuple[str, str, str]]) -> None:
    """Windows：收進來的 DLL 只能來自專案 .venv、其基底 Python 與 Windows 系統資料夾。

    為什麼要檢查：PyInstaller 解析 DLL 依賴時會搜尋 PATH，可能收進 Anaconda、Git、MiKTeX
    等程式附帶的同名 DLL（ICU、UCRT、OpenSSL）。它們會蓋過 Windows 內建版本，
    曾造成 Qt 載入失敗。發現時中止而不是自動剔除，因為剔除可能少掉真正需要的 DLL。
    """
    allowed = [
        os.path.normcase(os.path.abspath(p)) + os.sep
        for p in (sys.prefix, sys.base_prefix, os.environ.get("SystemRoot", r"C:\Windows"))
    ]
    foreign = [
        (dest, src)
        for dest, src, _kind in binaries
        if not os.path.normcase(os.path.abspath(src)).startswith(tuple(allowed))
    ]
    if foreign:
        lines = "\n".join(f"  {dest}  ←  {src}" for dest, src in sorted(foreign))
        raise SystemExit(
            "打包中止：下列 DLL 來自專案環境與 Windows 以外的資料夾（多半是 PATH 上其他程式的）：\n"
            f"{lines}\n"
            "請用 packaging\\build_windows.ps1 打包（會使用乾淨的 PATH）。"
        )


if sys.platform == "win32":
    _check_binary_sources(a.binaries)

pyz = PYZ(a.pure)  # noqa: F821

exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,  # onedir：程式與函式庫放在資料夾，啟動比單一檔案快
    name=APP_NAME,
    console=False,  # 不開終端機視窗
    icon=ICON,
    # Mac 上執行打包的機器是什麼晶片就打包成什麼（numba 沒有 universal2 版本）
    target_arch=None,
)

coll = COLLECT(  # noqa: F821
    exe,
    a.binaries,
    a.datas,
    name=APP_NAME,
)

if sys.platform == "darwin":
    app = BUNDLE(  # noqa: F821
        coll,
        name=f"{APP_NAME}.app",
        bundle_identifier="tw.cubesolver.app",
        icon=ICON,
        info_plist={
            "CFBundleDisplayName": "魔術方塊求解器",
            "CFBundleShortVersionString": "0.1.0",
            "NSHighResolutionCapable": True,
        },
    )
