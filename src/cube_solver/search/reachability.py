"""可解性：判斷狀態是否在「限定轉法生成的群」裡（sympy Schreier-Sims）。

例如只允許 `<R,U>` 時，許多狀態（像是只交換兩個 F 層邊塊）永遠轉不出來。
把每個轉法看成 48 張非中心貼紙的排列，所有允許的轉法生成一個排列群；
狀態可解 ⇔ 狀態對應的排列屬於這個群。Schreier-Sims 演算法能在不列舉群元素的情況下判斷，
即使群有上億個元素也只要不到一秒。
"""

from functools import lru_cache

from sympy.combinatorics import Permutation, PermutationGroup

from cube_solver.core.cubie import MOVE_CUBES, CubieCube
from cube_solver.core.facelet import CENTER_INDICES, CORNER_FACELETS, EDGE_FACELETS
from cube_solver.core.moves import Move

# 54 張貼紙去掉 6 個中心，重新編號成 0..47
_NON_CENTER = [i for i in range(54) if i not in CENTER_INDICES]
_INDEX = {f: i for i, f in enumerate(_NON_CENTER)}


def sticker_permutation(cube: CubieCube) -> Permutation:
    """CubieCube → 48 張貼紙的排列：`perm[i]` = 現在位於 i 的貼紙原本在哪裡。"""
    perm = [0] * 48
    for pos in range(8):
        piece, ori = cube.cp[pos], cube.co[pos]
        for k in range(3):
            here = CORNER_FACELETS[pos][(k + ori) % 3]
            home = CORNER_FACELETS[piece][k]
            perm[_INDEX[here]] = _INDEX[home]
    for pos in range(12):
        piece, ori = cube.ep[pos], cube.eo[pos]
        for k in range(2):
            here = EDGE_FACELETS[pos][(k + ori) % 2]
            home = EDGE_FACELETS[piece][k]
            perm[_INDEX[here]] = _INDEX[home]
    return Permutation(perm)


@lru_cache(maxsize=64)
def _group(moves: frozenset[Move]) -> PermutationGroup:
    gens = [sticker_permutation(MOVE_CUBES[m]) for m in sorted(moves)]
    group = PermutationGroup(gens)
    group.schreier_sims()  # 先建好 base 與 strong generators，之後的 contains 很快
    return group


def is_reachable(cube: CubieCube, moves: frozenset[Move]) -> bool:
    """狀態能否只用 moves 中的轉法復原。"""
    if not moves:
        return cube.is_solved()
    return _group(moves).contains(sticker_permutation(cube))


def group_order(moves: frozenset[Move]) -> int:
    """限定轉法生成的群大小（可達狀態數），用於錯誤訊息。"""
    return int(_group(moves).order())
