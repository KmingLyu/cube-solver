"""`cube-solver vendor`：把 cubing.js 及其相依下載到 `web/vendor/`，支援完全離線。

不需要 Node：直接從 npm registry 下載套件壓縮檔（.tgz），驗證 sha512 後解壓。

版本號沿用 `web/cubing-loader.js` 裡寫死的那幾個（單一設定處），下載到
`web/vendor/<套件>@<版本>/`，路徑結構與 jsDelivr 相同，loader 只要換掉網址前綴。

另外把 JS 檔裡的 bare import（例如 `from "three/src/..."`）改寫成相對路徑：
主執行緒有 import map 可以解析 bare import，但 web worker 沒有，
cubing.js 的隨機打亂是在 worker 裡跑的，改寫後才能在離線時使用。
"""

import base64
import hashlib
import io
import json
import os
import re
import shutil
import tarfile
import urllib.request
from pathlib import Path

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
VENDOR_DIR = WEB_DIR / "vendor"
LOADER = WEB_DIR / "cubing-loader.js"
REGISTRY = "https://registry.npmjs.org"

# loader 中的常數名稱 → npm 套件名稱
_PACKAGES = {
    "CUBING_VERSION": "cubing",
    "THREE_VERSION": "three",
    "RANDOM_UINT_BELOW_VERSION": "random-uint-below",
}
# three 很大，只需要 src/（cubing.js 只 import three/src/...）
_KEEP_PREFIXES = {"three": ("package.json", "LICENSE", "src/")}

_BARE_IMPORT = re.compile(r"""(\bfrom\s*|\bimport\s*\(\s*|\bimport\s+)(["'])([^"'./][^"']*)\2""")


def pinned_versions() -> dict[str, str]:
    """從 cubing-loader.js 讀出鎖定的版本號：{套件: 版本}。"""
    text = LOADER.read_text(encoding="utf-8")
    versions = {}
    for const, package in _PACKAGES.items():
        m = re.search(rf'{const}\s*=\s*"([^"]+)"', text)
        if m is None:
            raise RuntimeError(f"cubing-loader.js 中找不到 {const}")
        versions[package] = m.group(1)
    return versions


def _fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "cube-solver-vendor"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


def _download(package: str, version: str) -> bytes:
    """下載套件壓縮檔，並用 registry 提供的 sha512 驗證內容。"""
    meta = json.loads(_fetch(f"{REGISTRY}/{package}/{version}"))
    data = _fetch(meta["dist"]["tarball"])
    integrity = meta["dist"].get("integrity", "")
    if integrity.startswith("sha512-"):
        digest = base64.b64encode(hashlib.sha512(data).digest()).decode()
        if digest != integrity.removeprefix("sha512-"):
            raise RuntimeError(f"{package}@{version} 的 sha512 驗證失敗")
    return data


def _extract(package: str, data: bytes, dest: Path) -> None:
    keep = _KEEP_PREFIXES.get(package)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        members = []
        for member in tar.getmembers():
            if not member.isfile():
                continue
            # npm 壓縮檔裡的路徑都以 package/ 開頭
            rel = member.name.split("/", 1)[1] if "/" in member.name else member.name
            if keep and not rel.startswith(keep):
                continue
            member.name = rel
            members.append(member)
        # filter="data" 會拒絕絕對路徑、../ 等不安全的路徑
        tar.extractall(dest, members=members, filter="data")


def _rewrite_bare_imports(versions: dict[str, str]) -> int:
    """把 vendor 目錄下 JS 檔裡的 bare import 改寫成相對路徑，回傳修改的檔案數。"""
    roots = {pkg: VENDOR_DIR / f"{pkg}@{ver}" for pkg, ver in versions.items()}
    cubing_dist = roots["cubing"] / "dist" / "lib" / "cubing"

    def resolve(spec: str) -> Path | None:
        if spec.startswith("cubing/"):
            return cubing_dist / spec.removeprefix("cubing/") / "index.js"
        if spec.startswith("three/"):
            return roots["three"] / spec.removeprefix("three/")
        if spec == "random-uint-below":
            return roots["random-uint-below"] / "dist" / "esm" / "index.js"
        return None

    changed = 0
    for js in VENDOR_DIR.rglob("*.js"):
        text = js.read_text(encoding="utf-8")

        def repl(m: re.Match[str], js: Path = js) -> str:
            target = resolve(m.group(3))
            if target is None:
                return m.group(0)
            rel = os.path.relpath(target, js.parent).replace(os.sep, "/")
            if not rel.startswith("."):
                rel = "./" + rel
            return f"{m.group(1)}{m.group(2)}{rel}{m.group(2)}"

        new = _BARE_IMPORT.sub(repl, text)
        if new != text:
            js.write_text(new, encoding="utf-8")
            changed += 1
    return changed


def vendor() -> None:
    """下載鎖定版本的 cubing.js 與相依到 web/vendor/。"""
    versions = pinned_versions()
    if VENDOR_DIR.exists():
        shutil.rmtree(VENDOR_DIR)
    VENDOR_DIR.mkdir(parents=True)
    for package, version in versions.items():
        print(f"[cube-solver] 下載 {package}@{version}", flush=True)
        _extract(package, _download(package, version), VENDOR_DIR / f"{package}@{version}")
    n = _rewrite_bare_imports(versions)
    print(f"[cube-solver] 已改寫 {n} 個檔案的 import；離線可用：{VENDOR_DIR}", flush=True)
