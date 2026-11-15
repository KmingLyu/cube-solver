"""依「塊清單」自動產生座標。

一個階段的目標，就是「哪些塊要歸位（solve）、哪些塊只要方向對（orient）」。
引擎把這些塊分成幾個 **component**，每個 component 是一個可以查表的座標：

- 非 full 模式：記錄每顆被追蹤的塊「在哪個位置、方向為何」。
  座標 = (位置的部分排列名次) × (方向的混合進位數)。
- full 模式：當某種塊（角或邊）全部都在目標裡時，改用「所有位置的方向」
  （角 3^7、邊 2^11）加上 solve 塊的位置。這比逐塊記方向小很多，
  而且剛好表達「這一種塊的方向全部要對」。

搜尋時的方塊狀態用「塊為中心」的陣列表示：`cs[角塊] = 位置*3 + 方向`、
`es[邊塊] = 位置*2 + 方向`。每顆塊各自只有 24 種狀態，
所以轉法只要查一張 24×18 的小表（每塊的 move table），任何 component 都能共用。

這個模組只認得「塊」與「目標種類」，完全不知道是哪一種解法。
"""

import hashlib
from dataclasses import dataclass
from math import perm

import numba
import numpy as np

from cube_solver.core.cubie import CORNER_NAMES, EDGE_NAMES, MOVE_CUBES, CubieCube

SOLVE = 0
"""目標種類：位置與方向都要對。"""
ORIENT = 1
"""目標種類：只要方向對。"""

N_CORNER_PIECES = 8
N_EDGE_PIECES = 12
COMPONENT_SIZE_CAP = 6_000_000
"""自動產生的 component 大小上限（狀態數）；超過就拆成多個 PDB，heuristic 取最大值。"""

FORMAT_VERSION = 1
"""座標編碼方式的版本；改了編碼就要加一，讓舊的快取表失效。"""

# ── 小型查表（numba 函式會把模組層級的 numpy 陣列當常數）──────────────

# NPK[n, k] = nPk，部分排列的數量
NPK = np.array([[perm(n, k) if k <= n else 0 for k in range(13)] for n in range(13)], np.int64)
POW3 = np.array([3**i for i in range(9)], np.int64)
POW2 = np.array([2**i for i in range(13)], np.int64)


def _piece_move_tables() -> tuple[np.ndarray, np.ndarray]:
    """每顆塊的 move table：`(位置, 方向) × 轉法 → (新位置, 新方向)`。

    轉法 M 之後，原本在位置 p 的塊會跑到 j（滿足 `M.cp[j] == p`），
    方向加上 M 在位置 j 造成的扭轉（與 CubieCube.multiply 的公式一致）。
    """
    corner = np.zeros((24, 18), np.int8)
    edge = np.zeros((24, 18), np.int8)
    for m, mc in enumerate(MOVE_CUBES):
        for p in range(8):
            j = mc.cp.index(p)
            for o in range(3):
                corner[p * 3 + o, m] = j * 3 + (o + mc.co[j]) % 3
        for p in range(12):
            j = mc.ep.index(p)
            for o in range(2):
                edge[p * 2 + o, m] = j * 2 + (o + mc.eo[j]) % 2
    return corner, edge


CORNER_PIECE_MOVE, EDGE_PIECE_MOVE = _piece_move_tables()

# 以「位置」為中心的轉法：full 模式要更新所有位置的方向
MOVE_CP = np.array([mc.cp for mc in MOVE_CUBES], np.int8)
MOVE_CO = np.array([mc.co for mc in MOVE_CUBES], np.int8)
MOVE_EP = np.array([mc.ep for mc in MOVE_CUBES], np.int8)
MOVE_EO = np.array([mc.eo for mc in MOVE_CUBES], np.int8)


# ── Component 定義 ────────────────────────────────────────────────


