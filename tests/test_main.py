"""M1：啟動入口（環境變數、埠選擇）的測試。"""

import socket
from pathlib import Path

from cube_solver.__main__ import Settings, find_free_port, load_settings


def test_default_settings() -> None:
    """沒有任何環境變數時，使用 spec 第 7 節的本機預設值。"""
    s = load_settings({})
    assert s == Settings(host="127.0.0.1", port=8000, open_browser=True, data_dir=Path("./data"))
    assert s.is_local


def test_settings_from_env() -> None:
    """Docker 情境：環境變數覆寫預設值。"""
    s = load_settings(
        {"HOST": "0.0.0.0", "PORT": "9000", "OPEN_BROWSER": "false", "DATA_DIR": "/app/data"}
    )
    assert s.host == "0.0.0.0"
    assert s.port == 9000
    assert s.open_browser is False
    assert s.data_dir == Path("/app/data")
    assert not s.is_local


def test_find_free_port_skips_busy_port() -> None:
    """埠被佔用時要改用下一個可用埠。"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as busy:
        busy.bind(("127.0.0.1", 0))
        busy.listen()
        taken = busy.getsockname()[1]
        assert find_free_port("127.0.0.1", taken) != taken


def test_find_free_port_keeps_free_port() -> None:
    """埠沒被佔用時就直接用它。"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        free = probe.getsockname()[1]
    assert find_free_port("127.0.0.1", free) == free
