"""desktop-ui：解法面板的文字與步驟項目（純 Python，不需要視窗）。"""

from cube_solver import api
from cube_solver.gui.stage_text import StepItem, build, copy_text, text_lines
from cube_solver.notation.mapping import Notation

CHINESE = Notation(name="chinese", aliases={"右": ("R",), "上": ("U",), "右上": ("R", "U")})


def _solution() -> api.Solution:
    """兩段的假解法：第一段 `R U F2`（3 步）、第二段 `x R'`（1 步面轉 ＋ 1 次整顆轉動）。"""
    return api.Solution(
        method="test",
        stages=[
            api.StageResult(name="A", moves="", moves_standard="R U F2", length=3),
            api.StageResult(name="B", moves="", moves_standard="x R'", length=1),
            api.StageResult(name="C", moves="", moves_standard="", length=0),
        ],
        total_length=4,
        rotations=1,
    )


def test_standard_items() -> None:
    """標準記號：每個 token 一項，count 為 1，start 為整串中的位置（跨段累計）。"""
    views = build(_solution(), None, "standard")
    assert [v.name for v in views] == ["A", "B", "C"]
    assert len(views[0].rows) == 1
    assert views[0].rows[0].items == (
        StepItem("R", 0, 1),
        StepItem("U", 1, 1),
        StepItem("F2", 2, 1),
    )
    assert views[1].rows[0].items == (StepItem("x", 3, 1), StepItem("R'", 4, 1))
    assert views[2].rows == ()


def test_custom_items_cover_spans() -> None:
    """自訂代號 `右上 = R U`：一項涵蓋 2 步，下一項從第 3 步開始。"""
    views = build(_solution(), CHINESE, "custom")
    assert views[0].rows[0].items == (StepItem("右上", 0, 2), StepItem("F2", 2, 1))


def test_both_rows_and_dedup() -> None:
    """兩者並列：自訂一列 ＋ 標準一列（次要）；兩列相同時只留一列。"""
    views = build(_solution(), CHINESE, "both")
    assert [row.secondary for row in views[0].rows] == [False, True]
    assert len(views[1].rows) == 1  # x R' 沒有自訂代號，兩列相同


def test_text_lines_format() -> None:
    """第一行「段名（N 步）」，其後每列轉法以空白連接；沒有轉動時寫「（不需要轉動）」。"""
    views = build(_solution(), CHINESE, "both")
    assert text_lines(views[0]) == ["A（3 步）", "右上 F2", "R U F2"]
    assert text_lines(views[2]) == ["C（0 步）", "（不需要轉動）"]


def test_copy_text() -> None:
    """複製：每段一行「段名：轉法」；兩者並列時用自訂代號。"""
    sol = _solution()
    assert copy_text(build(sol, CHINESE, "both")).splitlines() == [
        "A：右上 F2",
        "B：x R'",
        "C：（不需要轉動）",
    ]
    assert copy_text(build(sol, CHINESE, "standard")).splitlines()[0] == "A：R U F2"