@dataclass(frozen=True)
class Component:
    """一個可查表的座標：追蹤哪些塊、各自的目標種類、是否用 full 方向。

    塊以 0..7（角）與 0..11（邊）表示，tuple 內已排序，讓相同內容的 component 共用快取。
    full 模式下只追蹤 solve 塊的位置（方向由「所有位置的方向」表達）。
    """

    corners: tuple[int, ...] = ()
    corner_kinds: tuple[int, ...] = ()
    corner_full: bool = False
    edges: tuple[int, ...] = ()
    edge_kinds: tuple[int, ...] = ()
    edge_full: bool = False

    @property
    def corner_part_size(self) -> int:
        k = len(self.corners)
        return perm(8, k) * (3**7 if self.corner_full else 3**k)

    @property
    def edge_part_size(self) -> int:
        k = len(self.edges)
        return perm(12, k) * (2**11 if self.edge_full else 2**k)

    @property
    def size(self) -> int:
        """座標的狀態總數。"""
        return self.corner_part_size * self.edge_part_size

    @property
    def key(self) -> str:
        """快取用的 hash：由定義內容產生，內容相同就共用同一個 PDB 檔。"""
        text = repr((FORMAT_VERSION, self))
        return hashlib.sha1(text.encode()).hexdigest()[:16]

    def describe(self) -> str:
        """人看得懂的說明，用在建表進度訊息。"""
        parts = []
        kind_mark = {SOLVE: "", ORIENT: "(o)"}
        if self.corner_full:
            parts.append("角方向")
        parts += [
            CORNER_NAMES[p] + kind_mark[k]
            for p, k in zip(self.corners, self.corner_kinds, strict=True)
        ]
        if self.edge_full:
            parts.append("邊方向")
        parts += [
            EDGE_NAMES[p] + kind_mark[k] for p, k in zip(self.edges, self.edge_kinds, strict=True)
        ]
        return " ".join(parts)

    def to_row(self) -> np.ndarray:
        """轉成 numba 函式使用的一列整數（layout 見 `_ROW_*` 常數）。"""
        row = np.zeros(ROW_LEN, np.int64)
        row[R_CK] = len(self.corners)
        row[R_CFULL] = int(self.corner_full)
        row[R_EK] = len(self.edges)
        row[R_EFULL] = int(self.edge_full)
        row[R_CPIECES : R_CPIECES + len(self.corners)] = self.corners
        row[R_CKINDS : R_CKINDS + len(self.corners)] = self.corner_kinds
        row[R_EPIECES : R_EPIECES + len(self.edges)] = self.edges
        row[R_EKINDS : R_EKINDS + len(self.edges)] = self.edge_kinds
        row[R_ESIZE] = self.edge_part_size
        return row


# numba 端的 component 描述（一列 int64）
R_CK, R_CFULL, R_EK, R_EFULL = 0, 1, 2, 3
R_CPIECES, R_CKINDS = 4, 12
R_EPIECES, R_EKINDS = 20, 32
R_ESIZE = 44
ROW_LEN = 45


def components_to_rows(components: list[Component]) -> np.ndarray:
    """多個 component → 2D 陣列，給 numba 使用。"""
    if not components:
        return np.zeros((0, ROW_LEN), np.int64)
    return np.stack([c.to_row() for c in components])


# ── 由目標自動切分 component ──────────────────────────────────────


TargetItem = tuple[str, int, int]
"""目標中的一項：(`"c"` 或 `"e"`, 塊編號, SOLVE/ORIENT)。"""


def partition(items: list[TargetItem], cap: int = COMPONENT_SIZE_CAP) -> list[Component]:
    """把一組目標（新的在前）切成數個大小不超過 cap 的 component。

    - 某種塊全部都在目標裡 → 該種塊用 full 方向，solve 塊的位置再分組
    - 其餘的塊依「新的在前」貪婪地塞進同一個 component，塞不下就開新的。
      新加入的塊與剛完成的塊放在一起，heuristic 比較能反映它們之間的牽制。
    """
    corners = [(p, k) for t, p, k in items if t == "c"]
    edges = [(p, k) for t, p, k in items if t == "e"]
    corner_full = len({p for p, _ in corners}) == N_CORNER_PIECES
    edge_full = len({p for p, _ in edges}) == N_EDGE_PIECES

    result: list[Component] = []
    if corner_full:
        solve = [p for p, k in corners if k == SOLVE]
        result += _full_chunks(solve, is_corner=True, cap=cap)
    if edge_full:
        solve = [p for p, k in edges if k == SOLVE]
        result += _full_chunks(solve, is_corner=False, cap=cap)

    pool = [("c", p, k) for p, k in corners if not corner_full]
    pool += [("e", p, k) for p, k in edges if not edge_full]
    # 依原本的先後順序（新的在前）排回去
    order = {(t, p): i for i, (t, p, _) in enumerate(items)}
    pool.sort(key=lambda it: order[(it[0], it[1])])

    current: list[TargetItem] = []
    for item in pool:
        trial = _make_component(current + [item])
        if current and trial.size > cap:
            result.append(_make_component(current))
            current = [item]
        else:
            current.append(item)
    if current:
        result.append(_make_component(current))
    return result


