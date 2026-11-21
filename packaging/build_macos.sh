#!/usr/bin/env bash
# Mac 打包：PyInstaller → 自我測試兩次 → 產生可拖曳安裝的 .dmg
#
# 用法（在專案根目錄）：bash packaging/build_macos.sh
# 產出：dist/CubeSolver.app、dist/CubeSolver.dmg
# 產出的 .app 只支援執行打包的這台機器的晶片（Apple Silicon 或 Intel）。
set -euo pipefail

cd "$(dirname "$0")/.."
APP="dist/CubeSolver.app"
DMG="dist/CubeSolver.dmg"

echo "==> PyInstaller 打包"
uv run pyinstaller packaging/cube-solver.spec --noconfirm

# 自我測試用暫時資料夾，不動到使用者真正的資料夾
TEST_DATA="$(mktemp -d)"
trap 'rm -rf "$TEST_DATA"' EXIT
for run in 1 2; do
  echo "==> 自我測試（第 ${run} 次；第 1 次會建表與編譯，第 2 次應該在數秒內完成）"
  start=$(date +%s)
  DATA_DIR="$TEST_DATA" "$APP/Contents/MacOS/CubeSolver" --self-test
  echo "    耗時 $(( $(date +%s) - start )) 秒"
done

echo "==> 產生 $DMG"
STAGE="$(mktemp -d)"
cp -R "$APP" "$STAGE/"
ln -s /Applications "$STAGE/Applications"  # 讓使用者把 App 拖進「應用程式」
rm -f "$DMG"
hdiutil create -volname "CubeSolver" -srcfolder "$STAGE" -ov -format UDZO "$DMG" >/dev/null
rm -rf "$STAGE"

echo "==> 完成"
du -sh "$APP" "$DMG"
