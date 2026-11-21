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
