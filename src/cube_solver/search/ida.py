"""IDA*（Iterative Deepening A*）。

IDA* 是深度優先搜尋加上「步數上限」：每一輪只展開 `已走步數 + heuristic ≤ 上限` 的節點，
找不到就把上限加一再來。只要 heuristic 不高估（admissible），第一個找到的解就是最短解；
而且記憶體只需要一條路徑，適合狀態空間巨大的魔術方塊。

這個模組有兩個版本：

- `ida_star`：通用、易讀的純 Python 版本，狀態與 heuristic 都是任意的 Python 物件與函式。
- `ida_star_pieces`：給階段引擎與 Korf 用的 numba 版本，狀態固定為以塊為中心的陣列、
  heuristic 固定為「多組 PDB」，速度快上百倍。兩者演算法相同。

兩者都使用同樣的剪枝規則：
- 同一面不連續轉（`R R` 等於 `R2`，已經在轉法裡）
- 對面（例如 U 與 D）互不影響，只允許一種順序（先 U 再 D，不允許先 D 再 U）
"""

import os
import time
from collections.abc import Callable, Hashable, Sequence
from concurrent.futures import ThreadPoolExecutor

import numba
import numpy as np

from cube_solver.engine.coord_builder import (
    CORNER_PIECE_MOVE,
    EDGE_PIECE_MOVE,
    component_index,
)
from cube_solver.tables.pdb import lookup

FOUND = 0
"""搜尋結果：找到解。"""
EXHAUSTED = 1
"""搜尋結果：在深度上限內確定無解。"""
TIMEOUT = 2
"""搜尋結果：超時。"""


def _allowed_after(prev_face: int, face: int, repeat_ok: bool = False) -> bool:
    """剪枝：同面不連續、對面只允許「小編號在前」的順序。

    `repeat_ok` 用於限定轉法只開放部分角度時（例如只有 R），此時 `R R` 是必要的。
    """
    if prev_face < 0:
        return True
    if face == prev_face:
        return repeat_ok
    # URFDLB 中 i 與 i+3 為對面；先 D 再 U 與先 U 再 D 結果相同，只保留後者
    return not (face % 3 == prev_face % 3 and face < prev_face)


def ida_star[S: Hashable](
    start: S,
    goal: Callable[[S], bool],
    moves: Sequence[tuple[int, int, Callable[[S], S]]],
    h: Callable[[S], int],
    timeout: float,
    max_depth: int = 30,
) -> list[int] | None:
    """通用 IDA*。

    Args:
        start: 起始狀態。
        goal: 判斷是否到達目標。
        moves: 每個轉法為 `(轉法編號, 面編號, 套用函式)`；面編號用於剪枝。
        h: heuristic，不可高估剩餘步數。
        timeout: 秒數，超過就回傳 None。
        max_depth: 深度上限。

    Returns:
        轉法編號串列（最短解），找不到或超時回傳 None。
    """
    deadline = time.perf_counter() + timeout
    path: list[int] = []

    def dfs(state: S, g: int, bound: int, prev_face: int) -> int | bool:
        """回傳 True 表示找到；否則回傳超出上限時看到的最小 f 值（下一輪的上限）。"""
        f = g + h(state)
        if f > bound:
            return f
        if goal(state):
            return True
        if time.perf_counter() > deadline:
            raise TimeoutError
        smallest = 1 << 30
        for move_id, face, apply in moves:
            if not _allowed_after(prev_face, face):
                continue
            path.append(move_id)
            result = dfs(apply(state), g + 1, bound, face)
            if result is True:
                return True
            path.pop()
            smallest = min(smallest, int(result))
        return smallest

    bound = h(start)
    try:
        while bound <= max_depth:
            result = dfs(start, 0, bound, -1)
            if result is True:
                return path
            bound = int(result)
    except TimeoutError:
        return None
    return None


# ── numba 版本 ───────────────────────────────────────────────────


@numba.njit(cache=True)
def _now() -> float:
    with numba.objmode(t="float64"):
        t = time.perf_counter()
    return t


