"""核心認得的 18 種面轉。

核心只處理這 18 種轉法（HTM）；自訂代號、整顆轉動等記號都在 notation 層換算。
每個轉法用 0..17 的整數表示：`face * 3 + (power - 1)`，
face 依 URFDLB 順序為 0..5，power 為 1（90°）、2（180°）、3（逆時針 90°）。
"""

from enum import IntEnum

FACES: str = "URFDLB"
"""六個面，順序與 facelet 字串一致。"""

SUFFIXES: tuple[str, ...] = ("", "2", "'")
"""轉 90°、180°、270°（逆時針 90°）的後綴。"""

MOVE_NAMES: list[str] = [face + suffix for face in FACES for suffix in SUFFIXES]
"""18 種面轉：U U2 U' R R2 R' … B B2 B'。"""


class Move(IntEnum):
    """18 種面轉。成員名稱用 `i` 代表逆時針（Python 識別字不能有 `'`）。"""

    U = 0
    U2 = 1
    Ui = 2
    R = 3
    R2 = 4
    Ri = 5
    F = 6
    F2 = 7
    Fi = 8
    D = 9
    D2 = 10
    Di = 11
    L = 12
    L2 = 13
    Li = 14
    B = 15
    B2 = 16
    Bi = 17

    @property
    def face(self) -> int:
        """面的編號（URFDLB → 0..5）。"""
        return self.value // 3

    @property
    def power(self) -> int:
        """順時針 90° 的次數：1、2 或 3。"""
        return self.value % 3 + 1

    @property
    def inverse(self) -> "Move":
        """反向轉法（U ↔ U'，U2 不變）。"""
        return Move(self.face * 3 + (3 - self.power))

    @classmethod
    def from_face_power(cls, face: int, power: int) -> "Move":
        """由面與次數建立轉法；power 會先取 mod 4，0 次不合法。"""
        power %= 4
        if power == 0:
            raise ValueError("轉 0 次不是一個轉法")
        return cls(face * 3 + power - 1)

    def __str__(self) -> str:
        return MOVE_NAMES[self.value]


ALL_MOVES: tuple[Move, ...] = tuple(Move)
"""全部 18 種轉法。"""


def invert(moves: list[Move]) -> list[Move]:
    """序列的反序列：倒過來並把每一步反向。"""
    return [m.inverse for m in reversed(moves)]


def axis(face: int) -> int:
    """面所在的軸：U/D → 0、R/L → 1、F/B → 2。

    同一軸上的兩個面（對面）轉動互不影響，可以交換順序，搜尋時用來剪枝。
    """
    return face % 3
