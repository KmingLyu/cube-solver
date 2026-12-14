"""color-scheme：顏色配置的讀取與合法性檢查。"""

from pathlib import Path

import pytest

from cube_solver.colors import scheme
from cube_solver.errors import InvalidInputError


@pytest.fixture
def preset_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """測試用的配置資料夾（取代內建 presets）。"""
    monkeypatch.setattr(scheme, "PRESET_DIR", tmp_path)
    return tmp_path


def _write(folder: Path, name: str, faces: str) -> None:
    (folder / f"{name}.yaml").write_text(f"name: {name}\nfaces: {faces}\n", encoding="utf-8")


def test_load(preset_dir: Path) -> None:
    _write(preset_dir, "mine", "{U: 黃, D: 白, F: 綠, B: 藍, R: 橘, L: 紅}")
    s = scheme.load("mine")
    assert s.name == "mine"
    assert s.faces == {
        "U": "yellow",
        "D": "white",
        "F": "green",
        "B": "blue",
        "R": "orange",
        "L": "red",
    }


def test_chinese_and_english_names(preset_dir: Path) -> None:
    """`白`、`白色`、`White` 都是白色。"""
    _write(preset_dir, "a", "{U: 黃色, D: 白色, F: 綠, B: 藍, R: 橘, L: 紅}")
    _write(preset_dir, "b", "{U: Yellow, D: White, F: green, B: BLUE, R: orange, L: red}")
    assert scheme.load("a").faces == scheme.load("b").faces


def test_missing_face(preset_dir: Path) -> None:
    _write(preset_dir, "bad", "{U: 黃, D: 白, F: 綠, B: 藍, R: 橘}")
    with pytest.raises(InvalidInputError, match="L"):
        scheme.load("bad")


def test_duplicate_color(preset_dir: Path) -> None:
    _write(preset_dir, "bad", "{U: 白, D: 白, F: 綠, B: 藍, R: 橘, L: 紅}")
    with pytest.raises(InvalidInputError, match="白"):
        scheme.load("bad")


def test_unknown_color(preset_dir: Path) -> None:
    _write(preset_dir, "bad", "{U: 紫, D: 白, F: 綠, B: 藍, R: 橘, L: 紅}")
    with pytest.raises(InvalidInputError) as e:
        scheme.load("bad")
    assert "紫" in str(e.value)
    assert "黃" in str(e.value)  # 列出可用的顏色


def test_unknown_face(preset_dir: Path) -> None:
    _write(preset_dir, "bad", "{U: 黃, D: 白, F: 綠, B: 藍, R: 橘, L: 紅, X: 紅}")
    with pytest.raises(InvalidInputError, match="X"):
        scheme.load("bad")


def test_standard() -> None:
    """標準配置：白上綠前（目前的西方配色），不是 preset 檔案。"""
    assert scheme.STANDARD.faces == {
        "U": "white",
        "R": "red",
        "F": "green",
        "D": "yellow",
        "L": "orange",
        "B": "blue",
    }
    assert scheme.STANDARD.id == scheme.STANDARD_ID
    assert scheme.STANDARD_ID not in scheme.list_schemes()


def test_builtin_white_bottom() -> None:
    """內建範例「白底綠前」存在且合法。"""
    assert "white-bottom" in scheme.list_schemes()
    s = scheme.load("white-bottom")
    assert s.name == "白底綠前"
    assert s.faces == {
        "D": "white",
        "U": "yellow",
        "F": "green",
        "B": "blue",
        "R": "orange",
        "L": "red",
    }


def test_reload_after_edit(preset_dir: Path) -> None:
    """每次讀取都重新讀檔，修改後不需重啟。"""
    _write(preset_dir, "mine", "{U: 黃, D: 白, F: 綠, B: 藍, R: 橘, L: 紅}")
    assert scheme.load("mine").faces["F"] == "green"
    _write(preset_dir, "mine", "{U: 黃, D: 白, F: 藍, B: 綠, R: 紅, L: 橘}")
    assert scheme.load("mine").faces["F"] == "blue"


def test_get_standard_by_id() -> None:
    """以 id 取得配置：標準配置不讀檔。"""
    assert scheme.get(scheme.STANDARD_ID) is scheme.STANDARD


def test_rgba_for_every_color() -> None:
    """六種顏色都有繪圖用的 RGBA。"""
    assert set(scheme.RGBA) == set(scheme.COLOR_NAMES)
    assert all(len(v) == 4 for v in scheme.RGBA.values())


def test_white_bottom_blue_front() -> None:
    """白底藍前：白底綠前沿垂直軸轉半圈（前後、左右互換），讀取後通過合法性檢查。"""
    assert "white-bottom-blue-front" in scheme.list_schemes()
    s = scheme.load("white-bottom-blue-front")
    assert s.name == "白底藍前"
    assert s.faces == {
        "U": "yellow", "D": "white", "F": "blue", "B": "green", "R": "red", "L": "orange",
    }  # fmt: skip
