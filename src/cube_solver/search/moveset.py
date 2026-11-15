"""限定轉法：解析 `"<R,U>"` 或白名單 → `MoveSet`。

- `"<R,U>"`：群論的生成元寫法，面名代表該面的所有角度（R、R2、R'）；
  也可以寫 `"<R,U2>"`，帶後綴的只允許那一個轉法。
- `["R", "U2", "F"]` 或 `"R U2 F"`：白名單，只允許列出的轉法。
"""

from collections.abc import Iterable
from dataclasses import dataclass

from cube_solver.core.moves import ALL_MOVES, FACES, Move
from cube_solver.errors import MoveSetError, NotationError
from cube_solver.notation import standard


@dataclass(frozen=True)
class MoveSet:
    """一組允許的面轉。"""

    moves: frozenset[Move]

    @property
    def faces(self) -> frozenset[int]:
        """有出現的面。"""
        return frozenset(m.face for m in self.moves)

    @property
    def powers(self) -> frozenset[int]:
        """有出現的角度（1、2、3）。"""
        return frozenset(m.power for m in self.moves)

    @property
    def is_full(self) -> bool:
        """是否為全部 18 種。"""
        return len(self.moves) == len(ALL_MOVES)

    def sorted(self) -> list[Move]:
        """依編號排序的轉法串列。"""
        return sorted(self.moves)

    def __and__(self, other: "MoveSet") -> "MoveSet":
        return MoveSet(self.moves & other.moves)


FULL = MoveSet(frozenset(ALL_MOVES))


def _face_or_move(token: str, generator: bool) -> list[Move]:
    token = token.strip()
    if generator and token in FACES:
        face = FACES.index(token)
        return [Move(face * 3 + i) for i in range(3)]
    try:
        return [standard.parse_token(token)]
    except NotationError as e:
        raise MoveSetError(f"限定轉法中不認得的轉法：{token}") from e


def parse_moveset(spec: str | Iterable[str] | None) -> MoveSet:
    """解析限定轉法；None 或空字串表示不限定。"""
    if spec is None:
        return FULL
    if isinstance(spec, str):
        text = spec.strip()
        if not text:
            return FULL
        if text.startswith("<") and text.endswith(">"):
            tokens = [t for t in text[1:-1].replace(" ", ",").split(",") if t]
            moves = [m for t in tokens for m in _face_or_move(t, generator=True)]
        else:
            moves = [m for t in text.replace(",", " ").split() for m in _face_or_move(t, False)]
    else:
        moves = [m for t in spec for m in _face_or_move(str(t), generator=False)]
    if not moves:
        raise MoveSetError("限定轉法是空的")
    return MoveSet(frozenset(moves))
