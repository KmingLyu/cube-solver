"""Kociemba 二階段法（FR-2）：快速找到「夠短」的整顆解，但不保證最佳。

想法是把問題拆成兩個比較小的搜尋：

1. 第一階段：把方塊轉進子群 G1 = <U, D, R2, L2, F2, B2>。
   G1 的特徵是「所有角與邊的方向都對、中層 4 個邊都在中層」，
   所以只要追蹤 twist（2187）、flip（2048）、中層邊位置（495）三個座標。
2. 第二階段：只用 G1 的 10 種轉法把方塊復原。這時方向不會再變，
   只要追蹤角塊排列（40320）、U/D 層邊塊排列（40320）、中層邊排列（24）。

兩階段各自用 IDA* 加上 pruning table（兩個座標組合的最短距離）。
第一階段找到一個解就接第二階段；然後繼續找更長的第一階段解，
看能不能讓總長度更短，直到總長度 ≤ 目標或超時。
"""

import time

import numba
import numpy as np

from cube_solver.core import coords
from cube_solver.core.cubie import CubieCube
from cube_solver.core.moves import Move
from cube_solver.engine.coord_builder import CORNER_PIECE_MOVE, EDGE_PIECE_MOVE, cube_to_pieces
from cube_solver.search.ida import _now
from cube_solver.tables import movetable, registry
from cube_solver.tables.pdb import ProgressFn

N_SLICE = coords.N_SLICE
PHASE2 = np.array(movetable.PHASE2_MOVES, np.int64)
IS_PHASE2 = np.zeros(18, np.bool_)
IS_PHASE2[PHASE2] = True

DEFAULT_TARGET = 21
"""找到 ≤ 這個長度的解就停止。"""
MAX_PHASE1 = 20
MAX_PHASE2 = 18


# ── pruning table ────────────────────────────────────────────────


@numba.njit(cache=True)
def _bfs_pair(
    move_a: np.ndarray, move_b: np.ndarray, size_b: int, moves: np.ndarray, b_div: int
) -> np.ndarray:
    """兩個座標組合 (a, b) 的 BFS 距離表，index = a * size_b + b。

    b_div：第一階段的中層座標用 slice_sorted // 24，所以 move table 要先乘 24 再除回來。
    """
    size_a = move_a.shape[0]
    dist = np.full(size_a * size_b, 255, np.uint8)
    dist[0] = 0
    depth = 0
    filled = 1
    total = size_a * size_b
    while filled < total:
        changed = False
        for idx in range(total):
            if dist[idx] != depth:
                continue
            a = idx // size_b
            b = idx % size_b
            for m in moves:
                na = move_a[a, m]
                nb = move_b[b * b_div, m] // b_div
                j = na * size_b + nb
                if dist[j] == 255:
                    dist[j] = depth + 1
                    filled += 1
                    changed = True
        if not changed:
            break
        depth += 1
    return dist


def _pruning(name: str, build: bool, progress: ProgressFn | None) -> np.ndarray:
    def builder() -> np.ndarray:
        twist = movetable.get("move-twist", build, progress)
        flip = movetable.get("move-flip", build, progress)
        slice_sorted = movetable.get("move-slice-sorted", build, progress)
        corner = movetable.get("move-corner-perm", build, progress)
        ud_edge = movetable.get("move-ud-edge-perm", build, progress)
        slice_perm = movetable.get("move-slice-perm", build, progress)
        all18 = np.arange(18, dtype=np.int64)
        if name == "prune-twist-slice":
            return _bfs_pair(twist, slice_sorted, N_SLICE, all18, 24)
        if name == "prune-flip-slice":
            return _bfs_pair(flip, slice_sorted, N_SLICE, all18, 24)
        if name == "prune-corner-sliceperm":
            return _bfs_pair(corner, slice_perm, 24, PHASE2, 1)
        return _bfs_pair(ud_edge, slice_perm, 24, PHASE2, 1)

    return registry.get(name, builder, build=build, progress=progress, describe="pruning table")


PRUNING_NAMES = (
    "prune-twist-slice",
    "prune-flip-slice",
    "prune-corner-sliceperm",
    "prune-udedge-sliceperm",
)


def ensure_tables(progress: ProgressFn | None = None) -> None:
    """建立 Kociemba 需要的所有表。"""
    for name in movetable.names():
        movetable.get(name, build=True, progress=progress)
    for name in PRUNING_NAMES:
        _pruning(name, build=True, progress=progress)


def table_names() -> list[str]:
    """Kociemba 用到的所有表名。"""
    return [*movetable.names(), *PRUNING_NAMES]


# ── 搜尋 ─────────────────────────────────────────────────────────


