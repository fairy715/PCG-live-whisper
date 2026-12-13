<#
.SYNOPSIS
    PCG 集團版：離線安裝執行環境（由 Setup.exe 呼叫，也可以手動執行修復）
.DESCRIPTION
    從離線資源包（build_bundle.py 產生的 PCG-offline 資料夾）安裝 Python、套件、模型、ffmpeg，
    全程不連網、不需要系統管理員、不寫登錄檔、不影響電腦上其他 Python。
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File pcg-install.ps1 -AppDir D:\PCG-live-whisper -Bundle E:\PCG-offline
#>
param(
    [Parameter(Mandatory = $true)][string]$AppDir,
    [Parameter(Mandatory = $true)][string]$Bundle
)
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$logDir = Join-Path $AppDir "group_data"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$log = Join-Path $logDir "install.log"
function Log($msg) {
    $line = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $msg
    Write-Host $line
    Add-Content -Path $log -Value $line -Encoding UTF8
}
function Fail($msg) { Log "[錯誤] $msg"; exit 1 }
# 任何沒預料到的例外：把原因與行號寫進安裝紀錄（安裝程式是隱藏視窗執行，沒寫下來就什麼都看不到）
trap {
    Log ("[錯誤] {0}（第 {1} 行：{2}）" -f $_.Exception.Message, $_.InvocationInfo.ScriptLineNumber, $_.InvocationInfo.Line.Trim())
    exit 1
}
# 執行 python／pip：只看結束代碼判斷成敗。Windows PowerShell 5.1 在 ErrorActionPreference=Stop 時，
# 會把程式寫到 stderr 的「警告」（例如 pip 的「Scripts 不在 PATH」）當成致命錯誤而中斷（2026-11-04 GitHub Actions 實測）
function Invoke-Py([string[]]$PyArgs) {
    $old = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        & $script:py @PyArgs 2>&1 | ForEach-Object { "$_" } | Out-File -Append -Encoding UTF8 $log
        return $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $old
    }
}
# 安裝畫面的進度（Setup.exe 每秒讀一次）：「第幾步 共幾步 已裝幾個套件 套件總數」，只用 ASCII
$progress = Join-Path $logDir "install-progress.txt"
function Set-Progress([int]$Step, [int]$Done = 0, [int]$Total = 0) {
    try { [System.IO.File]::WriteAllText($progress, "$Step 4 $Done $Total") } catch { }
}
# 裝套件最久（防毒軟體逐一掃描上萬個小檔案時更久）：pip 在背景跑，每 2 秒數一次裝好幾個套件
# （site-packages 裡的 *.dist-info 資料夾，每個套件裝完才會出現），讓安裝畫面看得到進度
function Invoke-PyProgress([string[]]$PyArgs, [string]$Site, [int]$Total) {
    $quoted = ($PyArgs | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }) -join ' '
    $out = Join-Path $logDir "pip-out.tmp"
    $err = Join-Path $logDir "pip-err.tmp"
    $count = { @(Get-ChildItem $Site -Directory -Filter "*.dist-info" -ErrorAction SilentlyContinue).Count }
    $base = & $count
    $p = Start-Process -FilePath $script:py -ArgumentList $quoted -NoNewWindow -PassThru `
        -RedirectStandardOutput $out -RedirectStandardError $err
    $null = $p.Handle                 # 先取 Handle，結束後才讀得到 ExitCode（PowerShell 5.1 的已知問題）
    while (-not $p.HasExited) {
        Set-Progress 2 ([Math]::Max(0, [Math]::Min((& $count) - $base, $Total))) $Total
        Start-Sleep -Seconds 2
    }
    $p.WaitForExit()
    foreach ($f in @($out, $err)) {
        if (Test-Path $f) {
            Get-Content $f -Encoding UTF8 | Out-File -Append -Encoding UTF8 $log
            Remove-Item $f -ErrorAction SilentlyContinue
        }
    }
    return $p.ExitCode
}
function Copy-Tree($src, $dst) {
    New-Item -ItemType Directory -Force -Path $dst | Out-Null
    & robocopy $src $dst /E /NFL /NDL /NJH /NJS /NP /R:2 /W:2 | Out-Null
    if ($LASTEXITCODE -ge 8) { Fail "複製失敗：$src → $dst（robocopy $LASTEXITCODE）" }
    $global:LASTEXITCODE = 0
}

Log "=== 靈咕會議翻譯 離線安裝開始 ==="
Log "安裝位置：$AppDir"
Log "資源包：$Bundle"

# 1. 檢查資源包
$manifestPath = Join-Path $Bundle "manifest.json"
if (-not (Test-Path $manifestPath)) { Fail "找不到離線資源包（$manifestPath）。請把 PCG-offline 資料夾放在 Setup.exe 旁邊" }
$manifest = Get-Content $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
Log ("資源包：{0}，Python {1}，辨識模型 {2}，共 {3} MB" -f $manifest.created, $manifest.python, ($manifest.whisper_models -join ","), $manifest.total_mb)
$reqHere = Join-Path $AppDir "group\windows\requirements-cpu.txt"
if (Test-Path $reqHere) {
    # 比對前統一換行（Windows 的 git 會把 LF 換成 CRLF，內容一樣卻會被當成不同）
    $text = [System.IO.File]::ReadAllText($reqHere).Replace("`r`n", "`n")
    $bytes = (New-Object System.Text.UTF8Encoding($false)).GetBytes($text)
    $sha = -join ([System.Security.Cryptography.SHA256]::Create().ComputeHash($bytes) | ForEach-Object { $_.ToString("x2") })
    if ($sha -ne $manifest.requirements_sha256) {
        Log "[注意] 資源包的套件清單與這一版程式不同（資源包可能太舊）。照資源包安裝，若功能不正常請 IT 重新製作資源包"
    }
}