def _full_chunks(solve: list[int], is_corner: bool, cap: int) -> list[Component]:
    """full 模式：solve 塊依序分組，每組加上全部方向。"""
    n, ori = (8, 3**7) if is_corner else (12, 2**11)
    k = 0
    while k < len(solve) and perm(n, k + 1) * ori <= cap:
        k += 1
    k = max(k, 1)
    chunks = [solve[i : i + k] for i in range(0, len(solve), k)] or [[]]
    comps = []
    for chunk in chunks:
        pieces = tuple(sorted(chunk))
        kinds = (SOLVE,) * len(pieces)
        if is_corner:
            comps.append(Component(corners=pieces, corner_kinds=kinds, corner_full=True))
        else:
            comps.append(Component(edges=pieces, edge_kinds=kinds, edge_full=True))
    return comps


def _make_component(items: list[TargetItem]) -> Component:
    cs = sorted((p, k) for t, p, k in items if t == "c")
    es = sorted((p, k) for t, p, k in items if t == "e")
    return Component(
        corners=tuple(p for p, _ in cs),
        corner_kinds=tuple(k for _, k in cs),
        edges=tuple(p for p, _ in es),
        edge_kinds=tuple(k for _, k in es),
    )


# ── 預建的大型 component ────────────────────────────────────────

PREBUILT_COMPONENTS: tuple[Component, ...] = (
    # 全部 8 個角的位置與方向：8! × 3^7 = 88,179,840
    Component(corners=tuple(range(8)), corner_kinds=(SOLVE,) * 8, corner_full=True),
    # 6 個邊的位置與方向：12!/6! × 2^6 = 42,577,920（兩組合起來涵蓋全部 12 個邊）
    Component(edges=(0, 1, 2, 3, 4, 5), edge_kinds=(SOLVE,) * 6),
    Component(edges=(6, 7, 8, 9, 10, 11), edge_kinds=(SOLVE,) * 6),
)
"""比自動切分的上限大很多、啟動時一定會建的 component。

只要某個目標「蘊含」它的目標（它要求的條件，目標都要求了），它的距離就是目標的下界，
可以直接拿來加強 heuristic。這是通用的規則，與解法無關。
"""


def implies(items: list[TargetItem], component: Component) -> bool:
    """目標 items 成立時，component 的目標是否一定也成立。"""
    kinds = {(t, p): k for t, p, k in items}

    def covered(t: str, piece: int, kind: int) -> bool:
        k = kinds.get((t, piece))
        return k is not None and (k == SOLVE or kind == ORIENT)

    if component.corner_full and not all((("c", p) in kinds) for p in range(8)):
        return False
    if component.edge_full and not all((("e", p) in kinds) for p in range(12)):
        return False
    corners_ok = all(
        covered("c", p, k) for p, k in zip(component.corners, component.corner_kinds, strict=True)
    )
    edges_ok = all(
        covered("e", p, k) for p, k in zip(component.edges, component.edge_kinds, strict=True)
    )
    return corners_ok and edges_ok


def heuristic_components(items: list[TargetItem]) -> list[Component]:
    """一個目標用來算 heuristic 的所有 component：自動切分 + 被蘊含的預建大表。

    自動切分的 component 保證涵蓋所有目標塊，所以「全部為 0 ⇔ 目標成立」仍然成立。
    """
    comps = partition(items)
    keys = {c.key for c in comps}
    comps += [c for c in PREBUILT_COMPONENTS if implies(items, c) and c.key not in keys]
    return comps


# ── 狀態轉換 ─────────────────────────────────────────────────────


def cube_to_pieces(cube: CubieCube) -> tuple[np.ndarray, np.ndarray]:
    """CubieCube（以位置為中心）→ 以塊為中心的陣列 `cs`、`es`。"""
    cs = np.zeros(8, np.int8)
    es = np.zeros(12, np.int8)
    for pos in range(8):
        cs[cube.cp[pos]] = pos * 3 + cube.co[pos]
    for pos in range(12):
        es[cube.ep[pos]] = pos * 2 + cube.eo[pos]
    return cs, es


