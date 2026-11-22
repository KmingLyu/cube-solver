"""Cubie 表示法：用 8 個角塊與 12 個邊塊的排列與方向描述整顆方塊。

位置與塊的編號沿用 Kociemba 的慣例：

- 角塊：URF UFL ULB UBR DFR DLF DBL DRB（0..7）
- 邊塊：UR UF UL UB DR DF DL DB FR FL BL BR（0..11）

`cp[i]` 是「位置 i 上放的是哪一顆角塊」，`co[i]` 是該位置角塊的方向（0/1/2）；
邊塊的 `ep`、`eo` 同理（方向 0/1）。
"""

from collections.abc import Iterable
from dataclasses import dataclass, field

from cube_solver.core.moves import Move
from cube_solver.errors import FlipError, InvalidPieceError, ParityError, TwistError

CORNER_NAMES: tuple[str, ...] = ("URF", "UFL", "ULB", "UBR", "DFR", "DLF", "DBL", "DRB")
EDGE_NAMES: tuple[str, ...] = (
    "UR", "UF", "UL", "UB", "DR", "DF", "DL", "DB", "FR", "FL", "BL", "BR",
)  # fmt: skip

N_CORNERS = 8
N_EDGES = 12


@dataclass
class CubieCube:
    """方塊狀態。預設值就是復原狀態。"""

    cp: list[int] = field(default_factory=lambda: list(range(N_CORNERS)))
    co: list[int] = field(default_factory=lambda: [0] * N_CORNERS)
    ep: list[int] = field(default_factory=lambda: list(range(N_EDGES)))
    eo: list[int] = field(default_factory=lambda: [0] * N_EDGES)

    def copy(self) -> "CubieCube":
        """深複製。"""
        return CubieCube(self.cp[:], self.co[:], self.ep[:], self.eo[:])

    def is_solved(self) -> bool:
        """是否為復原狀態。"""
        return self == CubieCube()

    # ── 組合 ─────────────────────────────────────────────────────

    def multiply(self, other: "CubieCube") -> "CubieCube":
        """回傳「先做 self、再做 other」的結果，self 不變。

        為什麼是 `self.cp[other.cp[i]]`：做完 other 之後，位置 i 上的塊
        來自 other 搬過來的位置 `other.cp[i]`，而那個位置原本放的是 `self.cp[other.cp[i]]`。
        方向也一樣跟著搬，再加上 other 在位置 i 造成的扭轉。
        """
        cp = [self.cp[other.cp[i]] for i in range(N_CORNERS)]
        co = [(self.co[other.cp[i]] + other.co[i]) % 3 for i in range(N_CORNERS)]
        ep = [self.ep[other.ep[i]] for i in range(N_EDGES)]
        eo = [(self.eo[other.ep[i]] + other.eo[i]) % 2 for i in range(N_EDGES)]
        return CubieCube(cp, co, ep, eo)

    def inverse(self) -> "CubieCube":
        """反狀態：`self.multiply(self.inverse())` 為復原狀態。

        位置 i 上要放回「原本在 i、現在被搬到 j 的那顆」：找到 `self.cp[j] == i` 的 j，
        方向也要抵銷 self 在那裡造成的扭轉。
        """
        cp = [0] * N_CORNERS
        co = [0] * N_CORNERS
        for j, piece in enumerate(self.cp):
            cp[piece] = j
        for i in range(N_CORNERS):
            co[i] = -self.co[cp[i]] % 3
        ep = [0] * N_EDGES
        eo = [0] * N_EDGES
        for j, piece in enumerate(self.ep):
            ep[piece] = j
        for i in range(N_EDGES):
            eo[i] = -self.eo[ep[i]] % 2
        return CubieCube(cp, co, ep, eo)

    def apply(self, move: Move) -> "CubieCube":
        """套用一個轉法，回傳新狀態。2、3 次轉就是基本轉法重複套用。"""
        result = self
        basic = BASIC_MOVES[move.face]
        for _ in range(move.power):
            result = result.multiply(basic)
        return result

    def apply_moves(self, moves: Iterable[Move]) -> "CubieCube":
        """依序套用多個轉法。"""
        result = self
        for m in moves:
            result = result.apply(m)
        return result

    # ── 合法性 ───────────────────────────────────────────────────

    def validate(self) -> None:
        """檢查是否為實體方塊可能出現的狀態，不合法時丟出具名例外。"""
        if sorted(self.cp) != list(range(N_CORNERS)) or sorted(self.ep) != list(range(N_EDGES)):
            raise InvalidPieceError("有塊重複或缺少")
        if any(o not in (0, 1, 2) for o in self.co) or any(o not in (0, 1) for o in self.eo):
            raise InvalidPieceError("方向值超出範圍")
        # 每個面轉都同時對角塊與邊塊做一次 4-cycle（各為奇排列），所以兩者奇偶必定相同
        if permutation_parity(self.cp) != permutation_parity(self.ep):
            raise ParityError("排列奇偶不一致：角塊與邊塊的交換次數奇偶不同（例如只交換了兩個塊）")
        # 每個轉法讓角塊方向總和變化 3 的倍數，所以合法狀態的總和一定是 3 的倍數
        if sum(self.co) % 3 != 0:
            raise TwistError("角塊方向和不對：有角塊被單獨扭轉")
        if sum(self.eo) % 2 != 0:
            raise FlipError("邊塊方向和不對：有邊塊被單獨翻轉")


