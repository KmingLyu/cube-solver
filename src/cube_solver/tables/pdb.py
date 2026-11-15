"""Pattern database：從目標狀態做 BFS，記下每個座標到目標的最短距離。

距離就是 IDA* 的 heuristic：只看部分塊的最短距離，一定不會高估整體需要的步數
（admissible），所以 IDA* 仍保證找到最佳解。

每筆距離用 4 bit 存（0..15，兩筆擠一個 byte），超過 15 的記成 15，仍然不會高估。
"""

import time
from collections.abc import Callable

import numba
import numpy as np

from cube_solver.engine.coord_builder import (
    Component,
    component_apply_rank,
    component_is_goal,
    component_unrank,
)

UNKNOWN = 255
MAX_STORED = 15

ProgressFn = Callable[[str], None]


@numba.njit(cache=True, parallel=True)
def _mark_goals(row: np.ndarray, dist: np.ndarray) -> None:
    """掃過所有座標，把滿足目標的設成距離 0（目標可能不只一個狀態，例如只要求方向）。"""
    for idx in numba.prange(dist.size):
        cpos = np.empty(8, np.int64)
        cori = np.empty(8, np.int64)
        cfull = np.empty(8, np.int64)
        epos = np.empty(12, np.int64)
        eori = np.empty(12, np.int64)
        efull = np.empty(12, np.int64)
        component_unrank(row, idx, cpos, cori, cfull, epos, eori, efull)
        if component_is_goal(row, cpos, cori, cfull, epos, eori, efull):
            dist[idx] = 0


@numba.njit(cache=True, parallel=True)
def _expand_forward(row: np.ndarray, dist: np.ndarray, depth: int) -> None:
    """正向展開：距離為 depth 的狀態，其鄰居若未知就設為 depth+1。

    多執行緒可能同時寫同一格，但寫入的值都是 depth+1，所以不會出錯。
    """
    for idx in numba.prange(dist.size):
        if dist[idx] != depth:
            continue
        cpos = np.empty(8, np.int64)
        cori = np.empty(8, np.int64)
        cfull = np.empty(8, np.int64)
        epos = np.empty(12, np.int64)
        eori = np.empty(12, np.int64)
        efull = np.empty(12, np.int64)
        buf = np.empty(24, np.int64)
        component_unrank(row, idx, cpos, cori, cfull, epos, eori, efull)
        for m in range(18):
            j = component_apply_rank(row, m, cpos, cori, cfull, epos, eori, efull, buf)
            if dist[j] == UNKNOWN:
                dist[j] = depth + 1


@numba.njit(cache=True, parallel=True)
def _expand_backward(row: np.ndarray, dist: np.ndarray, depth: int) -> None:
    """反向展開：未知狀態只要有一個鄰居距離為 depth，自己就是 depth+1。

    BFS 後期大部分狀態都已知，「掃未知的」比「掃 frontier」少很多工作。
    轉法集合對反向封閉（U 的反向 U' 也在裡面），所以鄰居關係是對稱的。
    """
    for idx in numba.prange(dist.size):
        if dist[idx] != UNKNOWN:
            continue
        cpos = np.empty(8, np.int64)
        cori = np.empty(8, np.int64)
        cfull = np.empty(8, np.int64)
        epos = np.empty(12, np.int64)
        eori = np.empty(12, np.int64)
        efull = np.empty(12, np.int64)
        buf = np.empty(24, np.int64)
        component_unrank(row, idx, cpos, cori, cfull, epos, eori, efull)
        for m in range(18):
            j = component_apply_rank(row, m, cpos, cori, cfull, epos, eori, efull, buf)
            if dist[j] == depth:
                dist[idx] = depth + 1
                break


def build_distances(component: Component, progress: ProgressFn | None = None) -> np.ndarray:
    """對 component 做 BFS，回傳每個座標的距離（uint8，未到達為 255）。"""
    row = component.to_row()
    dist = np.full(component.size, UNKNOWN, np.uint8)
    _mark_goals(row, dist)
    depth = 0
    known = int(np.count_nonzero(dist != UNKNOWN))
    start = time.perf_counter()
    while True:
        frontier = int(np.count_nonzero(dist == depth))
        if frontier == 0:
            break
        unknown = dist.size - known
        if unknown == 0:
            break
        # 哪邊要掃的狀態少就用哪個方向
        if frontier < unknown:
            _expand_forward(row, dist, depth)
        else:
            _expand_backward(row, dist, depth)
        depth += 1
        new = int(np.count_nonzero(dist == depth))
        known += new
        if progress:
            pct = known / dist.size * 100
            elapsed = time.perf_counter() - start
            progress(f"  深度 {depth:2d}：{new:>11,} 個狀態（{pct:5.1f}%，{elapsed:5.1f}s）")
    return dist


def pack(dist: np.ndarray) -> np.ndarray:
    """距離表壓成每筆 4 bit：偶數 index 放低 4 bit、奇數放高 4 bit。"""
    d = np.minimum(dist, MAX_STORED).astype(np.uint8)
    if d.size % 2:
        d = np.append(d, np.uint8(0))
    return (d[0::2] | (d[1::2] << 4)).astype(np.uint8)


@numba.njit(cache=True, inline="always")
def lookup(packed: np.ndarray, offset: int, idx: int) -> int:
    """從 4 bit 壓縮表讀出距離；offset 是這張表在 packed 中的起點（byte）。"""
    b = np.int64(packed[offset + (idx >> 1)])
    if idx & 1:
        return b >> 4
    return b & 15


def unpack(packed: np.ndarray, size: int) -> np.ndarray:
    """`pack` 的反函式（測試用）。"""
    out = np.empty(packed.size * 2, np.uint8)
    out[0::2] = packed & 15
    out[1::2] = packed >> 4
    return out[:size]


def build_pdb(component: Component, progress: ProgressFn | None = None) -> np.ndarray:
    """建立 component 的 4 bit PDB。"""
    return pack(build_distances(component, progress))