# 2. Python（NuGet 免安裝版：解壓縮即可，不寫登錄檔）
Set-Progress 1
$pyDir = Join-Path $AppDir "python"
$py = Join-Path $pyDir "python.exe"
$script:py = $py
$nupkg = Get-ChildItem (Join-Path $Bundle "python") -Filter "python-*.nupkg" | Select-Object -First 1
if (-not $nupkg) { Fail "資源包裡沒有 Python（python\python-*.nupkg）" }
$wantVer = $manifest.python
$haveVer = ""
if (Test-Path $py) {
    $ErrorActionPreference = "Continue"
    $haveVer = "" + (& $py -c "import platform;print(platform.python_version())" 2>$null)
    $ErrorActionPreference = "Stop"
}
if ($haveVer -ne $wantVer) {
    Log "安裝 Python $wantVer ..."
    # 解壓縮用的暫存資料夾放在安裝資料夾裡，不用 %TEMP%：
    # 2026-11-13 同仁電腦的 %TEMP% 是短檔名（C:\Users\JO0A77~1.HUN\…，使用者資料夾名稱有「.」），
    # Windows PowerShell 5.1 的 Remove-Item -Recurse 在這種路徑會丟出「An object at the specified path … does not exist」，
    # 連 -ErrorAction SilentlyContinue 都擋不住，Python 已經裝好了卻整個安裝失敗
    $tmp = Join-Path $logDir ("tmp-py-" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Force -Path $tmp | Out-Null
    $zip = Join-Path $tmp "python.zip"
    Copy-Item $nupkg.FullName $zip
    # 不用 Expand-Archive：2026-11-18 發布流程（從 PowerShell 7 啟動安裝程式）在新的 Windows 映像檔上失敗，
    # 「Cannot find an overload for ExtractToDirectory and the argument count: 3」——Windows PowerShell 5.1 載到
    # PowerShell 7 那一份 Archive 模組（PSModulePath 被繼承）。直接用 .NET 解壓縮，兩種 PowerShell 都一樣；
    # $tmp 是剛建立的空資料夾，不會有同名檔案
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [System.IO.Compression.ZipFile]::ExtractToDirectory($zip, $tmp)
    if (Test-Path $pyDir) { Remove-Item $pyDir -Recurse -Force }
    Copy-Tree (Join-Path $tmp "tools") $pyDir
    # 清暫存：刪不掉也不影響安裝（只記一行）
    try { [System.IO.Directory]::Delete($tmp, $true) } catch { Log "[注意] 暫存資料夾沒有刪掉（不影響使用）：$tmp" }
} else {
    Log "Python $haveVer 已安裝"
}
if (-not (Test-Path $py)) { Fail "Python 安裝失敗（找不到 $py）" }

# 3. 套件（--no-index：只從資源包裝，不連網）
Log "安裝套件（約 2～5 分鐘）..."
Set-Progress 2
$env:PIP_DISABLE_PIP_VERSION_CHECK = "1"
$env:PYTHONUTF8 = "1"
if ((Invoke-Py @("-m", "ensurepip", "--default-pip")) -ne 0) { Fail "pip 安裝失敗（詳見 $log）" }
$wheels = Join-Path $Bundle "wheels"
$lock = Join-Path $Bundle "requirements-lock.txt"
$pipArgs = @("-m", "pip", "install", "--no-index", "--find-links", $wheels, "--no-warn-script-location", "--disable-pip-version-check")
if ((Invoke-Py ($pipArgs + @("--upgrade", "pip"))) -ne 0) { Log "[注意] pip 更新失敗，沿用 Python 內建的版本" }
$wheelCount = @(Get-ChildItem $wheels -Filter "*.whl" -ErrorAction SilentlyContinue).Count
$site = Join-Path $pyDir "Lib\site-packages"
if ((Invoke-PyProgress ($pipArgs + @("-r", $lock)) $site $wheelCount) -ne 0) { Fail "套件安裝失敗（詳見 $log）" }
if ((Invoke-Py ($pipArgs + @("--no-deps", "resemblyzer"))) -ne 0) { Fail "resemblyzer 安裝失敗（詳見 $log）" }

# 4. 模型與 ffmpeg
Log "複製模型與工具..."
Set-Progress 3
Copy-Tree (Join-Path $Bundle "models") (Join-Path $AppDir "models")
Copy-Tree (Join-Path $Bundle "hf_cache") (Join-Path $AppDir "hf_cache")
# 蓋掉 0.11.0 以前的版本時，舊版多裝的一份語音辨識模型（hf_cache\blobs）還在：刪掉（刪不掉不算錯誤）
$null = Invoke-Py @((Join-Path $AppDir "group\windows\hf_dedup.py"), (Join-Path $AppDir "hf_cache"))
Copy-Tree (Join-Path $Bundle "tools") (Join-Path $AppDir "tools")

# 5. 設定檔：沒有才建立；已經有的（重新安裝、更新）保留 IT 的設定
$cfgPath = Join-Path $AppDir "config.json"
if (-not (Test-Path $cfgPath)) {
    $cfg = @{ pcg_simple = @{ backend = "local"; local_live_model = "small"; local_file_model = "small"; diarize = $false } }
    [System.IO.File]::WriteAllText($cfgPath, ($cfg | ConvertTo-Json -Depth 5), (New-Object System.Text.UTF8Encoding($false)))
    Log "建立設定檔（本機模式）"
} else {
    Log "保留既有設定檔"
}

# 6. 自我檢查：套件載得起來、模型在、翻譯跑得動
Log "自我檢查..."
Set-Progress 4
$env:HF_HUB_CACHE = Join-Path $AppDir "hf_cache"
$env:HF_HUB_OFFLINE = "1"
$env:PATH = (Join-Path $AppDir "tools\ffmpeg\bin") + ";" + $env:PATH
if ((Invoke-Py @((Join-Path $AppDir "group\windows\selftest.py"), "--quick")) -ne 0) { Fail "自我檢查沒有通過（詳見 $log）" }
Remove-Item $progress -ErrorAction SilentlyContinue
Log "=== 安裝完成 ==="
exit 0
