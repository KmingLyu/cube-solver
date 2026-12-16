"""標準記號：字串 ↔ 轉法。

notation 層只做序列轉換，不碰 CubieCube。這裡的 token 有三類：

- 面轉：`U R F D L B` 加上 `''`、`2`、`'`（`2'` 視同 `2`）→ 核心的 Move
- 整顆轉動：`x y z` 加後綴 → 只在 notation 層處理（見 frame.py）
- 本版不支援：寬層轉（`r`、`Rw`…）與中間層（`M E S`）→ UnsupportedMoveError
"""

import re

from cube_solver.core.moves import FACES, Move
from cube_solver.errors import UnknownTokenError, UnsupportedMoveError

ROTATION_AXES = "xyz"

_FACE_RE = re.compile(r"^([URFDLB])(2'?|'|)$")
_ROTATION_RE = re.compile(r"^([xyz])(2'?|'|)$")
_UNSUPPORTED_RE = re.compile(r"^(?:[MES]|[urfdlb]|[URFDLB]w|\d+[URFDLB]w?)(2'?|'|)$")


def _power(suffix: str) -> int:
    return {"": 1, "2": 2, "2'": 2, "'": 3}[suffix]


def tokenize(text: str) -> list[str]:
    """以空白切開；括號只是排版用，直接忽略。"""
    return text.replace("(", " ").replace(")", " ").split()


def is_rotation(token: str) -> bool:
    """是否為整顆轉動（x/y/z）。"""
    return _ROTATION_RE.match(token) is not None


def is_unsupported(token: str) -> bool:
    """是否為本版不支援的轉法（寬層轉、M/E/S）。"""
    return _UNSUPPORTED_RE.match(token) is not None


def parse_rotation(token: str) -> tuple[str, int]:
    """`y'` → (`y`, 3)。"""
    m = _ROTATION_RE.match(token)
    if m is None:
        raise UnknownTokenError(f"不是整顆轉動：{token}", token)
    return m.group(1), _power(m.group(2))


def parse_token(token: str) -> Move:
    """單一面轉 token → Move；不支援或不認得時丟出具名例外。"""
    m = _FACE_RE.match(token)
    if m:
        return Move.from_face_power(FACES.index(m.group(1)), _power(m.group(2)))
    if is_unsupported(token):
        raise UnsupportedMoveError(f"本版不支援這個轉法（寬層轉或 M/E/S）：{token}", token)
    raise UnknownTokenError(f"未定義的代號：{token}", token)


def normalize_token(token: str) -> str:
    """把面轉或整顆轉動整理成標準寫法（例如 `R2'` → `R2`）；其他 token 原樣丟出例外。"""
    if is_rotation(token):
        axis, power = parse_rotation(token)
        return axis + ("", "2", "'")[power - 1]
    return str(parse_token(token))


def invert_token(token: str) -> str:
    """單一面轉或整顆轉動的反向：轉 p 次的反向是轉 4 − p 次（`R`↔`R'`，`R2` 不變）。

    Raises:
        UnsupportedMoveError: 本版不支援的轉法。
        UnknownTokenError: 不認得的 token。
    """
    if is_rotation(token):
        axis, power = parse_rotation(token)
        return axis + ("", "2", "'")[(4 - power) - 1]
    move = parse_token(token)
    return str(Move.from_face_power(move.face, 4 - move.power))


def parse(text: str) -> list[Move]:
    """`"R U' F2"` → `[Move.R, Move.Ui, Move.F2]`；只接受 18 種面轉。"""
    moves = []
    for token in tokenize(text):
        if is_rotation(token):
            raise UnknownTokenError(f"此處只接受面轉，整顆轉動請經由 frame 處理：{token}", token)
        moves.append(parse_token(token))
    return moves


def format(moves: list[Move]) -> str:  # noqa: A001  （spec 指定的名稱）
    """轉法序列 → 以空白分隔的標準記號字串。"""
    return " ".join(str(m) for m in moves)
