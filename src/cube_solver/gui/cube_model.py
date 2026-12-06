"""3D 顯示用的方塊模型：26 顆小方塊的位置與 54 張貼紙。

為什麼不直接用核心的 `CubieCube`？
- 核心只認 18 種面轉，沒有「整顆轉動（x/y/z）」與「視角」；播放時卻要顯示它們
  （例如解法開頭的 `z2`，或打亂中的 `x`）。
- 動畫需要知道「哪幾顆小方塊、繞哪個軸、轉幾度」，貼紙模型可以直接回答。

座標慣例（右手座標系）：x 指向 R 面、y 指向 U 面、z 指向 F 面，每顆小方塊的座標是 -1/0/1。
每張貼紙用「所在小方塊的座標 ＋ 朝外的法向量」來辨識，顏色以面名（U R F D L B）表示。

轉動就是對整數向量做 90° 旋轉：
從面的外側看順時針轉，等於繞「朝外法向量」轉 -90°（右手定則：正角度是逆時針）。
"""

from dataclasses import dataclass

from cube_solver.core.facelet import normalize_colors
from cube_solver.core.moves import FACES

Vec = tuple[int, int, int]
Sticker = tuple[Vec, Vec]
"""(小方塊座標, 法向量)。"""

SOLVED = "".join(face * 9 for face in FACES)

# 各面的法向量：x→R、y→U、z→F
_NORMALS: dict[str, Vec] = {
    "U": (0, 1, 0),
    "R": (1, 0, 0),
    "F": (0, 0, 1),
    "D": (0, -1, 0),
    "L": (-1, 0, 0),
    "B": (0, 0, -1),
}


def _facelet_position(face: str, row: int, col: int) -> Vec:
    """facelet 字串中某面第 row 列、第 col 行的貼紙，在哪一顆小方塊上。

    字串的排列見 `core/facelet.py`：每面「從外側看、由左上到右下」。
    例如 U 面從上往下看時，B 在上方、F 在下方；B 面從後面看時，R 在左、L 在右。
    """
    r, c = row - 1, col - 1  # 轉成 -1/0/1
    match face:
        case "U":
            return (c, 1, r)
        case "R":
            return (1, -r, -c)
        case "F":
            return (c, -r, 1)
        case "D":
            return (c, -1, -r)
        case "L":
            return (-1, -r, c)
        case "B":
            return (-c, -r, -1)
    raise ValueError(face)