@numba.njit(cache=True, nogil=True)
def heuristic(
    cs: np.ndarray,
    es: np.ndarray,
    rows: np.ndarray,
    arena: np.ndarray,
    offsets: np.ndarray,
    opt_ptr: np.ndarray,
    opt_comps: np.ndarray,
    buf: np.ndarray,
    limit: int,
) -> int:
    """多選項目標的 heuristic：min（各選項） of max（該選項的各 PDB）。

    一般階段只有一個選項；`order: any` 時每組塊是一個選項，達成任一個即可，
    所以取最小值才不會高估。

    limit：呼叫端只在乎「是否超過 limit」。某個選項一旦超過就不必再查它剩下的表
    （查大表很花時間，而 IDA* 大部分節點都會被剪掉）；全部選項都超過時回傳 limit + 1。
    """
    best = limit + 1
    for o in range(opt_ptr.size - 1):
        hmax = 0
        for t in range(opt_ptr[o], opt_ptr[o + 1]):
            c = opt_comps[t]
            v = lookup(arena, offsets[c], component_index(rows[c], cs, es, buf))
            if v > hmax:
                hmax = v
                if hmax >= best:
                    break  # 這個選項已經不會更好
        if hmax < best:
            best = hmax
    return best


@numba.njit(cache=True, nogil=True)
def _dfs_bound(
    cs0: np.ndarray,
    es0: np.ndarray,
    prefix: np.ndarray,
    moves: np.ndarray,
    face_repeat: np.ndarray,
    rows: np.ndarray,
    arena: np.ndarray,
    offsets: np.ndarray,
    opt_ptr: np.ndarray,
    opt_comps: np.ndarray,
    bound: int,
    deadline: float,
    stop: np.ndarray,
    out_path: np.ndarray,
) -> tuple[int, int]:
    """IDA* 的一輪（固定上限 bound），只搜尋以 prefix 開頭的子樹。

    用迴圈取代遞迴（numba 對深遞迴支援較差，也比較快）。`nogil=True` 讓多個 Python
    執行緒能同時跑不同的子樹；stop[0] 被其他執行緒設為 1 時提早結束。

    Returns:
        (狀態, 解的長度)；狀態為 FOUND / EXHAUSTED（這個子樹在此上限內無解）/ TIMEOUT。
    """
    nm = moves.size
    buf = np.empty(24, np.int64)
    cs_stack = np.empty((bound + 1, 8), np.int8)
    es_stack = np.empty((bound + 1, 12), np.int8)
    next_move = np.zeros(bound + 1, np.int64)
    cs_stack[0] = cs0
    es_stack[0] = es0

    # 先走完 prefix
    k = prefix.size
    for d in range(k):
        m = prefix[d]
        for p in range(8):
            cs_stack[d + 1, p] = CORNER_PIECE_MOVE[cs_stack[d, p], m]
        for p in range(12):
            es_stack[d + 1, p] = EDGE_PIECE_MOVE[es_stack[d, p], m]
        out_path[d] = m
    h = heuristic(
        cs_stack[k], es_stack[k], rows, arena, offsets, opt_ptr, opt_comps, buf, bound - k
    )
    if k + h > bound:
        return 1, 0
    if h == 0:
        return 0, k

    nodes = 0
    d = k
    next_move[d] = 0
    while d >= k:
        if next_move[d] >= nm:
            d -= 1  # 這一層的轉法都試過了，回到上一層
            continue
        m = moves[next_move[d]]
        next_move[d] += 1
        face = m // 3
        if d > 0:
            prev = out_path[d - 1] // 3
            if face == prev and not face_repeat[face]:
                continue
            if face % 3 == prev % 3 and face < prev:
                continue
        # 套用轉法：每顆塊查自己的 24×18 小表
        for p in range(8):
            cs_stack[d + 1, p] = CORNER_PIECE_MOVE[cs_stack[d, p], m]
        for p in range(12):
            es_stack[d + 1, p] = EDGE_PIECE_MOVE[es_stack[d, p], m]
        nodes += 1
        if (nodes & 0xFFFF) == 0:
            if stop[0] != 0:
                return 1, 0
            if _now() > deadline:
                return 2, 0
        limit = bound - d - 1
        h = heuristic(
            cs_stack[d + 1], es_stack[d + 1], rows, arena, offsets, opt_ptr, opt_comps, buf, limit
        )
        if h > limit:
            continue
        out_path[d] = m
        if h == 0:
            return 0, d + 1
        d += 1
        next_move[d] = 0
    return 1, 0


