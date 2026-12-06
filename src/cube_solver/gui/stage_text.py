"""解法 → 解法面板要顯示的內容（純函式，不依賴 widget，方便測試）。

播放器的位置是「標準記號 token 的 index」（含 x/y/z）。自訂代號可能一個涵蓋好幾步
（例如 `右上 = R U`），所以每個步驟項目記下它從第幾步開始（`start`）、涵蓋幾步（`count`），
點選時跳到 `start`，播放位置落在範圍內時標示它。
"""

from dataclasses import dataclass

from cube_solver import api
from cube_solver.notation import mapping

EMPTY = "（不需要轉動）"


@dataclass(frozen=True)
class StepItem:
    """一個可點選的步驟。"""

    label: str
    start: int
    """在整串標準 token 中從第幾個開始（0 起算）。"""
    count: int
    """涵蓋幾個標準 token。"""

    def covers(self, index: int) -> bool:
        """播放位置 `index`（下一個要執行的 token）是否落在這一項。"""
        return self.start <= index < self.start + self.count


@dataclass(frozen=True)
class StageRow:
    """一列步驟；`secondary` 為兩者並列時的標準記號那一列（次要樣式）。"""

    items: tuple[StepItem, ...]
    secondary: bool = False

    @property
    def text(self) -> str:
        return " ".join(item.label for item in self.items)


@dataclass(frozen=True)
class StageView:
    """一段的顯示內容。"""

    name: str
    length: int
    rows: tuple[StageRow, ...]


def _standard_row(tokens: list[str], offset: int, secondary: bool) -> StageRow:
    return StageRow(tuple(StepItem(t, offset + i, 1) for i, t in enumerate(tokens)), secondary)


def _custom_row(tokens: list[str], offset: int, notes: mapping.Notation | None) -> StageRow:
    items: list[StepItem] = []
    start = offset
    for label in mapping.collapse(tokens, notes):
        # 代號展開回去有幾步，就涵蓋幾個標準 token
        count = len(mapping.expand([label], notes))
        items.append(StepItem(label, start, count))
        start += count
    return StageRow(tuple(items))


def build(solution: api.Solution, notes: mapping.Notation | None, mode: str) -> list[StageView]:
    """依顯示方式（`custom`／`standard`／`both`）產生每段的內容。"""
    views: list[StageView] = []
    offset = 0
    for stage in solution.stages:
        tokens = stage.moves_standard.split()
        rows: list[StageRow] = []
        if tokens:
            custom = _custom_row(tokens, offset, notes)
            standard = _standard_row(tokens, offset, secondary=mode == "both")
            if mode == "custom":
                rows = [custom]
            elif mode == "standard":
                rows = [standard]
            else:
                # 兩者相同時只顯示一行
                rows = [custom] if custom.text == standard.text else [custom, standard]
        views.append(StageView(stage.name, stage.length, tuple(rows)))
        offset += len(tokens)
    return views


def text_lines(view: StageView) -> list[str]:
    """一段的文字：第一行「段名（N 步）」，其後每列轉法。"""
    lines = [row.text for row in view.rows] or [EMPTY]
    return [f"{view.name}（{view.length} 步）", *lines]


def copy_text(views: list[StageView]) -> str:
    """複製到剪貼簿的文字：每段一行「段名：轉法」，用第一列（兩者並列時為自訂代號）。"""
    return "\n".join(f"{v.name}：{v.rows[0].text if v.rows else EMPTY}" for v in views)