FACELET_STICKERS: tuple[Sticker, ...] = tuple(
    (_facelet_position(face, i // 3, i % 3), _NORMALS[face]) for face in FACES for i in range(9)
)
"""facelet 字串第 i 個字元對應的貼紙。"""


def _rotate(v: Vec, axis: int, quarters: int) -> Vec:
    """把整數向量繞座標軸轉 quarters 個 90°（正值為逆時針，右手定則）。"""
    x, y, z = v
    for _ in range(quarters % 4):
        if axis == 0:  # 繞 x：y → z
            x, y, z = x, -z, y
        elif axis == 1:  # 繞 y：z → x
            x, y, z = z, y, -x
        else:  # 繞 z：x → y
            x, y, z = -y, x, z
    return (x, y, z)


@dataclass(frozen=True)
class Turn:
    """一次轉動在空間中的樣子，動畫與模型都用它。

    Attributes:
        axis: 0 = x、1 = y、2 = z。
        layers: 受影響的層（該軸上的座標值）；整顆轉動為 {-1, 0, 1}。
        quarters: 轉幾個 90°，正值為繞正軸逆時針；180° 為 2。
    """

    axis: int
    layers: frozenset[int]
    quarters: int


# 面轉：(軸, 層, 順時針時的方向)。順時針 = 繞朝外法向量 -90°，
# 所以法向量指向正軸的面（U R F）為 -1，指向負軸的面（D L B）為 +1。
_FACE_TURNS: dict[str, tuple[int, int, int]] = {
    "U": (1, 1, -1),
    "D": (1, -1, 1),
    "R": (0, 1, -1),
    "L": (0, -1, 1),
    "F": (2, 1, -1),
    "B": (2, -1, 1),
}
# 整顆轉動：x 跟 R 同方向、y 跟 U、z 跟 F
_ROTATION_TURNS: dict[str, tuple[int, int]] = {"x": (0, -1), "y": (1, -1), "z": (2, -1)}
_ALL_LAYERS = frozenset({-1, 0, 1})

TOKENS: tuple[str, ...] = tuple(
    base + suffix for base in [*_FACE_TURNS, *_ROTATION_TURNS] for suffix in ("", "2", "'")
)
"""模型支援的 27 種轉動：18 種面轉與 9 種整顆轉動。"""


def turn_for(token: str) -> Turn:
    """標準記號 token → 空間中的轉動。"""
    base, suffix = token[0], token[1:]
    times = {"": 1, "2": 2, "'": -1}.get(suffix)
    if times is None:
        raise ValueError(f"不支援的轉動：{token}")
    if base in _FACE_TURNS:
        axis, layer, direction = _FACE_TURNS[base]
        layers = frozenset({layer})
    elif base in _ROTATION_TURNS:
        axis, direction = _ROTATION_TURNS[base]
        layers = _ALL_LAYERS
    else:
        raise ValueError(f"不支援的轉動：{token}")
    # 180° 不分方向，固定記為 +2，動畫一律往同一邊轉
    quarters = 2 if times == 2 else direction * times
    return Turn(axis, layers, quarters)


def inverse_token(token: str) -> str:
    """反向的轉動：R ↔ R'，R2 不變。"""
    if token.endswith("2"):
        return token
    if token.endswith("'"):
        return token[:-1]
    return token + "'"


class CubeModel:
    """54 張貼紙的狀態；可套用面轉與整顆轉動。"""

    def __init__(self, facelets: str = SOLVED) -> None:
        """由 facelet 字串建立（預設為復原狀態）；顏色可用任意 6 個字元。"""
        text = normalize_colors(facelets)
        self._stickers: dict[Sticker, str] = dict(zip(FACELET_STICKERS, text, strict=True))

    @classmethod
    def partial(cls, facelets: str) -> "CubeModel":
        """建立可能含未填格子（`.`）的狀態，只用於顏色編輯的預覽。

        不做顏色數量檢查（編輯到一半本來就不合法）；求解前一定會另外檢查。
        """
        model = cls.__new__(cls)
        model._stickers = dict(zip(FACELET_STICKERS, facelets, strict=True))
        return model

    def copy(self) -> "CubeModel":
        """複製一份，互不影響。"""
        other = CubeModel.__new__(CubeModel)
        other._stickers = dict(self._stickers)
        return other

    def apply(self, token: str) -> None:
        """套用一個轉動（標準記號，含 x/y/z）。"""
        turn = turn_for(token)
        moved: dict[Sticker, str] = {}
        for (pos, normal), color in self._stickers.items():
            if pos[turn.axis] in turn.layers:
                pos = _rotate(pos, turn.axis, turn.quarters)
                normal = _rotate(normal, turn.axis, turn.quarters)
            moved[(pos, normal)] = color
        self._stickers = moved

    def apply_all(self, tokens: list[str]) -> None:
        """依序套用多個轉動。"""
        for token in tokens:
            self.apply(token)

    def facelets(self) -> str:
        """目前「各位置看到的顏色」，依 facelet 字串順序。"""
        return "".join(self._stickers[s] for s in FACELET_STICKERS)

    def is_solved(self) -> bool:
        """每一面都是同一種顏色（整顆轉動後也算復原）。"""
        text = self.facelets()
        return all(len(set(text[i * 9 : i * 9 + 9])) == 1 for i in range(6))

    def cubies(self) -> dict[Vec, dict[Vec, str]]:
        """給繪圖用：小方塊座標 → {法向量: 顏色}，只含朝外的貼紙。"""
        result: dict[Vec, dict[Vec, str]] = {}
        for (pos, normal), color in self._stickers.items():
            result.setdefault(pos, {})[normal] = color
        return result