def _allowed_prefixes(moves: np.ndarray, face_repeat: np.ndarray, length: int) -> list[list[int]]:
    """所有符合剪枝規則、長度為 length 的開頭轉法序列（用來把搜尋樹切給多個執行緒）。"""
    result: list[list[int]] = [[]]
    for _ in range(length):
        nxt = []
        for seq in result:
            for m in moves:
                m = int(m)
                if seq:
                    prev, face = seq[-1] // 3, m // 3
                    if face == prev and not face_repeat[face]:
                        continue
                    if face % 3 == prev % 3 and face < prev:
                        continue
                nxt.append([*seq, m])
        result = nxt
    return result


_POOL = ThreadPoolExecutor(max_workers=os.cpu_count() or 4, thread_name_prefix="ida")
PARALLEL_PREFIX = 2
"""切子樹時固定開頭的步數；18 種轉法下約 240 個子樹，足夠平均分給所有核心。"""


def ida_star_pieces(
    cs0: np.ndarray,
    es0: np.ndarray,
    moves: np.ndarray,
    face_repeat: np.ndarray,
    rows: np.ndarray,
    arena: np.ndarray,
    offsets: np.ndarray,
    opt_ptr: np.ndarray,
    opt_comps: np.ndarray,
    max_depth: int,
    deadline: float,
    out_path: np.ndarray,
) -> tuple[int, int]:
    """IDA*（多執行緒）。

    每一輪（固定上限）把搜尋樹依開頭兩步切成很多子樹，交給執行緒池並行搜尋；
    同一輪內找到的解長度都等於上限，所以任何一個都是最佳解。

    Args:
        cs0, es0: 起始狀態（以塊為中心）。
        moves: 允許的轉法編號（0..17）。
        face_repeat: 長度 6；某面若沒有開放全部角度（例如只允許 R），
            就必須允許同面連續（R R = R2），此時為 1。
        rows: 各 component 的描述。
        arena, offsets: 所有 4 bit PDB 的連續儲存區，與各 component 的表在其中的起點。
        opt_ptr, opt_comps: 選項 o 使用 `opt_comps[opt_ptr[o]:opt_ptr[o+1]]` 這些 component。
        max_depth: 深度上限。
        deadline: `time.perf_counter()` 的截止時間。
        out_path: 找到解時寫入轉法。

    Returns:
        (狀態, 解的長度)；狀態為 FOUND / EXHAUSTED / TIMEOUT。
    """
    cs0 = np.ascontiguousarray(cs0, np.int8)
    es0 = np.ascontiguousarray(es0, np.int8)
    buf = np.empty(24, np.int64)
    h0 = int(heuristic(cs0, es0, rows, arena, offsets, opt_ptr, opt_comps, buf, 1 << 20))
    if h0 == 0:
        return FOUND, 0
    args = (moves, face_repeat, rows, arena, offsets, opt_ptr, opt_comps)

    for bound in range(h0, max_depth + 1):
        if time.perf_counter() > deadline:
            return TIMEOUT, 0
        # 上限很小時切子樹不划算，直接單執行緒
        k = PARALLEL_PREFIX if bound > PARALLEL_PREFIX + 3 else 0
        stop = np.zeros(1, np.int64)

        def task(prefix: list[int], bound: int = bound, stop: np.ndarray = stop):
            path = np.zeros(max_depth + 1, np.int64)
            status, length = _dfs_bound(
                cs0, es0, np.array(prefix, np.int64), *args, bound, deadline, stop, path
            )
            if status == FOUND:
                stop[0] = 1  # 通知其他執行緒停下來
            return status, length, path

        futures = [_POOL.submit(task, p) for p in _allowed_prefixes(moves, face_repeat, k)]
        timed_out = False
        found: tuple[int, np.ndarray] | None = None
        for fut in futures:
            status, length, path = fut.result()
            if status == FOUND and found is None:
                found = (length, path)
            elif status == TIMEOUT:
                timed_out = True
        if found is not None:
            length, path = found
            out_path[:length] = path[:length]
            return FOUND, length
        if timed_out:
            return TIMEOUT, 0
    return EXHAUSTED, 0
