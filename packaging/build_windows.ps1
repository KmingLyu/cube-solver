# Windows 打包：PyInstaller → 自我測試兩次 → Inno Setup 產生安裝精靈
#
# 用法（在專案根目錄的 PowerShell）：powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
# 需要：uv、Inno Setup 6（iscc.exe 在 PATH，或安裝在預設位置）
# 產出：dist\CubeSolver\CubeSolver.exe、dist\CubeSolver-Setup.exe
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

Write-Host "==> PyInstaller 打包"
uv run pyinstaller packaging\cube-solver.spec --noconfirm
if ($LASTEXITCODE -ne 0) { throw "PyInstaller 失敗" }

# 自我測試用暫時資料夾，不動到使用者真正的資料夾。
# 打包後的 exe 沒有終端機（windowed），看不到輸出：以結束碼判斷，失敗原因寫在 self-test.log。
$testData = Join-Path ([System.IO.Path]::GetTempPath()) ("cube-solver-test-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $testData | Out-Null
$env:DATA_DIR = $testData
try {
    foreach ($run in 1, 2) {
        Write-Host "==> 自我測試（第 $run 次；第 1 次會建表與編譯，第 2 次應該在數秒內完成）"
        $watch = [System.Diagnostics.Stopwatch]::StartNew()
        $proc = Start-Process -FilePath "dist\CubeSolver\CubeSolver.exe" -ArgumentList "--self-test" -Wait -PassThru
        Write-Host ("    耗時 {0:N0} 秒" -f $watch.Elapsed.TotalSeconds)
        if ($proc.ExitCode -ne 0) {
            Get-Content (Join-Path $testData "self-test.log") | Write-Host
            throw "自我測試失敗（結束碼 $($proc.ExitCode)）"
        }
    }
} finally {
    Remove-Item Env:\DATA_DIR
    Remove-Item -Recurse -Force $testData
}

Write-Host "==> Inno Setup 產生安裝精靈"
$iscc = Get-Command iscc.exe -ErrorAction SilentlyContinue
if ($iscc) { $isccPath = $iscc.Source } else { $isccPath = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" }
if (-not (Test-Path $isccPath)) { throw "找不到 Inno Setup 的 ISCC.exe，請先安裝 Inno Setup 6" }
& $isccPath packaging\installer.iss
if ($LASTEXITCODE -ne 0) { throw "Inno Setup 失敗" }

Write-Host "==> 完成：dist\CubeSolver-Setup.exe"
