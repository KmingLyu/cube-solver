"""自訂轉法代號：讀取 `presets/*.yaml`，在自訂代號與標準記號之間轉換。

preset 格式：

```yaml
name: mine
aliases:
  A: "R"             # 一對一
  Sx: "R U R' U'"    # 一對多
```

- `expand`：輸入 → 標準記號。代號優先於標準記號（所以可以重新定義任何 token）。
- `collapse`：標準記號 → 自訂代號，用最長匹配；收不掉的保留標準記號。
  對應到本版不支援的轉法（寬層轉、M/E/S）的代號不用於輸出。
- `translate`：一段打亂從一種記號換成另一種（介面切換「轉動記號」時用）。
- `expand_text`：打亂文字 → 標準 token 的唯一入口，支援括號群組與次方（見 grouping.py）。
"""

from dataclasses import dataclass
from pathlib import Path

import yaml

from cube_solver.errors import InvalidInputError, UnsupportedMoveError
from cube_solver.notation import grouping, standard

PRESET_DIR = Path(__file__).resolve().parent / "presets"
STANDARD = "standard"


@dataclass(frozen=True)
class Notation:
    """一份自訂代號對照表。

    Attributes:
        name: preset 名稱。
        aliases: 代號 → 標準 token 串列（已整理成標準寫法；不支援的 token 原樣保留）。
    """

    name: str
    aliases: dict[str, tuple[str, ...]]

    def supported(self, alias: str) -> bool:
        """這個代號的展開是否全部是本版支援的轉法。"""
        return not any(standard.is_unsupported(t) for t in self.aliases[alias])


def list_notations() -> list[str]:
    """所有自訂代號 preset 的名稱。"""
    return sorted(p.stem for p in PRESET_DIR.glob("*.yaml"))


def _normalize(token: str) -> str:
    """標準 token 整理成固定寫法；不支援的轉法原樣保留（輸入時才報錯）。"""
    if standard.is_unsupported(token):
        return token
    return standard.normalize_token(token)


def load(name: str) -> Notation:
    """讀取對照表；每次求解都重新讀檔，修改後不需重啟。"""
    if name not in list_notations():
        raise InvalidInputError(
            f"沒有這個記號：{name}（可用：standard、{'、'.join(list_notations())}）"
        )
    with (PRESET_DIR / f"{name}.yaml").open(encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    raw = data.get("aliases") or {}
    if not isinstance(raw, dict):
        raise InvalidInputError(f"記號 {name}：aliases 必須是對照表")
    aliases: dict[str, tuple[str, ...]] = {}
    for alias, seq in raw.items():
        try:
            # 定義也可以用括號群組；定義裡只能寫標準記號，不能引用其他代號
            tokens = grouping.expand(grouping.parse(str(seq)), lambda t: [_normalize(t)])
        except InvalidInputError as e:
            raise InvalidInputError(f"記號 {name}：代號 {alias} 的定義有誤（{e}）") from e
        if not tokens:
            raise InvalidInputError(f"記號 {name}：代號 {alias} 沒有對應的轉法")
        aliases[str(alias)] = tuple(tokens)
    return Notation(name=str(data.get("name", name)), aliases=aliases)


def expand(tokens: list[str], notation: Notation | None) -> list[str]:
    """輸入 token（可含自訂代號）→ 標準 token（面轉與 x/y/z）。

    Raises:
        UnsupportedMoveError: 代號或 token 是本版不支援的轉法。
        UnknownTokenError: 未定義的代號。
    """
    result: list[str] = []
    for token in tokens:
        if notation is not None and token in notation.aliases:
            if not notation.supported(token):
                raise UnsupportedMoveError(
                    f"代號 {token} 對應到本版不支援的轉法（{' '.join(notation.aliases[token])}）",
                    token,
                )
            result += notation.aliases[token]
        else:
            result.append(standard.normalize_token(token))
    return result


def expand_text(text: str, notation: Notation | None) -> list[str]:
    """打亂文字（可含自訂代號、x/y/z 與括號群組）→ 標準 token。

    Raises:
        GroupSyntaxError: 括號群組寫法錯誤。
        UnsupportedMoveError: 代號或 token 是本版不支援的轉法。
        UnknownTokenError: 未定義的代號。
    """
    return grouping.expand(grouping.parse(text), lambda token: expand([token], notation))


def collapse(tokens: list[str], notation: Notation | None) -> list[str]:
    """標準 token → 自訂代號（最長匹配）。

    每個位置都試所有代號，選展開最長的那個；一樣長時依代號名稱排序，結果才穩定。
    """
    if notation is None:
        return list(tokens)
    candidates = sorted(
        ((alias, seq) for alias, seq in notation.aliases.items() if notation.supported(alias)),
        key=lambda item: (-len(item[1]), item[0]),
    )
    result: list[str] = []
    i = 0
    while i < len(tokens):
        for alias, seq in candidates:
            if tuple(tokens[i : i + len(seq)]) == seq:
                result.append(alias)
                i += len(seq)
                break
        else:
            result.append(tokens[i])
            i += 1
    return result


class NotationConflictError(InvalidInputError):
    """轉換後無法還原原本的轉法（自訂代號與標準記號同名而產生歧義）。"""


def translate(text: str, source: Notation | None, target: Notation | None) -> str:
    """把一段打亂從 `source` 記號換成 `target` 記號（`None` 代表標準記號）。

    做法：先用 `source` 展開成標準記號，再用 `target` 做最長匹配。
    括號群組與次方原樣保留，只轉換括號內的代號；最長匹配不跨越括號，否則就得改寫群組結構。
    最後再用 `target` 展開一次驗證：如果代號跟標準記號同名（例如把 `R` 定義成 `U`），
    轉出來的文字會被讀成別的轉法；這時寧可報錯，也不能偷偷改變方塊狀態。

    Raises:
        UnknownTokenError: 有未定義的代號。
        UnsupportedMoveError: 有本版不支援的轉法。
        GroupSyntaxError: 括號群組寫法錯誤。
        NotationConflictError: 轉換結果無法還原原本的轉法。
    """

    def convert(seq: grouping.Sequence) -> list[str]:
        parts: list[str] = []
        run: list[str] = []  # 同一層連續的葉子（已展開成標準記號），遇到群組或結尾時一起收合
        for node in seq:
            if isinstance(node, grouping.Leaf):
                run += expand([node.token], source)
                continue
            parts += collapse(run, target)
            run = []
            parts.append("(" + " ".join(convert(node.body)) + ")" + node.suffix)
        return parts + collapse(run, target)

    result = " ".join(convert(grouping.parse(text)))
    if expand_text(result, target) != expand_text(text, source):
        name = target.name if target is not None else STANDARD
        raise NotationConflictError(
            f"記號 {name} 的代號與標準記號衝突，無法完整表示這段打亂，請調整代號名稱"
        )
    return result
