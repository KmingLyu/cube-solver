"""把 YAML 解法 preset 解析成 `Stage` 物件。

一份 preset 只描述「依序要達成哪些狀態」，程式不知道它是哪一種解法。
格式範例（實際的解法都放在 `methods/presets/*.yaml`）：

```yaml
name: 範例
stages:
  - name: 底層十字
    solve: [DF, DR, DB, DL]
  - name: 底層角塊
    groups: [[DFR], [DRB], [DBL], [DLF]]
    order: any
  - name: 頂層方向
    orient: [U-layer]
  - name: 完成
    solve: all
```

塊名用位置表示，字母順序不拘（`UFR` 與 `URF` 相同）；`U-layer` 這類層名是塊清單的簡寫。
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from cube_solver.core.cubie import CORNER_NAMES, EDGE_NAMES
from cube_solver.core.moves import Move
from cube_solver.engine.coord_builder import ORIENT, SOLVE, TargetItem
from cube_solver.errors import MethodError

PRESET_DIR = Path(__file__).resolve().parent.parent / "methods" / "presets"

# 中間層：不含某兩個面字母的塊
SLICE_LAYERS = {"E": "UD", "M": "LR", "S": "FB"}


@dataclass(frozen=True)
class Stage:
    """一個階段。

    Attributes:
        name: 顯示名稱。
        targets: 依序要完成的各組目標；一般階段只有一組，`groups` 階段有多組。
        order_any: 各組可依任意順序完成（每一步多完成一組）。
        solve_all: 整顆復原（可改用 Korf 大型 PDB 或 Kociemba）。
        moves: 該段允許的轉法；None 表示全部。
    """

    name: str
    targets: tuple[tuple[TargetItem, ...], ...]
    order_any: bool = False
    solve_all: bool = False
    moves: frozenset[Move] | None = None


@dataclass(frozen=True)
class Method:
    """一份解法 preset。"""

    id: str
    name: str
    stages: tuple[Stage, ...]


def _letters_key(name: str) -> frozenset[str]:
    return frozenset(name.upper())


_CORNER_BY_LETTERS = {_letters_key(n): i for i, n in enumerate(CORNER_NAMES)}
_EDGE_BY_LETTERS = {_letters_key(n): i for i, n in enumerate(EDGE_NAMES)}


def parse_pieces(spec: Any, where: str) -> list[tuple[str, int]]:
    """塊清單 → `[("c"|"e", 編號)]`；支援塊名、層名（`U-layer`）與 `all`。"""
    if spec == "all":
        spec = ["all"]
    if isinstance(spec, str):
        spec = [spec]
    if not isinstance(spec, list):
        raise MethodError(f"{where}：塊清單必須是串列，收到 {spec!r}")
    result: list[tuple[str, int]] = []
    for raw in spec:
        name = str(raw).strip()
        if name == "all":
            result += [("c", i) for i in range(8)] + [("e", i) for i in range(12)]
        elif name.lower().endswith("-layer"):
            result += _layer_pieces(name[: -len("-layer")].upper(), where)
        elif len(name) == 3 and _letters_key(name) in _CORNER_BY_LETTERS:
            result.append(("c", _CORNER_BY_LETTERS[_letters_key(name)]))
        elif len(name) == 2 and _letters_key(name) in _EDGE_BY_LETTERS:
            result.append(("e", _EDGE_BY_LETTERS[_letters_key(name)]))
        else:
            raise MethodError(f"{where}：不認得的塊名 {name!r}")
    # 去除重複但保留順序
    return list(dict.fromkeys(result))


def _layer_pieces(layer: str, where: str) -> list[tuple[str, int]]:
    if len(layer) == 1 and layer in "UDFBLR":
        letter = layer
        corners = [("c", i) for i, n in enumerate(CORNER_NAMES) if letter in n]
        edges = [("e", i) for i, n in enumerate(EDGE_NAMES) if letter in n]
        return corners + edges
    if layer in SLICE_LAYERS:
        excluded = SLICE_LAYERS[layer]
        return [("e", i) for i, n in enumerate(EDGE_NAMES) if not set(n) & set(excluded)]
    raise MethodError(f"{where}：不認得的層名 {layer}-layer")


def _items(pieces: list[tuple[str, int]], kind: int) -> tuple[TargetItem, ...]:
    return tuple((t, p, kind) for t, p in pieces)


def parse_stage(data: dict[str, Any], index: int) -> Stage:
    """解析 YAML 中的一段。"""
    if not isinstance(data, dict) or "name" not in data:
        raise MethodError(f"第 {index + 1} 段缺少 name")
    name = str(data["name"])
    where = f"階段 {name}"
    known = {"name", "solve", "orient", "groups", "order", "moves"}
    unknown = set(data) - known
    if unknown:
        raise MethodError(f"{where}：不認得的欄位 {', '.join(sorted(unknown))}")

    moves = None
    if data.get("moves") is not None:
        # 延遲 import：moveset 屬於 search 層，只有用到時才需要
        from cube_solver.search.moveset import parse_moveset

        moves = parse_moveset(data["moves"]).moves

    if "groups" in data:
        if "solve" in data or "orient" in data:
            raise MethodError(f"{where}：groups 不能與 solve/orient 同時使用")
        groups = data["groups"]
        if not isinstance(groups, list) or not groups:
            raise MethodError(f"{where}：groups 必須是非空的串列")
        order = data.get("order", "fixed")
        if order not in ("any", "fixed"):
            raise MethodError(f"{where}：order 只能是 any 或 fixed")
        targets = tuple(_items(parse_pieces(g, where), SOLVE) for g in groups)
        return Stage(name=name, targets=targets, order_any=order == "any", moves=moves)

    solve = parse_pieces(data["solve"], where) if "solve" in data else []
    orient = parse_pieces(data["orient"], where) if "orient" in data else []
    if not solve and not orient:
        raise MethodError(f"{where}：至少要有 solve、orient 或 groups 其中之一")
    solve_all = len(solve) == 20
    orient = [p for p in orient if p not in solve]
    target = _items(solve, SOLVE) + _items(orient, ORIENT)
    return Stage(name=name, targets=(target,), solve_all=solve_all, moves=moves)


def parse_method(method_id: str, data: Any) -> Method:
    """解析整份 preset。"""
    if not isinstance(data, dict) or not isinstance(data.get("stages"), list):
        raise MethodError(f"解法 {method_id}：需要 stages 串列")
    stages = tuple(parse_stage(s, i) for i, s in enumerate(data["stages"]))
    if not stages:
        raise MethodError(f"解法 {method_id}：stages 不能是空的")
    return Method(id=method_id, name=str(data.get("name", method_id)), stages=stages)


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
