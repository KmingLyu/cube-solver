"""自動建立與載入 component 的 PDB。

快取 key 是 component 定義內容的 hash：同樣的塊與目標，不論出現在哪一份 preset、
哪一個階段，都共用同一個檔案。

載入後所有 PDB 放在同一塊連續記憶體（arena）裡，搜尋時只傳「arena + 各表的起點」。
為什麼不直接傳一串陣列：numba 從串列取出陣列時會做原子操作的參考計數，
多個執行緒同時搜尋時會互相搶同一塊快取而大幅變慢；單一陣列加 offset 就沒有這個問題。
"""

import threading

import numpy as np

from cube_solver.engine.coord_builder import Component, components_to_rows
from cube_solver.tables import registry
from cube_solver.tables.pdb import ProgressFn, build_pdb


def table_name(component: Component) -> str:
    """component 對應的表名（也是 DATA_DIR 下的檔名）。"""
    return f"pdb-{component.key}"


def _load_or_build(component: Component, build: bool, progress: ProgressFn | None) -> np.ndarray:
    return registry.get(
        table_name(component),
        lambda: build_pdb(component, progress),
        build=build,
        progress=progress,
        describe=f"{component.describe()}（{component.size:,} 個狀態）",
        cache=False,  # 內容會複製進 arena，不必另外留一份
    )


class _Arena:
    """所有已載入 PDB 的連續儲存區。"""

    def __init__(self) -> None:
        self.data = np.zeros(0, np.uint8)
        self.used = 0
        self.offsets: dict[str, int] = {}
        self.lock = threading.Lock()

    def offset(self, component: Component, build: bool, progress: ProgressFn | None) -> int:
        key = component.key
        off = self.offsets.get(key)
        if off is not None:
            return off
        with self.lock:
            if key in self.offsets:
                return self.offsets[key]
            table = _load_or_build(component, build, progress)
            need = self.used + table.size
            if need > self.data.size:
                # 容量不夠就加倍並搬移；正在進行的搜尋仍持有舊陣列，不受影響
                grown = np.zeros(max(need, self.data.size * 2), np.uint8)
                grown[: self.used] = self.data[: self.used]
                self.data = grown
            self.data[self.used : need] = table
            self.offsets[key] = self.used
            self.used = need
            return self.offsets[key]


_ARENA = _Arena()


def get_table(
    component: Component, build: bool = False, progress: ProgressFn | None = None
) -> None:
    """確保 component 的 4 bit PDB 已載入；build=False 時缺表會丟 TablesNotReadyError。"""
    _ARENA.offset(component, build, progress)


def load_components(
    components: list[Component], build: bool = False, progress: ProgressFn | None = None
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """載入多個 component，回傳 numba 搜尋用的 (rows, arena, offsets)。"""
    offsets = np.array([_ARENA.offset(c, build, progress) for c in components], np.int64)
    return components_to_rows(components), _ARENA.data, offsets
