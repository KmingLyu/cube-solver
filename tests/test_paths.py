"""desktop-packaging：使用者資料位置與 numba 快取位置。"""

from pathlib import Path

import platformdirs

from cube_solver import paths


def test_default_data_dir_is_user_data_dir() -> None:
    """沒設 DATA_DIR 時，表放在作業系統的使用者資料夾，而不是安裝目錄。"""
    expected = Path(platformdirs.user_data_dir("CubeSolver", appauthor=False))
    assert paths.data_dir({}) == expected


def test_data_dir_env_override() -> None:
    """設定 DATA_DIR 時以它為準（開發時可沿用 ./data）。"""
    assert paths.data_dir({"DATA_DIR": "./data"}) == Path("./data")


def test_configure_sets_data_dir_env(tmp_path: Path) -> None:
    """configure 會建立資料夾並寫回 DATA_DIR，讓 tables.registry 讀得到同一個位置。"""
    env: dict[str, str] = {"DATA_DIR": str(tmp_path / "tables")}
    result = paths.configure(env, frozen=False)
    assert result == tmp_path / "tables"
    assert result.is_dir()
    assert env["DATA_DIR"] == str(result)


def test_numba_cache_only_when_frozen(tmp_path: Path) -> None:
    """開發環境維持 numba 預設；打包環境才把快取導到使用者資料夾。"""
    dev_env: dict[str, str] = {"DATA_DIR": str(tmp_path)}
    paths.configure(dev_env, frozen=False)
    assert "NUMBA_CACHE_DIR" not in dev_env

    frozen_env: dict[str, str] = {"DATA_DIR": str(tmp_path)}
    paths.configure(frozen_env, frozen=True)
    assert frozen_env["NUMBA_CACHE_DIR"] == str(tmp_path / "numba-cache")


def test_numba_cache_respects_user_setting(tmp_path: Path) -> None:
    """使用者自己設了 NUMBA_CACHE_DIR 就不覆寫。"""
    env = {"DATA_DIR": str(tmp_path), "NUMBA_CACHE_DIR": "/custom"}
    paths.configure(env, frozen=True)
    assert env["NUMBA_CACHE_DIR"] == "/custom"


def test_settings_file_is_in_data_dir(tmp_path: Path) -> None:
    """介面設定與表放在同一個資料夾。"""
    assert paths.settings_file(tmp_path) == tmp_path / "settings.ini"
