"""指令入口：開視窗、build-tables、--self-test。

原本的 Settings／find_free_port 測試對應 HOST、PORT、OPEN_BROWSER 需求，
這些需求已隨 deployment capability 移除（桌面程式不再開 server）。
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from cube_solver.__main__ import parse_args

DATA = Path(__file__).resolve().parent.parent / "data"


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    """在子行程執行 `cube-solver`，沿用專案的 data/ 表。"""
    env = {**os.environ, "DATA_DIR": str(DATA)}
    return subprocess.run(
        [sys.executable, "-m", "cube_solver", *args],
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
    )


def test_parse_args() -> None:
    assert parse_args([]).command is None
    assert parse_args(["build-tables"]).command == "build-tables"
    assert parse_args(["--self-test"]).self_test


@pytest.mark.parametrize("args", [["vendor"], ["--dev"]])
def test_removed_commands(args: list[str]) -> None:
    """網頁版的 vendor 與 --dev 已移除。"""
    with pytest.raises(SystemExit):
        parse_args(args)


def test_build_tables_does_not_load_qt() -> None:
    """只建表時不開視窗，也不載入 Qt。"""
    code = (
        "import sys; from cube_solver.__main__ import main; main(['build-tables']); "
        "print('QT' if 'PySide6' in sys.modules else 'NOQT')"
    )
    env = {**os.environ, "DATA_DIR": str(DATA)}
    result = subprocess.run(
        [sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=600
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().endswith("NOQT")


def test_self_test_succeeds() -> None:
    """--self-test：求解固定打亂並驗證復原，結束碼 0。"""
    result = _run("--self-test")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "self-test OK" in result.stdout


def test_self_test_checks_gui() -> None:
    """--self-test 也以不顯示畫面的方式載入介面，輸出標示介面檢查通過。"""
    result = _run("--self-test")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "介面 OK" in result.stdout


def test_self_test_fails_when_gui_cannot_load(tmp_path: Path) -> None:
    """介面模組無法載入時（例如打包漏了 DLL），--self-test 結束碼非 0 並印出原因。"""
    # sys.modules 中放 None 會讓 import 立刻失敗，模擬打包後 Qt DLL 載入失敗
    code = (
        "import sys; sys.modules['cube_solver.gui.app'] = None; "
        "from pathlib import Path; from cube_solver.__main__ import self_test; "
        f"sys.exit(self_test(Path(r'{tmp_path}')))"
    )
    env = {**os.environ, "DATA_DIR": str(DATA)}
    result = subprocess.run(
        [sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=600
    )
    assert result.returncode != 0
    assert "cube_solver.gui.app" in result.stderr
    assert "cube_solver.gui.app" in (tmp_path / "self-test.log").read_text(encoding="utf-8")
