"""座標：把方塊的部分狀態壓成一個整數 index，用來查表。

排列與組合都用「排名（rank）」的方式編號：把所有可能的排列依字典序排好，
某個排列的 index 就是它排在第幾個。這樣 index 連續、沒有空洞，可以直接當陣列 index。
"""

from math import comb, factorial, perm

from cube_solver.core.cubie import N_CORNERS, N_EDGES, CubieCube

N_TWIST = 3**7  # 2187：前 7 個角的方向，第 8 個由總和決定
N_FLIP = 2**11  # 2048：前 11 個邊的方向，第 12 個由總和決定
N_SLICE = comb(12, 4)  # 495：4 個中層邊塊佔了哪 4 個位置
N_SLICE_SORTED = N_SLICE * 24  # 11880：再加上它們的順序
N_CORNER_PERM = factorial(8)  # 40320
N_UD_EDGE_PERM = factorial(8)  # 40320：第二階段 U/D 層 8 個邊的排列
N_SLICE_PERM = 24  # 第二階段中層 4 個邊的排列

SLICE_EDGES = (8, 9, 10, 11)  # FR FL BL BR


# ── 通用排名函式 ─────────────────────────────────────────────────


def rank_partial_perm(seq: list[int], n: int) -> int:
    """長度 k、取自 0..n-1 且不重複的序列 → 0..nPk-1。

    第 i 個元素有「剩下還沒用過的數」可選，把它在剩餘數中的名次當作混合進位的一位數。
    """
    k = len(seq)
    used: list[int] = []
    rank = 0
    for i, x in enumerate(seq):
        smaller_used = sum(1 for u in used if u < x)
        digit = x - smaller_used  # x 在尚未使用的數之中排第幾
        rank += digit * perm(n - i - 1, k - i - 1)
        used.append(x)
    return rank


def unrank_partial_perm(rank: int, k: int, n: int) -> list[int]:
    """`rank_partial_perm` 的反函式。"""
    free = list(range(n))
    seq = []
    for i in range(k):
        base = perm(n - i - 1, k - i - 1)
        digit, rank = divmod(rank, base)
        seq.append(free.pop(digit))
    return seq


def rank_combination(positions: list[int]) -> int:
    """遞增的位置集合 → 組合編號（colex 排序：Σ C(p_i, i+1)）。"""
    return sum(comb(p, i + 1) for i, p in enumerate(sorted(positions)))


def unrank_combination(rank: int, k: int, n: int) -> list[int]:
    """`rank_combination` 的反函式，回傳遞增的位置。"""
    positions = []
    for i in range(k, 0, -1):
        p = i - 1
        while p + 1 < n and comb(p + 1, i) <= rank:
            p += 1
        positions.append(p)
        rank -= comb(p, i)
        n = p
    return sorted(positions)


# ── 方向座標 ─────────────────────────────────────────────────────


def twist(c: CubieCube) -> int:
    """角塊方向座標 0..2186。"""
    v = 0
    for i in range(N_CORNERS - 1):
        v = v * 3 + c.co[i]
    return v


def set_twist(c: CubieCube, v: int) -> None:
    """把角塊方向設成座標 v；最後一個角補到總和為 3 的倍數。"""
    total = 0
    for i in range(N_CORNERS - 2, -1, -1):
        c.co[i] = v % 3
        total += c.co[i]
        v //= 3
    c.co[N_CORNERS - 1] = (-total) % 3


def flip(c: CubieCube) -> int:
    """邊塊方向座標 0..2047。"""
    v = 0
    for i in range(N_EDGES - 1):
        v = v * 2 + c.eo[i]
    return v


def set_flip(c: CubieCube, v: int) -> None:
    """把邊塊方向設成座標 v；最後一個邊補到總和為偶數。"""
    total = 0
    for i in range(N_EDGES - 2, -1, -1):
        c.eo[i] = v % 2
        total += c.eo[i]
        v //= 2
    c.eo[N_EDGES - 1] = total % 2


# ── 排列座標 ─────────────────────────────────────────────────────


def slice_sorted(c: CubieCube) -> int:
    """中層 4 個邊塊的位置與順序 0..11879 = 組合 × 24 + 順序。

    位置先換成 `11 - p` 再排名，讓「4 個邊都在中層」對應到組合編號 0，
    也就是第二階段的狀態恰好是座標 0..23。
    """
    positions = [i for i in range(N_EDGES) if c.ep[i] in SLICE_EDGES]
    order = [c.ep[i] - 8 for i in positions]
    return rank_combination([11 - p for p in positions]) * 24 + rank_partial_perm(order, 4)


def set_slice_sorted(c: CubieCube, v: int) -> None:
    """把中層邊塊放到座標 v 指定的位置與順序，其他邊塊依序填入其餘位置。"""
    comb_rank, order_rank = divmod(v, 24)
    positions = sorted(11 - p for p in unrank_combination(comb_rank, 4, N_EDGES))
    order = unrank_partial_perm(order_rank, 4, 4)
    others = iter(range(8))
    for i in range(N_EDGES):
        c.ep[i] = -1
    for p, o in zip(positions, order, strict=True):
        c.ep[p] = 8 + o
    for i in range(N_EDGES):
        if c.ep[i] == -1:
            c.ep[i] = next(others)


def corner_perm(c: CubieCube) -> int:
    """角塊排列 0..40319。"""
    return rank_partial_perm(c.cp, 8)


def set_corner_perm(c: CubieCube, v: int) -> None:
    """把角塊排列設成座標 v。"""
    c.cp = unrank_partial_perm(v, 8, 8)


def ud_edge_perm(c: CubieCube) -> int:
    """第二階段：U/D 層 8 個位置上的邊塊排列 0..40319（前提是中層邊塊都在中層）。"""
    return rank_partial_perm(c.ep[:8], 8)


def set_ud_edge_perm(c: CubieCube, v: int) -> None:
    """設定 U/D 層邊塊排列，中層保持原狀。"""
    c.ep[:8] = unrank_partial_perm(v, 8, 8)


def slice_perm(c: CubieCube) -> int:
    """第二階段：中層 4 個位置上的邊塊排列 0..23。"""
    return rank_partial_perm([e - 8 for e in c.ep[8:]], 4)


def set_slice_perm(c: CubieCube, v: int) -> None:
    """設定中層邊塊排列，U/D 層保持原狀。"""
    c.ep[8:] = [8 + e for e in unrank_partial_perm(v, 4, 4)]
