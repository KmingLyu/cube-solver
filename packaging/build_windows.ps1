# Windows 打包：PyInstaller → 自我測試兩次 → Inno Setup 產生安裝精靈
#
# 用法（在專案根目錄的 PowerShell）：powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
# 需要：uv、Inno Setup 6 以上（自動尋找：PATH → 登錄檔 → 預設安裝位置）
# 產出：dist\CubeSolver\CubeSolver.exe、dist\CubeSolver-Setup.exe
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

# PyInstaller 解析 DLL 依賴時會搜尋 PATH，會把 Anaconda、Git、MiKTeX 等程式附帶的 DLL
# 收進來並蓋過 Windows 內建版本（曾造成 Qt 無法載入）。所以打包這一步只用最小的 PATH：
# Windows 系統資料夾 ＋ uv 所在資料夾。PowerShell 設定檔（例如 conda init）改過 PATH 也不影響。
$uv = (Get-Command uv.exe -ErrorAction SilentlyContinue).Source
if (-not $uv) { throw "找不到 uv，請先安裝 uv" }
$originalPath = $env:PATH
$env:PATH = @(
    "$env:SystemRoot\System32",
    $env:SystemRoot,
    "$env:SystemRoot\System32\Wbem",
    (Split-Path $uv)
) -join ";"
try {
    Write-Host "==> PyInstaller 打包（使用最小 PATH）"
    uv run pyinstaller packaging\cube-solver.spec --noconfirm
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller 失敗（若訊息為「打包中止」，代表收進了外部 DLL）" }
} finally {
    $env:PATH = $originalPath
}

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
        # 不論成功失敗都印出 self-test.log：成功時可看到「介面 OK」，失敗時可看到原因
        Get-Content (Join-Path $testData "self-test.log") | ForEach-Object { Write-Host "    $_" }
        if ($proc.ExitCode -ne 0) { throw "自我測試失敗（結束碼 $($proc.ExitCode)）" }
    }
} finally {
    Remove-Item Env:\DATA_DIR
    Remove-Item -Recurse -Force $testData
}

function Find-InnoSetup {
    <# 依序尋找 Inno Setup 6 以上的 ISCC.exe：PATH → 登錄檔的安裝位置（版本高者優先）→ 預設位置。
       找到回傳路徑；找不到回傳 $null，並把嘗試過的位置放進 $script:isccTried。 #>
    $script:isccTried = @()

    $onPath = (Get-Command iscc.exe -ErrorAction SilentlyContinue).Source
    $script:isccTried += "PATH 上的 iscc.exe"
    if ($onPath) { return $onPath }

    $uninstallKeys = @(
        "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*",
        "HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*",
        "HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*"
    )
    $installed = Get-ItemProperty $uninstallKeys -ErrorAction SilentlyContinue |
        Where-Object { $_.DisplayName -match '^Inno Setup (version )?(\d+)' -and [int]$Matches[2] -ge 6 -and $_.InstallLocation } |
        Sort-Object { [version](($_.DisplayVersion -replace '[^\d.].*$', '') + '.0') } -Descending
    foreach ($entry in $installed) {
        $candidate = Join-Path $entry.InstallLocation "ISCC.exe"
        $script:isccTried += "$candidate（登錄檔：$($entry.DisplayName)）"
        if (Test-Path $candidate) { return $candidate }
    }

    foreach ($root in $env:ProgramFiles, ${env:ProgramFiles(x86)}) {
        foreach ($major in 7, 6) {
            $candidate = Join-Path $root "Inno Setup $major\ISCC.exe"
            $script:isccTried += $candidate
            if (Test-Path $candidate) { return $candidate }
        }
    }
    return $null
}

Write-Host "==> Inno Setup 產生安裝精靈"
$isccPath = Find-InnoSetup
if (-not $isccPath) {
    $tried = ($script:isccTried | ForEach-Object { "  $_" }) -join "`n"
    throw "找不到 Inno Setup（6 以上）的 ISCC.exe，請先安裝 Inno Setup。已嘗試：`n$tried"
}
Write-Host "    使用 $isccPath"
& $isccPath packaging\installer.iss
if ($LASTEXITCODE -ne 0) { throw "Inno Setup 失敗" }

Write-Host "==> 完成：dist\CubeSolver-Setup.exe"
