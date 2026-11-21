"""讀取顏色配置 preset：`presets/*.yaml`。

格式：

```yaml
name: 白底綠前        # 顯示名稱
faces:              # 每個方向的顏色（中文或英文皆可）
  U: 黃
  D: 白
  F: 綠
  B: 藍
  R: 橘
  L: 紅
```

- 6 個面都要設定，顏色不能重複；不檢查是否是實體存在的配色（鏡像也接受，只影響顯示）。
- 「標準」配置（白上綠前）內建在程式裡，不是檔案：選它就是沿用解法 preset 的 `hold`。
- 每次讀取都重新讀檔，修改 YAML 後不需重新啟動。
"""

from dataclasses import dataclass
from pathlib import Path

import yaml

from cube_solver.core.moves import FACES
from cube_solver.errors import InvalidInputError

PRESET_DIR = Path(__file__).resolve().parent / "presets"
STANDARD_ID = "standard"

COLOR_NAMES: dict[str, str] = {
    "white": "白",
    "yellow": "黃",
    "red": "紅",
    "orange": "橘",
    "green": "綠",
    "blue": "藍",
}
"""可用的顏色：內部名稱 → 中文名稱（錯誤訊息用）。"""

RGBA: dict[str, tuple[float, float, float, float]] = {
    "white": (0.97, 0.97, 0.97, 1.0),
    "yellow": (1.00, 0.84, 0.00, 1.0),
    "red": (0.80, 0.08, 0.12, 1.0),
    "orange": (1.00, 0.50, 0.05, 1.0),
    "green": (0.05, 0.62, 0.28, 1.0),
    "blue": (0.05, 0.32, 0.80, 1.0),
}
"""繪圖用的顏色。"""

# 使用者可以寫的名稱：中文（白、白色）、英文（不分大小寫）
_ALIASES: dict[str, str] = {}
for _key, _zh in COLOR_NAMES.items():
    _ALIASES[_key] = _key
    _ALIASES[_zh] = _key
    _ALIASES[_zh + "色"] = _key


@dataclass(frozen=True)
class ColorScheme:
    """一份顏色配置。

    Attributes:
        id: preset 檔名（標準配置為 `standard`）。
        name: 顯示名稱。
        faces: 面代號（U R F D L B）→ 顏色名稱（white、yellow…）。
    """

    id: str
    name: str
    faces: dict[str, str]


STANDARD = ColorScheme(
    id=STANDARD_ID,
    name="標準",
    faces={"U": "white", "R": "red", "F": "green", "D": "yellow", "L": "orange", "B": "blue"},
)
"""西方配色、白上綠前：目前的預設，選它時解法照常套用 `hold`。"""


def list_schemes() -> list[str]:
    """所有顏色配置 preset 的 id（檔名），不含標準配置。"""
    return sorted(p.stem for p in PRESET_DIR.glob("*.yaml"))


def _color(value: object, face: str, scheme_id: str) -> str:
    text = str(value).strip()
    key = _ALIASES.get(text) or _ALIASES.get(text.lower())
    if key is None:
        choices = "、".join(COLOR_NAMES.values())
        raise InvalidInputError(
            f"顏色配置 {scheme_id}：{face} 面的顏色「{text}」不認得（可用：{choices}）"
        )
    return key


def load(scheme_id: str) -> ColorScheme:
    """讀取並檢查一份配置；每次都重新讀檔。

    Raises:
        InvalidInputError: 找不到配置，或內容不合法（缺面、多出不認得的面、顏色不認得或重複）。
    """
    if scheme_id not in list_schemes():
        raise InvalidInputError(f"沒有這個顏色配置：{scheme_id}")
    with (PRESET_DIR / f"{scheme_id}.yaml").open(encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    raw = data.get("faces")
    if not isinstance(raw, dict):
        raise InvalidInputError(f"顏色配置 {scheme_id}：faces 必須是「面代號: 顏色」的對照表")
    raw = {str(k).strip(): v for k, v in raw.items()}
    unknown = sorted(set(raw) - set(FACES))
    if unknown:
        raise InvalidInputError(
            f"顏色配置 {scheme_id}：不認得的面 {'、'.join(unknown)}（只能是 U R F D L B）"
        )
    missing = [face for face in FACES if face not in raw]
    if missing:
        raise InvalidInputError(f"顏色配置 {scheme_id}：缺少 {'、'.join(missing)} 面的顏色")
    faces = {face: _color(raw[face], face, scheme_id) for face in FACES}
    # 6 個面顏色互不相同，畫面上才分得出來
    seen: dict[str, str] = {}
    for face, color in faces.items():
        if color in seen:
            raise InvalidInputError(
                f"顏色配置 {scheme_id}：{seen[color]} 面與 {face} 面都是{COLOR_NAMES[color]}色"
            )
        seen[color] = face
    return ColorScheme(id=scheme_id, name=str(data.get("name", scheme_id)), faces=faces)


def get(scheme_id: str) -> ColorScheme:
    """以 id 取得配置；`standard` 為內建的標準配置。"""
    return STANDARD if scheme_id == STANDARD_ID else load(scheme_id)