def pieces_to_cube(cs: np.ndarray, es: np.ndarray) -> CubieCube:
    """`cube_to_pieces` 的反函式。"""
    cube = CubieCube()
    for piece in range(8):
        pos, ori = divmod(int(cs[piece]), 3)
        cube.cp[pos], cube.co[pos] = piece, ori
    for piece in range(12):
        pos, ori = divmod(int(es[piece]), 2)
        cube.ep[pos], cube.eo[pos] = piece, ori
    return cube


def target_met(cube: CubieCube, items: list[TargetItem]) -> bool:
    """目標是否成立（純 Python，用於驗證與測試）。"""
    for t, piece, kind in items:
        if t == "c":
            pos = cube.cp.index(piece)
            ori = cube.co[pos]
        else:
            pos = cube.ep.index(piece)
            ori = cube.eo[pos]
        if ori != 0 or (kind == SOLVE and pos != piece):
            return False
    return True


# ── numba 核心：排名與反排名 ──────────────────────────────────────


@numba.njit(cache=True, inline="always")
def rank_kperm(pos: np.ndarray, k: int, n: int) -> int:
    """長度 k 的不重複位置序列 → 部分排列名次（與 core.coords.rank_partial_perm 相同）。"""
    r = 0
    for i in range(k):
        x = pos[i]
        smaller = 0
        for j in range(i):
            if pos[j] < x:
                smaller += 1
        r += (x - smaller) * NPK[n - i - 1, k - i - 1]
    return r


@numba.njit(cache=True, inline="always")
def unrank_kperm(r: int, k: int, n: int, out: np.ndarray) -> None:
    """部分排列名次 → 位置序列，寫入 out[:k]。"""
    used = 0  # 用 bit 記錄哪些位置已用過
    for i in range(k):
        base = NPK[n - i - 1, k - i - 1]
        d = r // base
        r -= d * base
        # 找第 d 個未使用的位置
        x = 0
        while True:
            if not (used >> x) & 1:
                if d == 0:
                    break
                d -= 1
            x += 1
        out[i] = x
        used |= 1 << x