@numba.njit(cache=True)
def _phase2(
    corner: int,
    ud_edge: int,
    slice_perm: int,
    max_depth: int,
    corner_move: np.ndarray,
    ud_move: np.ndarray,
    sp_move: np.ndarray,
    prune_c: np.ndarray,
    prune_e: np.ndarray,
    prev_face: int,
    out: np.ndarray,
    offset: int,
) -> int:
    """第二階段 IDA*，回傳解的長度；找不到回傳 -1。解寫入 out[offset:]。"""
    h0 = max(prune_c[corner * 24 + slice_perm], prune_e[ud_edge * 24 + slice_perm])
    if h0 == 0:
        return 0
    n = PHASE2.size
    c_st = np.empty(max_depth + 1, np.int64)
    e_st = np.empty(max_depth + 1, np.int64)
    s_st = np.empty(max_depth + 1, np.int64)
    nxt = np.zeros(max_depth + 1, np.int64)
    for bound in range(h0, max_depth + 1):
        c_st[0], e_st[0], s_st[0] = corner, ud_edge, slice_perm
        d = 0
        nxt[0] = 0
        while d >= 0:
            if nxt[d] >= n:
                d -= 1
                continue
            m = PHASE2[nxt[d]]
            nxt[d] += 1
            face = m // 3
            pf = prev_face if d == 0 else out[offset + d - 1] // 3
            if pf >= 0 and (face == pf or (face % 3 == pf % 3 and face < pf)):
                continue
            c = corner_move[c_st[d], m]
            e = ud_move[e_st[d], m]
            s = sp_move[s_st[d], m]
            h = max(prune_c[c * 24 + s], prune_e[e * 24 + s])
            if d + 1 + h > bound:
                continue
            out[offset + d] = m
            if h == 0:
                return d + 1
            d += 1
            c_st[d], e_st[d], s_st[d] = c, e, s
            nxt[d] = 0
    return -1


