"""Facelet 表示法：54 張貼紙的字串 ↔ CubieCube。

字串依 U R F D L B 六個面排列，每面 9 格，由左上到右下：

```text
             U1 U2 U3
             U4 U5 U6
             U7 U8 U9
 L1 L2 L3  F1 F2 F3  R1 R2 R3  B1 B2 B3
 ...
             D1 D2 D3
             ...
```

字串中的字元代表顏色。可以直接用面名（`UUUUUUUUURRR…`），也可以用任意 6 個字元，
程式以 6 個中心格的字元判斷哪個顏色屬於哪一面。
"""

from collections import Counter

from cube_solver.core.cubie import N_CORNERS, N_EDGES, CubieCube
from cube_solver.core.moves import FACES
from cube_solver.errors import ColorCountError, InvalidPieceError

# 每個角塊位置的 3 張貼紙，第一張一定在 U 或 D 面，另兩張依順時針順序
CORNER_FACELETS: tuple[tuple[int, int, int], ...] = (
    (8, 9, 20),  # URF：U9 R1 F3
    (6, 18, 38),  # UFL：U7 F1 L3
    (0, 36, 47),  # ULB：U1 L1 B3
    (2, 45, 11),  # UBR：U3 B1 R3
    (29, 26, 15),  # DFR：D3 F9 R7
    (27, 44, 24),  # DLF：D1 L9 F7
    (33, 53, 42),  # DBL：D7 B9 L7
    (35, 17, 51),  # DRB：D9 R9 B7
)
# 每個邊塊位置的 2 張貼紙
EDGE_FACELETS: tuple[tuple[int, int], ...] = (
    (5, 10),  # UR
    (7, 19),  # UF
    (3, 37),  # UL
    (1, 46),  # UB
    (32, 16),  # DR
    (28, 25),  # DF
    (30, 43),  # DL
    (34, 52),  # DB
    (23, 12),  # FR
    (21, 41),  # FL
    (50, 39),  # BL
    (48, 14),  # BR
)
# 每顆塊本身的顏色（以面名表示），順序對應上面的貼紙順序
CORNER_COLORS: tuple[str, ...] = ("URF", "UFL", "ULB", "UBR", "DFR", "DLF", "DBL", "DRB")
EDGE_COLORS: tuple[str, ...] = (
    "UR", "UF", "UL", "UB", "DR", "DF", "DL", "DB", "FR", "FL", "BL", "BR",
)  # fmt: skip

CENTER_INDICES: tuple[int, ...] = (4, 13, 22, 31, 40, 49)
SOLVED_FACELETS: str = "".join(face * 9 for face in FACES)


def normalize_colors(facelets: str) -> str:
    """把任意 6 種顏色字元換成面名（U R F D L B），並檢查數量。"""
    text = "".join(facelets.split())
    if len(text) != 54:
        raise ColorCountError(f"facelet 字串需要 54 個字元，收到 {len(text)} 個")
    centers = [text[i] for i in CENTER_INDICES]
    if len(set(centers)) != 6:
        raise ColorCountError("6 個中心格的顏色必須互不相同")
    color_to_face = {color: face for color, face in zip(centers, FACES, strict=True)}
    unknown = set(text) - set(color_to_face)
    if unknown:
        raise ColorCountError(f"出現中心格以外的顏色：{''.join(sorted(unknown))}")
    counts = Counter(text)
    wrong = {c: n for c, n in counts.items() if n != 9}
    if wrong:
        detail = "、".join(f"{c} 有 {n} 個" for c, n in sorted(wrong.items()))
        raise ColorCountError(f"每種顏色必須剛好 9 個：{detail}")
    return "".join(color_to_face[c] for c in text)


def to_cubie(facelets: str) -> CubieCube:
    """facelet 字串 → CubieCube，並做完整的合法性檢查。"""
    f = normalize_colors(facelets)
    cube = CubieCube(cp=[-1] * N_CORNERS, co=[0] * N_CORNERS, ep=[-1] * N_EDGES, eo=[0] * N_EDGES)

    for pos, stickers in enumerate(CORNER_FACELETS):
        # 方向 = U/D 色的貼紙落在第幾張（0 表示 U/D 色朝上下）
        ori = next((k for k in range(3) if f[stickers[k]] in "UD"), None)
        if ori is None:
            raise InvalidPieceError(f"角塊位置 {CORNER_COLORS[pos]} 沒有 U 或 D 色，顏色組合不存在")
        # 從 U/D 色開始順時針讀，就是這顆角塊的顏色名
        colors = "".join(f[stickers[(ori + k) % 3]] for k in range(3))
        if colors not in CORNER_COLORS:
            raise InvalidPieceError(f"角塊位置 {CORNER_COLORS[pos]} 的顏色 {colors} 不存在")
        cube.cp[pos] = CORNER_COLORS.index(colors)
        cube.co[pos] = ori

    for pos, (a, b) in enumerate(EDGE_FACELETS):
        pair = f[a] + f[b]
        if pair in EDGE_COLORS:
            cube.ep[pos], cube.eo[pos] = EDGE_COLORS.index(pair), 0
        elif pair[::-1] in EDGE_COLORS:
            cube.ep[pos], cube.eo[pos] = EDGE_COLORS.index(pair[::-1]), 1
        else:
            raise InvalidPieceError(f"邊塊位置 {EDGE_COLORS[pos]} 的顏色 {pair} 不存在")

    dup_c = [CORNER_COLORS[c] for c, n in Counter(cube.cp).items() if n > 1]
    dup_e = [EDGE_COLORS[e] for e, n in Counter(cube.ep).items() if n > 1]
    if dup_c or dup_e:
        raise InvalidPieceError(f"同一顆塊出現兩次：{'、'.join(dup_c + dup_e)}")

    cube.validate()
    return cube


def from_cubie(cube: CubieCube) -> str:
    """CubieCube → facelet 字串（以面名當顏色）。"""
    f = [""] * 54
    for i, face in enumerate(FACES):
        f[CENTER_INDICES[i]] = face
    for pos in range(N_CORNERS):
        piece, ori = cube.cp[pos], cube.co[pos]
        for k in range(3):
            # 角塊方向 ori 表示它的第 0 張貼紙轉到了位置上的第 ori 張
            f[CORNER_FACELETS[pos][(k + ori) % 3]] = CORNER_COLORS[piece][k]
    for pos in range(N_EDGES):
        piece, ori = cube.ep[pos], cube.eo[pos]
        for k in range(2):
            f[EDGE_FACELETS[pos][(k + ori) % 2]] = EDGE_COLORS[piece][k]
    return "".join(f)
