"""視角（frame）：整顆轉動 x/y/z 的換算。

核心永遠以「中心塊」為準：U 面就是白色中心那一面，不管方塊被怎麼拿。
使用者做了 `y` 之後，他口中的 `F` 其實是轉原本的 R 面。frame 就是記錄這個對應：

    frame[原本的面] = 使用者現在對它的稱呼

整個 notation 層只做序列轉換，不碰 CubieCube。
"""

from collections import deque
from collections.abc import Iterable

from cube_solver.core.moves import Move
from cube_solver.notation import standard

Frame = tuple[int, int, int, int, int, int]
"""長度 6：index 為原本的面（URFDLB），值為使用者現在的稱呼。"""

IDENTITY: Frame = (0, 1, 2, 3, 4, 5)

_U, _R, _F, _D, _L, _B = range(6)
# 轉一次（順時針 90°）時，每個「位置」上的面會搬到哪個位置
# x 跟 R 同方向：F→U、U→B、B→D、D→F
# y 跟 U 同方向：F→L、L→B、B→R、R→F
# z 跟 F 同方向：U→R、R→D、D→L、L→U
_ROTATION_STEP: dict[str, dict[int, int]] = {
    "x": {_F: _U, _U: _B, _B: _D, _D: _F, _R: _R, _L: _L},
    "y": {_F: _L, _L: _B, _B: _R, _R: _F, _U: _U, _D: _D},
    "z": {_U: _R, _R: _D, _D: _L, _L: _U, _F: _F, _B: _B},
}
ROTATION_TOKENS: tuple[str, ...] = tuple(a + s for a in "xyz" for s in ("", "2", "'"))


def rotate(frame: Frame, token: str) -> Frame:
    """對 frame 套用一個整顆轉動 token（例如 `y'`）。"""
    axis, power = standard.parse_rotation(token)
    step = _ROTATION_STEP[axis]
    result = list(frame)
    for _ in range(power):
        result = [step[p] for p in result]
    return tuple(result)  # type: ignore[return-value]


def strip_rotations(tokens: Iterable[str]) -> tuple[list[Move], Frame]:
    """把含 x/y/z 的標準 token 換算成只有面轉的序列。

    Returns:
        (以中心塊為準的面轉, 打亂結束時的 frame)；之後的解法要用這個 frame 換回使用者的稱呼。
    """
    frame = IDENTITY
    moves: list[Move] = []
    for token in tokens:
        if standard.is_rotation(token):
            frame = rotate(frame, token)
            continue
        move = standard.parse_token(token)
        # 使用者說的面 → 實際是哪個中心
        actual = frame.index(move.face)
        moves.append(Move.from_face_power(actual, move.power))
    return moves, frame


def relabel(moves: Iterable[Move], frame: Frame) -> list[str]:
    """以中心塊為準的面轉 → 使用者在這個 frame 下的稱呼（不插入整顆轉動）。"""
    return [str(Move.from_face_power(frame[m.face], m.power)) for m in moves]


def _all_frames() -> dict[Frame, list[str]]:
    """BFS 列出 24 種視角，以及從 IDENTITY 到它最少要幾個整顆轉動 token。"""
    paths: dict[Frame, list[str]] = {IDENTITY: []}
    queue = deque([IDENTITY])
    while queue:
        f = queue.popleft()
        for token in ROTATION_TOKENS:
            g = rotate(f, token)
            if g not in paths:
                paths[g] = paths[f] + [token]
                queue.append(g)
    return paths


FRAMES: tuple[Frame, ...] = tuple(_all_frames())
"""全部 24 種視角。"""


def _transition_table() -> dict[tuple[Frame, Frame], list[str]]:
    """任兩個視角之間，最少的整顆轉動 token 序列。"""
    table: dict[tuple[Frame, Frame], list[str]] = {}
    for start in FRAMES:
        paths: dict[Frame, list[str]] = {start: []}
        queue = deque([start])
        while queue:
            f = queue.popleft()
            for token in ROTATION_TOKENS:
                g = rotate(f, token)
                if g not in paths:
                    paths[g] = paths[f] + [token]
                    queue.append(g)
        for end, path in paths.items():
            table[(start, end)] = path
    return table


TRANSITIONS = _transition_table()


def with_rotations(
    moves: list[Move], allowed: Iterable[Move], start: Frame = IDENTITY
) -> list[str]:
    """用動態規劃插入最少的整顆轉動，讓每一步都是允許的面轉。

    狀態是 24 種視角，成本是整顆轉動 token 數。每一步 i 可以先轉到任何視角 g，
    條件是在 g 之下這一步的稱呼（`g[面]` + 角度）在允許集合裡。

    Args:
        moves: 以中心塊為準的面轉。
        allowed: 允許的轉法（使用者的稱呼）。
        start: 起始視角（打亂結束時的視角）。

    Returns:
        標準 token 串列（面轉以使用者稱呼表示，中間穿插 x/y/z）。

    Raises:
        ValueError: 某一步在任何視角下都不被允許（允許集合中沒有那個角度）。
    """
    allowed_pairs = {(m.face, m.power) for m in allowed}
    inf = float("inf")
    # cost[g] = 走到目前這一步、且目前視角為 g 的最少整顆轉動數；back 記錄怎麼來的
    cost: dict[Frame, float] = {f: (0 if f == start else inf) for f in FRAMES}
    back: list[dict[Frame, Frame]] = []
    for m in moves:
        new_cost: dict[Frame, float] = {}
        choice: dict[Frame, Frame] = {}
        for g in FRAMES:
            if (g[m.face], m.power) not in allowed_pairs:
                new_cost[g] = inf
                continue
            best_prev, best = start, inf
            for f in FRAMES:
                if cost[f] == inf:
                    continue
                c = cost[f] + len(TRANSITIONS[(f, g)])
                if c < best:
                    best_prev, best = f, c
            new_cost[g], choice[g] = best, best_prev
        if all(c == inf for c in new_cost.values()):
            raise ValueError(f"{m} 在任何視角下都不被允許")
        cost = new_cost
        back.append(choice)

    # 回溯：從最後一步成本最小的視角往回找
    if not moves:
        return []
    frames: list[Frame] = [min(cost, key=lambda f: cost[f])]
    for choice in reversed(back[1:]):
        frames.append(choice[frames[-1]])
    frames.reverse()

    tokens: list[str] = []
    current = start
    for m, g in zip(moves, frames, strict=True):
        tokens += TRANSITIONS[(current, g)]
        tokens.append(str(Move.from_face_power(g[m.face], m.power)))
        current = g
    return tokens


def count_rotations(tokens: Iterable[str]) -> int:
    """整顆轉動 token 的數量。"""
    return sum(1 for t in tokens if standard.is_rotation(t))
