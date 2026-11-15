"""自動建立與載入 component 的 PDB。

快取 key 是 component 定義內容的 hash：同樣的塊與目標，不論出現在哪一份 preset、
哪一個階段，都共用同一個檔案。
"""

import numpy as np
from numba.typed import List

from cube_solver.engine.coord_builder import Component, components_to_rows
from cube_solver.tables import registry
from cube_solver.tables.pdb import ProgressFn, build_pdb


def table_name(component: Component) -> str:
    """component 對應的表名（也是 DATA_DIR 下的檔名）。"""
    return f"pdb-{component.key}"


def get_table(
    component: Component, build: bool = False, progress: ProgressFn | None = None
) -> np.ndarray:
    """取得一個 component 的 4 bit PDB；build=False 時缺表會丟 TablesNotReadyError。"""
    return registry.get(
        table_name(component),
        lambda: build_pdb(component, progress),
        build=build,
        progress=progress,
        describe=f"{component.describe()}（{component.size:,} 個狀態）",
    )


def load_components(
    components: list[Component], build: bool = False, progress: ProgressFn | None = None
) -> tuple[np.ndarray, List]:
    """載入多個 component，回傳 numba 搜尋用的 (rows, tables)。"""
    tables = List()
    for c in components:
        tables.append(get_table(c, build=build, progress=progress))
    return components_to_rows(components), tables
