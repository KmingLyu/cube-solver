"""把 YAML 解法 preset 解析成 `Stage` 物件。

一份 preset 只描述「依序要到達哪些狀態」，程式不知道它是哪一種解法。
每一段的目標用貼紙遮罩描述（語法見 `engine/mask.py`），各段目標獨立、不累積：
要保留前面完成的部分，就把它寫進這一段的遮罩。

```yaml
name: 範例
stages:
  - name: 底層十字
    target: |
          ???
          ???
          ???
      ??? ??? ??? ???
      ??? ??? ??? ???
      ?L? ?F? ?R? ?B?
          ?D?
          DDD
          ?D?
  - name: 棋盤格
    target_moves: "U2 D2 F2 B2 L2 R2"
```

每一段就是一個搜尋目標：引擎一次搜出到達整段目標的最短轉法，不會把一段再拆成小步。
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from cube_solver.core.cubie import CubieCube
from cube_solver.core.facelet import to_cubie
from cube_solver.core.moves import Move
from cube_solver.engine.coord_builder import SlotRule, TargetItem
from cube_solver.engine.mask import (
    SOLVED_MASK,
    compile_mask,
    is_complete,
    mask_from_moves,
    parse_mask,
    validate_mask,
)
from cube_solver.errors import MethodError

PRESET_DIR = Path(__file__).resolve().parent.parent / "methods" / "presets"


@dataclass(frozen=True)
class StageTarget:
    """一段的目標：原始遮罩，以及轉成引擎能搜尋的形式。

    Attributes:
        mask: URFDLB 順序的 54 格遮罩。
        items: 歸位／方向項目（沿用逐塊追蹤的座標）。
        rules: 其餘的位置規則。
        goal_state: 遮罩完整指定、但不是復原狀態時的目標狀態（例如棋盤格）；其他情況為 None。
    """

    mask: str
    items: tuple[TargetItem, ...] = ()
    rules: tuple[SlotRule, ...] = ()
    goal_state: CubieCube | None = field(default=None, compare=False)


@dataclass(frozen=True)
class Stage:
    """一個階段。

    Attributes:
        name: 顯示名稱。
        target: 本段要到達的狀態。
        solve_all: 遮罩完整指定（整顆復原或某個完整狀態），可改用 Korf 大型 PDB 或 Kociemba。
        moves: 該段允許的轉法；None 表示全部。
    """

    name: str
    target: StageTarget
    solve_all: bool = False
    moves: frozenset[Move] | None = None


@dataclass(frozen=True)
class Method:
    """一份解法 preset。

    Attributes:
        id: preset 檔名（不含 .yaml）。
        name: 顯示名稱。
        stages: 依序執行的各段。
        hold: 開始解之前的整顆轉動 token（例如 `("z2",)` 表示白色朝下）；
            各段的遮罩與 `moves` 都以轉完之後的拿法解讀。換算由 api 層（記號層）負責。
        display_order: 介面選單的排序，小的在前。
    """

    id: str
    name: str
    stages: tuple[Stage, ...]
    hold: tuple[str, ...] = ()
    display_order: int = 1000


def make_target(mask: str, where: str) -> StageTarget:
    """檢查遮罩並轉成 `StageTarget`。"""
    validate_mask(mask, where)
    compiled = compile_mask(mask)
    goal = to_cubie(mask) if is_complete(mask) and mask != SOLVED_MASK else None
    return StageTarget(mask, tuple(compiled.items), tuple(compiled.rules), goal)


def parse_stage(data: dict[str, Any], index: int) -> Stage:
    """解析 YAML 中的一段。"""
    if not isinstance(data, dict) or "name" not in data:
        raise MethodError(f"第 {index + 1} 段缺少 name")
    name = str(data["name"])
    where = f"階段 {name}"
    if "solve" in data or "orient" in data:
        raise MethodError(
            f"{where}：不再支援 solve／orient，請改用 target（貼紙遮罩）或 target_moves"
        )
    known = {"name", "target", "target_moves", "moves"}
    unknown = set(data) - known
    if unknown:
        raise MethodError(f"{where}：不認得的欄位 {', '.join(sorted(unknown))}")
    if ("target" in data) == ("target_moves" in data):
        raise MethodError(f"{where}：target 與 target_moves 必須剛好有其中一個")

    moves = None
    if data.get("moves") is not None:
        # 延遲 import：moveset 屬於 search 層，只有用到時才需要
        from cube_solver.search.moveset import parse_moveset

        moves = parse_moveset(data["moves"]).moves

    if "target" in data:
        mask = parse_mask(str(data["target"]), where)
    else:
        mask = mask_from_moves(str(data["target_moves"]), where)
    target = make_target(mask, where)
    return Stage(name=name, target=target, solve_all=is_complete(mask), moves=moves)


def parse_method(method_id: str, data: Any) -> Method:
    """解析整份 preset。"""
    if not isinstance(data, dict) or not isinstance(data.get("stages"), list):
        raise MethodError(f"解法 {method_id}：需要 stages 串列")
    stages = tuple(parse_stage(s, i) for i, s in enumerate(data["stages"]))
    if not stages:
        raise MethodError(f"解法 {method_id}：stages 不能是空的")
    hold = data.get("hold") or ""
    if not isinstance(hold, str):
        raise MethodError(f"解法 {method_id}：hold 必須是字串，例如 z2")
    order = data.get("display_order", 1000)
    if not isinstance(order, int):
        raise MethodError(f"解法 {method_id}：display_order 必須是整數")
    return Method(
        id=method_id,
        name=str(data.get("name", method_id)),
        stages=stages,
        hold=tuple(hold.split()),
        display_order=order,
    )


def list_method_ids() -> list[str]:
    """所有內建 preset 的 id（檔名去掉 .yaml）。"""
    return sorted(p.stem for p in PRESET_DIR.glob("*.yaml"))


def load_method(method_id: str) -> Method:
    """讀取 preset；每次都重新讀檔，修改 YAML 不需重啟。"""
    if method_id not in list_method_ids():
        raise MethodError(f"沒有這個解法：{method_id}（可用：{', '.join(list_method_ids())}）")
    path = PRESET_DIR / f"{method_id}.yaml"
    with path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return parse_method(method_id, data)
