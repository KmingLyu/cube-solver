"""使用者資料的存放位置：剪枝表、numba 編譯快取與介面設定。

這個模組不 import numba 也不 import Qt：`build-tables` 與 `--self-test` 不需要視窗，
而 numba 的快取位置必須在第一次 import numba 之前就設定好。
"""

import hashlib
import os
import shutil
import sys
from collections.abc import MutableMapping
from pathlib import Path

import platformdirs

APP_NAME = "CubeSolver"


def data_dir(env: MutableMapping[str, str] | None = None) -> Path:
    """表的存放位置：環境變數 `DATA_DIR` 優先，否則用作業系統的使用者資料夾。

    Mac 為 `~/Library/Application Support/CubeSolver`，
    Windows 為 `%LOCALAPPDATA%\\CubeSolver`。不放安裝目錄，因為那裡通常沒有寫入權限。
    """
    env = os.environ if env is None else env
    if value := env.get("DATA_DIR"):
        return Path(value)
    # appauthor=False：Windows 上不多一層公司名稱資料夾
    return Path(platformdirs.user_data_dir(APP_NAME, appauthor=False))


def is_frozen() -> bool:
    """是否在 PyInstaller 打包後的程式中執行。"""
    return bool(getattr(sys, "frozen", False))


def configure(env: MutableMapping[str, str] | None = None, frozen: bool | None = None) -> Path:
    """決定並建立資料夾，把位置寫回環境變數，回傳該位置。

    必須在 import numba（也就是 import `cube_solver.api`）之前呼叫：
    打包後的程式中，numba 預設把快取寫在原始碼旁的 `__pycache__`，
    那是唯讀的安裝目錄，所以改寫到使用者資料夾，第二次啟動起就不必重新編譯。
    開發環境維持 numba 預設，不改變既有行為。
    """
    env = os.environ if env is None else env
    frozen = is_frozen() if frozen is None else frozen
    path = data_dir(env)
    path.mkdir(parents=True, exist_ok=True)
    # tables.registry 讀 DATA_DIR，寫回去讓兩邊看到同一個位置
    env["DATA_DIR"] = str(path)
    if frozen and "NUMBA_CACHE_DIR" not in env:
        cache = path / "numba-cache"
        _reset_stale_cache(cache)
        env["NUMBA_CACHE_DIR"] = str(cache)
    return path


def source_hash() -> str:
    """套件所有原始碼的 hash：程式升級（任何 .py 改變）時就會不同。"""
    digest = hashlib.sha1()
    root = Path(__file__).resolve().parent
    for file in sorted(root.rglob("*.py")):
        digest.update(file.relative_to(root).as_posix().encode())
        digest.update(file.read_bytes())
    return digest.hexdigest()[:16]


def _reset_stale_cache(cache: Path) -> None:
    """原始碼改變時清空 numba 快取。

    numba 判斷快取是否過期，只看「函式所在的檔案」有沒有改；
    例如建表函式在 tables/pdb.py，它呼叫的目標判斷在 engine/coord_builder.py，
    後者改了，前者的快取仍會沿用舊的編譯結果。升級後保險起見全部重新編譯（只多幾秒）。
    """
    stamp = cache / ".source-hash"
    current = source_hash()
    if cache.is_dir() and (not stamp.exists() or stamp.read_text() != current):
        shutil.rmtree(cache)
    cache.mkdir(parents=True, exist_ok=True)
    stamp.write_text(current)


def settings_file(base: Path | None = None) -> Path:
    """介面設定檔的位置（INI），與表放在同一個資料夾。"""
    return (data_dir() if base is None else base) / "settings.ini"
