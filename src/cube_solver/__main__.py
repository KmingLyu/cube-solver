"""`cube-solver` 指令入口：檢查建表 → 啟動 server → 開瀏覽器。

本機（uv）與 Docker 共用這個入口，只靠環境變數切換行為（spec 第 7 節）。
"""

import argparse
import os
import socket
import threading
import time
import webbrowser
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import uvicorn

LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
PORT_SEARCH_LIMIT = 20
"""本機模式最多往後找幾個埠。"""


@dataclass(frozen=True)
class Settings:
    """啟動設定，全部來自環境變數。"""

    host: str
    port: int
    open_browser: bool
    data_dir: Path

    @property
    def is_local(self) -> bool:
        """只聽本機位址時視為本機模式（埠被佔用可自動換埠）。"""
        return self.host in LOOPBACK_HOSTS


def _parse_bool(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


def load_settings(env: Mapping[str, str] = os.environ) -> Settings:
    """從環境變數讀設定；沒設的用本機預設值。"""
    return Settings(
        host=env.get("HOST", "127.0.0.1"),
        port=int(env.get("PORT", "8000")),
        open_browser=_parse_bool(env.get("OPEN_BROWSER", "true")),
        data_dir=Path(env.get("DATA_DIR", "./data")),
    )


def _port_is_free(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind((host, port))
        except OSError:
            return False
        return True


def find_free_port(host: str, start: int, limit: int = PORT_SEARCH_LIMIT) -> int:
    """從 `start` 開始往後找第一個能 bind 的埠。

    找不到就回傳 `start`，讓 uvicorn 自己報出清楚的錯誤。
    """
    for port in range(start, start + limit):
        if _port_is_free(host, port):
            return port
    return start


def build_tables(data_dir: Path) -> None:
    """檢查並建立所有查表，再做一次暖身求解讓 numba 先編譯好。

    一定在啟動 server 之前完成（request 中不建表）。表已存在時只會讀檔，很快。
    """
    # 延遲 import：只顯示 --help 時不必載入 numba
    from cube_solver import api
    from cube_solver.tables import registry

    data_dir.mkdir(parents=True, exist_ok=True)
    registry.configure(data_dir)
    # 也寫進環境變數：--dev 模式下 server 跑在子行程，要靠環境變數知道表在哪
    os.environ["DATA_DIR"] = str(data_dir)
    print(f"[cube-solver] 表的資料夾：{data_dir.resolve()}")
    start = time.perf_counter()
    api.ensure_tables(progress=lambda msg: print(msg, flush=True))
    print("[cube-solver] 暖身（第一次會編譯 numba 函式）…", flush=True)
    api.warm_up()
    print(f"[cube-solver] 表已就緒（{time.perf_counter() - start:.1f}s）", flush=True)


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="cube-solver", description="3x3 魔術方塊求解器")
    parser.add_argument("--dev", action="store_true", help="開發模式：程式修改後自動重啟")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("build-tables", help="只建表，不啟動 server")
    sub.add_parser("vendor", help="下載 cubing.js 到 web/vendor/，支援完全離線")
    return parser.parse_args(argv)


def serve(settings: Settings, dev: bool = False) -> None:
    """啟動 uvicorn；本機模式下必要時換埠並開瀏覽器。"""
    port = settings.port
    if settings.is_local:
        port = find_free_port(settings.host, settings.port)
        if port != settings.port:
            print(f"[cube-solver] 埠 {settings.port} 已被佔用，改用 {port}")

    url = f"http://{'localhost' if settings.is_local else settings.host}:{port}"
    print(f"[cube-solver] 開啟 {url}")
    if settings.open_browser:
        # 延遲一下再開，讓 server 先起來；用 Timer 才不會擋住 uvicorn
        threading.Timer(1.5, webbrowser.open, args=(url,)).start()

    uvicorn.run(
        "cube_solver.server.app:create_app",
        factory=True,
        host=settings.host,
        port=port,
        reload=dev,
        # reload 只監看套件原始碼，避免 data/ 寫入表時觸發重啟
        reload_dirs=[str(Path(__file__).parent)] if dev else None,
    )


def main(argv: Sequence[str] | None = None) -> None:
    """`cube-solver` 指令的進入點。"""
    args = _parse_args(argv)
    if args.command == "vendor":
        from cube_solver.server.vendor import vendor

        vendor()
        return
    settings = load_settings()
    build_tables(settings.data_dir)
    if args.command == "build-tables":
        return
    serve(settings, dev=args.dev)


if __name__ == "__main__":
    main()