@numba.njit(cache=True)
def component_index(row: np.ndarray, cs: np.ndarray, es: np.ndarray, buf: np.ndarray) -> int:
    """從以塊為中心的狀態算出 component 座標。buf 是長度 ≥ 12 的暫存陣列。"""
    ck = row[R_CK]
    ek = row[R_EK]
    # 角的部分
    for i in range(ck):
        buf[i] = cs[row[R_CPIECES + i]] // 3
    cpart = rank_kperm(buf, ck, 8)
    if row[R_CFULL]:
        for p in range(8):
            buf[cs[p] // 3] = cs[p] % 3  # buf 改存「每個位置的方向」
        tw = 0
        for i in range(7):
            tw = tw * 3 + buf[i]
        cpart = cpart * 2187 + tw
    else:
        o = 0
        for i in range(ck):
            o = o * 3 + cs[row[R_CPIECES + i]] % 3
        cpart = cpart * POW3[ck] + o
    # 邊的部分
    for i in range(ek):
        buf[i] = es[row[R_EPIECES + i]] // 2
    epart = rank_kperm(buf, ek, 12)
    if row[R_EFULL]:
        for p in range(12):
            buf[es[p] // 2] = es[p] % 2
        fl = 0
        for i in range(11):
            fl = fl * 2 + buf[i]
        epart = epart * 2048 + fl
    else:
        o = 0
        for i in range(ek):
            o = o * 2 + es[row[R_EPIECES + i]] % 2
        epart = epart * POW2[ek] + o
    return cpart * row[R_ESIZE] + epart


@numba.njit(cache=True)
def component_unrank(
    row: np.ndarray,
    idx: int,
    cpos: np.ndarray,
    cori: np.ndarray,
    cfull: np.ndarray,
    epos: np.ndarray,
    eori: np.ndarray,
    efull: np.ndarray,
) -> None:
    """座標 → 被追蹤塊的位置與方向（full 模式另外還原所有位置的方向）。"""
    ck = row[R_CK]
    ek = row[R_EK]
    esize = row[R_ESIZE]
    cpart = idx // esize
    epart = idx - cpart * esize
    # 角
    if row[R_CFULL]:
        tw = cpart % 2187
        cpart //= 2187
        total = 0
        for i in range(6, -1, -1):
            cfull[i] = tw % 3
            total += cfull[i]
            tw //= 3
        cfull[7] = (3 - total % 3) % 3
        unrank_kperm(cpart, ck, 8, cpos)
        for i in range(ck):
            cori[i] = cfull[cpos[i]]
    else:
        o = cpart % POW3[ck]
        cpart //= POW3[ck]
        for i in range(ck - 1, -1, -1):
            cori[i] = o % 3
            o //= 3
        unrank_kperm(cpart, ck, 8, cpos)
    # 邊
    if row[R_EFULL]:
        fl = epart % 2048
        epart //= 2048
        total = 0
        for i in range(10, -1, -1):
            efull[i] = fl % 2
            total += efull[i]
            fl //= 2
        efull[11] = total % 2
        unrank_kperm(epart, ek, 12, epos)
        for i in range(ek):
            eori[i] = efull[epos[i]]
    else:
        o = epart % POW2[ek]
        epart //= POW2[ek]
        for i in range(ek - 1, -1, -1):
            eori[i] = o % 2
            o //= 2
        unrank_kperm(epart, ek, 12, epos)


@numba.njit(cache=True)
def component_is_goal(
    row: np.ndarray,
    cpos: np.ndarray,
    cori: np.ndarray,
    cfull: np.ndarray,
    epos: np.ndarray,
    eori: np.ndarray,
    efull: np.ndarray,
) -> bool:
    """已 unrank 的狀態是否滿足 component 的目標。"""
    for i in range(row[R_CK]):
        if cori[i] != 0:
            return False
        if row[R_CKINDS + i] == 0 and cpos[i] != row[R_CPIECES + i]:
            return False
    if row[R_CFULL]:
        for i in range(8):
            if cfull[i] != 0:
                return False
    for i in range(row[R_EK]):
        if eori[i] != 0:
            return False
        if row[R_EKINDS + i] == 0 and epos[i] != row[R_EPIECES + i]:
            return False
    if row[R_EFULL]:
        for i in range(12):
            if efull[i] != 0:
                return False
    return True


@numba.njit(cache=True)
def component_apply_rank(
    row: np.ndarray,
    m: int,
    cpos: np.ndarray,
    cori: np.ndarray,
    cfull: np.ndarray,
    epos: np.ndarray,
    eori: np.ndarray,
    efull: np.ndarray,
    buf: np.ndarray,
) -> int:
    """對已 unrank 的狀態套用轉法 m，回傳新座標（不修改輸入陣列）。"""
    ck = row[R_CK]
    ek = row[R_EK]
    # 角：被追蹤的塊各自查 24×18 的表
    for i in range(ck):
        s = CORNER_PIECE_MOVE[cpos[i] * 3 + cori[i], m]
        buf[i] = s // 3
        buf[12 + i] = s % 3
    cpart = rank_kperm(buf, ck, 8)
    if row[R_CFULL]:
        # 新位置 j 的方向 = 舊位置 MOVE_CP[m, j] 的方向 + 這個轉法在 j 的扭轉
        tw = 0
        for j in range(7):
            tw = tw * 3 + (cfull[MOVE_CP[m, j]] + MOVE_CO[m, j]) % 3
        cpart = cpart * 2187 + tw
    else:
        o = 0
        for i in range(ck):
            o = o * 3 + buf[12 + i]
        cpart = cpart * POW3[ck] + o
    # 邊
    for i in range(ek):
        s = EDGE_PIECE_MOVE[epos[i] * 2 + eori[i], m]
        buf[i] = s // 2
        buf[12 + i] = s % 2
    epart = rank_kperm(buf, ek, 12)
    if row[R_EFULL]:
        fl = 0
        for j in range(11):
            fl = fl * 2 + (efull[MOVE_EP[m, j]] + MOVE_EO[m, j]) % 2
        epart = epart * 2048 + fl
    else:
        o = 0
        for i in range(ek):
            o = o * 2 + buf[12 + i]
        epart = epart * POW2[ek] + o
    return cpart * row[R_ESIZE] + epart
