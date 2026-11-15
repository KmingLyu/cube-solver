"""Move table：`座標 × 轉法 → 新座標`。

由 core 的 CubieCube 產生：把座標還原成一個代表狀態、套用轉法、再算回座標。
建一次之後存成 .npy，搜尋時查表就好，不必再操作 CubieCube。
"""

from collections.abc import Callable

import numpy as np

from cube_solver.core import coords
from cube_solver.core.cubie import MOVE_CUBES, CubieCube
from cube_solver.tables import registry
from cube_solver.tables.pdb import ProgressFn

PHASE2_MOVES: tuple[int, ...] = (0, 1, 2, 9, 10, 11, 4, 13, 7, 16)
"""Kociemba 第二階段的 10 種轉法：U、U2、U'、D、D2、D'、R2、L2、F2、B2。"""


def _build(
    size: int,
    setter: Callable[[CubieCube, int], None],
    getter: Callable[[CubieCube], int],
    moves: tuple[int, ...] = tuple(range(18)),
) -> np.ndarray:
    table = np.zeros((size, 18), np.uint16)
    for v in range(size):
        c = CubieCube()
        setter(c, v)
        for m in moves:
            table[v, m] = getter(c.multiply(MOVE_CUBES[m]))
    return table


# 每張表：(名稱, 建表函式)
_TABLES: dict[str, Callable[[], np.ndarray]] = {
    "move-twist": lambda: _build(coords.N_TWIST, coords.set_twist, coords.twist),
    "move-flip": lambda: _build(coords.N_FLIP, coords.set_flip, coords.flip),
    "move-slice-sorted": lambda: _build(
        coords.N_SLICE_SORTED, coords.set_slice_sorted, coords.slice_sorted
    ),
    "move-corner-perm": lambda: _build(
        coords.N_CORNER_PERM, coords.set_corner_perm, coords.corner_perm
    ),
    # 第二階段的座標只在第二階段轉法下有意義，其餘欄位留 0
    "move-ud-edge-perm": lambda: _build(
        coords.N_UD_EDGE_PERM, coords.set_ud_edge_perm, coords.ud_edge_perm, PHASE2_MOVES
    ),
    "move-slice-perm": lambda: _build(
        coords.N_SLICE_PERM, coords.set_slice_perm, coords.slice_perm, PHASE2_MOVES
    ),
}


def get(name: str, build: bool = False, progress: ProgressFn | None = None) -> np.ndarray:
    """取得一張 move table。"""
    return registry.get(name, _TABLES[name], build=build, progress=progress, describe="move table")


def names() -> list[str]:
    """所有 move table 的名稱。"""
    return list(_TABLES)
