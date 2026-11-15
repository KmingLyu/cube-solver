"""表的統一載入點：記憶體快取 → 磁碟快取（DATA_DIR）→ 建表。

request 中不建表：求解時只呼叫 `get(..., build=False)`，缺表就丟 TablesNotReadyError。
建表只在啟動時（`ensure_all`）或 `cube-solver build-tables` 進行。
"""

import os
import threading
from collections.abc import Callable
from pathlib import Path

import numpy as np

from cube_solver.errors import TablesNotReadyError

ProgressFn = Callable[[str], None]

_cache: dict[str, np.ndarray] = {}
_lock = threading.Lock()
_data_dir: Path | None = None


def configure(data_dir: Path) -> None:
    """設定表的存放位置（預設讀環境變數 DATA_DIR，再預設 ./data）。"""
    global _data_dir
    _data_dir = data_dir


def data_dir() -> Path:
    """目前的表存放位置。"""
    if _data_dir is not None:
        return _data_dir
    return Path(os.environ.get("DATA_DIR", "./data"))


def path_for(name: str) -> Path:
    """表名 → 檔案路徑。"""
    return data_dir() / f"{name}.npy"


def get(
    name: str,
    builder: Callable[[], np.ndarray],
    build: bool = False,
    progress: ProgressFn | None = None,
    describe: str = "",
    cache: bool = True,
) -> np.ndarray:
    """取得一張表。

    Args:
        name: 表名（也是檔名），通常含定義內容的 hash。
        builder: 缺表時用來建表的函式。
        build: 是否允許建表；request 中一律為 False。
        progress: 建表時顯示進度的函式。
        describe: 進度訊息中顯示的說明。
        cache: 是否留在記憶體快取（呼叫端自己保存內容時設為 False）。
    """
    table = _cache.get(name)
    if table is not None:
        return table
    with _lock:
        if name in _cache:
            return _cache[name]
        path = path_for(name)
        if path.exists():
            table = np.load(path)
        elif build:
            if progress:
                progress(f"[cube-solver] 建表 {name}　{describe}")
            table = builder()
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(path.stem + ".tmp.npy")
            np.save(tmp, table)
            tmp.replace(path)
        else:
            raise TablesNotReadyError(
                f"表 {name}（{describe}）尚未建立，請先執行 cube-solver build-tables"
            )
        if cache:
            _cache[name] = table
        return table


def exists(name: str) -> bool:
    """表是否已在記憶體或磁碟上。"""
    return name in _cache or path_for(name).exists()


def clear_memory() -> None:
    """清掉記憶體快取（測試用）。"""
    _cache.clear()
