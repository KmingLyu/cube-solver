"""`cube-solver` 指令入口。

- `cube-solver`：開啟桌面視窗（先建表／暖身，再開主視窗）
- `cube-solver build-tables`：只建表與暖身，不開視窗
- `cube-solver --self-test`：不開視窗，求解一組固定打亂並驗證能復原（打包後的檢查用）

順序很重要：`paths.configure()` 必須在 import `cube_solver.api`（會載入 numba）之前執行，
打包後的程式才會把 numba 的編譯快取寫到使用者資料夾。
"""

import argparse
import sys
import time
import traceback
from collections.abc import Sequence
from pathlib import Path

from cube_solver import paths

SELF_TEST_SCRAMBLE = "R U F' D2 L B' R2 U' F2 D L' B2"


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    """解析指令列參數。"""
    parser = argparse.ArgumentParser(prog="cube-solver", description="3x3 魔術方塊求解器")
    parser.add_argument(
        "--self-test", action="store_true", help="不開視窗，求解固定打亂並驗證（0 = 成功）"
    )
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("build-tables", help="只建表，不開視窗")
    return parser.parse_args(argv)


def build_tables(data_dir: Path) -> None:
    """檢查並建立所有查表，再暖身一次讓 numba 先編譯好。表已存在時只會讀檔，很快。"""
    # 延遲 import：paths.configure() 要先執行，numba 才會用到正確的快取位置
    from cube_solver import api

    print(f"[cube-solver] 表的資料夾：{data_dir.resolve()}", flush=True)
    start = time.perf_counter()
    api.ensure_tables(progress=lambda msg: print(msg, flush=True))
    print("[cube-solver] 暖身（第一次會編譯 numba 函式）…", flush=True)
    api.warm_up()
    print(f"[cube-solver] 表已就緒（{time.perf_counter() - start:.1f}s）", flush=True)


def self_test(data_dir: Path) -> int:
    """建表後以 Kociemba 求解固定打亂，驗證套用解法後復原。

    打包後的 Windows 程式沒有終端機可以看輸出，所以失敗原因也寫進 `self-test.log`。
    """
    log = data_dir / "self-test.log"
    start = time.perf_counter()
    try:
        from cube_solver import api

        api.ensure_tables(progress=lambda msg: print(msg, flush=True))
        method = api.optimal_method_ids()[0]
        solution = api.solve(SELF_TEST_SCRAMBLE, method, strategy="kociemba")
        moves = " ".join(s.moves_standard for s in solution.stages)
        cube = api.parse_state(f"{SELF_TEST_SCRAMBLE} {moves}").cube
        if not cube.is_solved():
            raise RuntimeError(f"解法沒有復原方塊：{moves}")
    except Exception:
        detail = traceback.format_exc()
        print(detail, file=sys.stderr, flush=True)
        log.write_text(detail, encoding="utf-8")
        return 1
    elapsed = time.perf_counter() - start
    print(f"self-test OK：{solution.total_length} 步，耗時 {elapsed:.1f}s", flush=True)
    log.write_text(f"OK {elapsed:.1f}s\n", encoding="utf-8")
    return 0


def main(argv: Sequence[str] | None = None) -> None:
    """`cube-solver` 指令的進入點。"""
    args = parse_args(argv)
    data_dir = paths.configure()
    if args.self_test:
        sys.exit(self_test(data_dir))
    if args.command == "build-tables":
        build_tables(data_dir)
        return
    # 只有開視窗時才載入 Qt
    from cube_solver.gui import app

    sys.exit(app.run())


if __name__ == "__main__":
    main()