def permutation_parity(perm: list[int]) -> int:
    """排列的奇偶（0 = 偶、1 = 奇），用逆序數計算。"""
    inversions = sum(
        1 for i in range(len(perm)) for j in range(i + 1, len(perm)) if perm[i] > perm[j]
    )
    return inversions % 2


# ── 6 個基本轉法（順時針 90°）──────────────────────────────────────
# 方向慣例：U/D 不改方向；F/B/L/R 使 4 顆角塊依序 +1 +2 +1 +2；只有 F/B 翻邊。

_U = CubieCube(
    cp=[3, 0, 1, 2, 4, 5, 6, 7],
    co=[0, 0, 0, 0, 0, 0, 0, 0],
    ep=[3, 0, 1, 2, 4, 5, 6, 7, 8, 9, 10, 11],
    eo=[0] * 12,
)
_R = CubieCube(
    cp=[4, 1, 2, 0, 7, 5, 6, 3],
    co=[2, 0, 0, 1, 1, 0, 0, 2],
    ep=[8, 1, 2, 3, 11, 5, 6, 7, 4, 9, 10, 0],
    eo=[0] * 12,
)
_F = CubieCube(
    cp=[1, 5, 2, 3, 0, 4, 6, 7],
    co=[1, 2, 0, 0, 2, 1, 0, 0],
    ep=[0, 9, 2, 3, 4, 8, 6, 7, 1, 5, 10, 11],
    eo=[0, 1, 0, 0, 0, 1, 0, 0, 1, 1, 0, 0],
)
_D = CubieCube(
    cp=[0, 1, 2, 3, 5, 6, 7, 4],
    co=[0, 0, 0, 0, 0, 0, 0, 0],
    ep=[0, 1, 2, 3, 5, 6, 7, 4, 8, 9, 10, 11],
    eo=[0] * 12,
)
_L = CubieCube(
    cp=[0, 2, 6, 3, 4, 1, 5, 7],
    co=[0, 1, 2, 0, 0, 2, 1, 0],
    ep=[0, 1, 10, 3, 4, 5, 9, 7, 8, 2, 6, 11],
    eo=[0] * 12,
)
_B = CubieCube(
    cp=[0, 1, 3, 7, 4, 5, 2, 6],
    co=[0, 0, 1, 2, 0, 0, 2, 1],
    ep=[0, 1, 2, 11, 4, 5, 6, 10, 8, 9, 3, 7],
    eo=[0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 1, 1],
)

BASIC_MOVES: tuple[CubieCube, ...] = (_U, _R, _F, _D, _L, _B)
"""依 URFDLB 順序的 6 個基本轉法。"""


def _build_move_cubes() -> tuple[CubieCube, ...]:
    cubes = []
    for basic in BASIC_MOVES:
        c = CubieCube()
        for _ in range(3):
            c = c.multiply(basic)
            cubes.append(c)
    return tuple(cubes)


MOVE_CUBES: tuple[CubieCube, ...] = _build_move_cubes()
"""18 種轉法各自對應的 CubieCube（對復原狀態套用該轉法的結果），以 Move 編號索引。"""