@numba.njit(cache=True)
def _h1(t: int, f: int, s: int, prune_ts: np.ndarray, prune_fs: np.ndarray) -> int:
    """第一階段 heuristic：兩張 pruning table 取大者。"""
    return max(prune_ts[t * N_SLICE + s // 24], prune_fs[f * N_SLICE + s // 24])


@numba.njit(cache=True)
def _run_phase2(
    depth1: int,
    limit: int,
    path: np.ndarray,
    cs0: np.ndarray,
    es0: np.ndarray,
    corner_move: np.ndarray,
    ud_move: np.ndarray,
    sp_move: np.ndarray,
    prune_c: np.ndarray,
    prune_e: np.ndarray,
) -> int:
    """第一階段解 path[:depth1] 之後接第二階段；回傳第二階段長度，-1 表示在 limit 內無解。"""
    # 第二階段的座標需要真正的排列：把第一階段的轉法套到以塊為中心的狀態上
    cs = cs0.copy()
    es = es0.copy()
    for i in range(depth1):
        for p in range(8):
            cs[p] = CORNER_PIECE_MOVE[cs[p], path[i]]
        for p in range(12):
            es[p] = EDGE_PIECE_MOVE[es[p], path[i]]
    cp = np.empty(8, np.int64)
    for p in range(8):
        cp[cs[p] // 3] = p
    ep = np.empty(12, np.int64)
    for p in range(12):
        ep[es[p] // 2] = p
    sp = np.empty(4, np.int64)
    for i in range(4):
        sp[i] = ep[8 + i] - 8
    remaining = min(limit - depth1, MAX_PHASE2)
    if remaining < 0:
        return -1
    prev = path[depth1 - 1] // 3 if depth1 > 0 else -1
    return _phase2(
        _rank_perm(cp, 8), _rank_perm(ep[:8], 8), _rank_perm(sp, 4), remaining,
        corner_move, ud_move, sp_move, prune_c, prune_e, prev, path, depth1,
    )  # fmt: skip


@numba.njit(cache=True)
def _search(
    twist0: int,
    flip0: int,
    slice0: int,
    cs0: np.ndarray,
    es0: np.ndarray,
    twist_move: np.ndarray,
    flip_move: np.ndarray,
    slice_move: np.ndarray,
    corner_move: np.ndarray,
    ud_move: np.ndarray,
    sp_move: np.ndarray,
    prune_ts: np.ndarray,
    prune_fs: np.ndarray,
    prune_c: np.ndarray,
    prune_e: np.ndarray,
    target: int,
    max_total: int,
    deadline: float,
    best: np.ndarray,
) -> int:
    """二階段搜尋主迴圈；最佳解寫入 best，回傳長度（-1 表示沒找到）。"""
    best_len = -1
    limit = max_total  # 目前要找的總長度上限（含）
    path = np.zeros(MAX_PHASE1 + MAX_PHASE2 + 2, np.int64)
    t_st = np.empty(MAX_PHASE1 + 1, np.int64)
    f_st = np.empty(MAX_PHASE1 + 1, np.int64)
    s_st = np.empty(MAX_PHASE1 + 1, np.int64)
    nxt = np.zeros(MAX_PHASE1 + 1, np.int64)
    nodes = 0

    h0 = _h1(twist0, flip0, slice0, prune_ts, prune_fs)
    if h0 == 0:
        # 一開始就在 G1，直接做第二階段
        n2 = _run_phase2(0, limit, path, cs0, es0, corner_move, ud_move, sp_move, prune_c, prune_e)
        if n2 >= 0:
            best_len = n2
            best[:n2] = path[:n2]
            if best_len <= target:
                return best_len
            limit = best_len - 1
        h0 = 1  # 之後改找至少 1 步的第一階段解

    for depth1 in range(h0, MAX_PHASE1 + 1):
        if depth1 > limit:
            break
        t_st[0], f_st[0], s_st[0] = twist0, flip0, slice0
        d = 0
        nxt[0] = 0
        while d >= 0:
            if nxt[d] >= 18:
                d -= 1
                continue
            m = nxt[d]
            nxt[d] += 1
            face = m // 3
            if d > 0:
                pf = path[d - 1] // 3
                if face == pf or (face % 3 == pf % 3 and face < pf):
                    continue
            t = twist_move[t_st[d], m]
            f = flip_move[f_st[d], m]
            s = slice_move[s_st[d], m]
            nodes += 1
            if (nodes & 0x3FFF) == 0 and _now() > deadline:
                return best_len
            h = _h1(t, f, s, prune_ts, prune_fs)
            if d + 1 + h > depth1:
                continue
            path[d] = m
            if d + 1 < depth1:
                d += 1
                t_st[d], f_st[d], s_st[d] = t, f, s
                nxt[d] = 0
                continue
            # 到達第一階段的葉節點（h == 0）。最後一步若是第二階段的轉法，
            # 代表有更短的第一階段解，這個組合之前已經試過了，跳過。
            if IS_PHASE2[m]:
                continue
            n2 = _run_phase2(
                depth1, limit, path, cs0, es0, corner_move, ud_move, sp_move, prune_c, prune_e
            )
            if n2 >= 0:
                best_len = depth1 + n2
                best[:best_len] = path[:best_len]
                if best_len <= target:
                    return best_len
                limit = best_len - 1
            if _now() > deadline:
                return best_len
    return best_len


@numba.njit(cache=True)
def _rank_perm(p: np.ndarray, n: int) -> int:
    """完整排列的名次（與 core.coords.rank_partial_perm(p, n) 相同）。"""
    r = 0
    for i in range(n):
        smaller = 0
        for j in range(i):
            if p[j] < p[i]:
                smaller += 1
        f = 1
        for k in range(1, n - i):
            f *= k
        r += (p[i] - smaller) * f
    return r


def solve(
    cube: CubieCube,
    deadline: float,
    target: int = DEFAULT_TARGET,
    max_total: int = 30,
) -> list[Move] | None:
    """二階段法求解；回傳目前找到的最短解，超時前沒找到任何解則回傳 None。"""
    twist_move = movetable.get("move-twist")
    flip_move = movetable.get("move-flip")
    slice_move = movetable.get("move-slice-sorted")
    corner_move = movetable.get("move-corner-perm")
    ud_move = movetable.get("move-ud-edge-perm")
    sp_move = movetable.get("move-slice-perm")
    prunes = [_pruning(n, build=False, progress=None) for n in PRUNING_NAMES]
    cs, es = cube_to_pieces(cube)
    best = np.zeros(MAX_PHASE1 + MAX_PHASE2 + 2, np.int64)
    n = _search(
        coords.twist(cube), coords.flip(cube), coords.slice_sorted(cube),
        cs.astype(np.int64), es.astype(np.int64),
        twist_move, flip_move, slice_move, corner_move, ud_move, sp_move,
        prunes[0], prunes[1], prunes[2], prunes[3],
        target, max_total, deadline, best,
    )  # fmt: skip
    if n < 0:
        return None
    return [Move(int(m)) for m in best[:n]]


def solve_with_timeout(
    cube: CubieCube, timeout_s: float, target: int = DEFAULT_TARGET
) -> list[Move] | None:
    """方便從 Python 呼叫的版本：給秒數而不是截止時間。"""
    return solve(cube, time.perf_counter() + timeout_s, target)
