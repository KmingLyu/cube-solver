"""括號群組與次方：`(R U)2`、`(R U)-1`、`(R U R' U')'`。

語法（規則全文見 docs/move-grouping.md）：

- `( … )` 圈出一段序列，可以巢狀；括號本身也是 token 的分界（`R(U)` 與 `R (U)` 相同）
- 後綴緊接在 `)` 之後，省略時做一次。n 的範圍是 1..99。
- `n` 重複 n 次，`-n` 倒序取逆後重複 n 次。
- `'` 保持順序並逐步反向，`n'` 將逐步反向的結果重複 n 次。

這個模組處理群組語法與展開，不認得自訂代號：葉子怎麼展開由呼叫端傳入 `expand_leaf`
（見 `mapping.expand_text`），所以不會和 mapping 互相 import。
展開只改寫符號，不看方塊狀態，`(R)4` 就是四個 `R`。
"""

import re
from collections.abc import Callable
from dataclasses import dataclass

from cube_solver.errors import GroupSyntaxError
from cube_solver.notation import standard

MAX_POWER = 99
"""次方絕對值的上限；實際公式很少超過個位數。"""

MAX_LENGTH = 10_000
"""群組展開後的總長上限，避免 `((R U)99)99` 這種寫法吃光記憶體。"""

# `n`、`n'`、`-n`、`'`
_POWER_RE = re.compile(r"\d+'?|-\d+|'")
# 一段不含空白的文字裡，把括號切成獨立的片段
_PIECE_RE = re.compile(r"[()]|[^()]+")


@dataclass(frozen=True)
class Leaf:
    """一個原始 token（面轉、x/y/z 或自訂代號），還沒展開。"""

    token: str


@dataclass(frozen=True)
class Group:
    """括號群組。

    Attributes:
        body: 括號內的節點。
        power: 次方（正數重複、負數取逆再重複），不會是 0。
        suffix: 原本寫的次方文字（沒寫時為空字串），轉換記號時原樣寫回。
    """

    body: tuple["Node", ...]
    power: int
    suffix: str

    @property
    def flip_directions(self) -> bool:
        """是否只反轉每一步的方向，保留原順序。"""
        return self.suffix.endswith("'")


Node = Leaf | Group
Sequence = tuple[Node, ...]


def _parse_power(suffix: str) -> int:
    """撇號只影響方向，省略數字時做一次。"""
    if not suffix:
        return 1
    if not _POWER_RE.fullmatch(suffix):
        raise GroupSyntaxError(f"次方格式不對：{suffix}（可用 2、-1、' 或 2'）", suffix)
    power = int(suffix.removesuffix("'") or "1")
    if power == 0:
        raise GroupSyntaxError("次方不能是 0", suffix)
    if abs(power) > MAX_POWER:
        raise GroupSyntaxError(f"次方的絕對值不能超過 {MAX_POWER}：{suffix}", suffix)
    return power


def _lex(text: str) -> list[tuple[str, str]]:
    """文字 → (種類, 內容) 串列；種類為 `(`、`)`（內容是次方文字）或 `token`。"""
    items: list[tuple[str, str]] = []
    for chunk in text.split():
        pieces = _PIECE_RE.findall(chunk)
        i = 0
        while i < len(pieces):
            piece = pieces[i]
            if piece == "(":
                items.append(("(", ""))
            elif piece == ")":
                # `)` 後面緊接的非括號文字就是次方（同一段沒有空白）
                suffix = ""
                if i + 1 < len(pieces) and pieces[i + 1] not in "()":
                    suffix = pieces[i + 1]
                    i += 1
                items.append((")", suffix))
            else:
                items.append(("token", piece))
            i += 1
    return items


def parse(text: str) -> Sequence:
    """把打亂文字解析成樹（只檢查語法，不認得代號）。

    Raises:
        GroupSyntaxError: 括號沒配對、空括號或次方不合法。
    """
    # 用堆疊處理巢狀：遇到 `(` 開一層，遇到 `)` 收成一個 Group 放回上一層
    stack: list[list[Node]] = [[]]
    for kind, value in _lex(text):
        if kind == "(":
            stack.append([])
        elif kind == ")":
            if len(stack) == 1:
                raise GroupSyntaxError("多了右括號，沒有對應的左括號", ")")
            body = stack.pop()
            if not body:
                raise GroupSyntaxError("括號裡面沒有轉法", "()")
            stack[-1].append(Group(tuple(body), _parse_power(value), value))
        else:
            stack[-1].append(Leaf(value))
    if len(stack) > 1:
        raise GroupSyntaxError("括號沒有關上", "(")
    return tuple(stack[0])


def has_groups(seq: Sequence) -> bool:
    """樹裡是否有括號群組（介面據此決定要不要顯示展開預覽）。"""
    return any(isinstance(node, Group) for node in seq)


def invert(tokens: list[str]) -> list[str]:
    """標準 token 序列的逆序列。

    和矩陣一樣 (AB)⁻¹ = B⁻¹A⁻¹：先做 A 再做 B，要復原就得先把 B 退掉、再退 A，
    所以順序要倒過來，每一步再各自取反向。
    """
    return [standard.invert_token(t) for t in reversed(tokens)]


def expand(seq: Sequence, expand_leaf: Callable[[str], list[str]]) -> list[str]:
    """走訪樹，展開成標準 token。

    Args:
        seq: `parse` 的結果。
        expand_leaf: 把一個原始 token 展開成標準 token（自訂代號在這裡展開）。
            先展開代號，才能對每一步反向或對整段取逆。

    Raises:
        GroupSyntaxError: 展開後超過 `MAX_LENGTH`（指出造成超出的次方文字）。
        以及 `expand_leaf` 丟出的例外（未定義代號、不支援的轉法）。
    """
    result: list[str] = []
    for node in seq:
        if isinstance(node, Leaf):
            result += expand_leaf(node.token)
            continue
        body = expand(node.body, expand_leaf)
        # 先算長度再展開：超過上限就不必真的產生那麼長的串列
        if len(result) + len(body) * abs(node.power) > MAX_LENGTH:
            raise GroupSyntaxError(
                f"展開後超過 {MAX_LENGTH:,} 步，請減少次方：{node.suffix}", node.suffix
            )
        if node.power < 0:
            body = invert(body)
        elif node.flip_directions:
            body = [standard.invert_token(token) for token in body]
        result += body * abs(node.power)
    return result
