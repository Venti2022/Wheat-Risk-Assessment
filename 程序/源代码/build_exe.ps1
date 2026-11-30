# Build script: PyInstaller onedir (folder build, no temp extraction to C:)
# Output: <DistPath>\三国小麦预测系统\ (exe + _internal)
param(
    [string]$Python = "python",
    [string]$DistPath = ""
)

$ErrorActionPreference = "Stop"
$source = Split-Path -Parent $MyInvocation.MyCommand.Path
$program = Split-Path -Parent $source
Set-Location $source

if (-not $DistPath) {
    $DistPath = Join-Path $program "发布"
}

if (-not (Test-Path "assets\app.ico")) {
    & $Python tools\make_icon.py
}

# PyInstaller logs to stderr; keep running so those logs do not abort the build.
$ErrorActionPreference = "Continue"
$env:PYINSTALLER_CONFIG_DIR = Join-Path $program ".tmp\pyinstaller"
New-Item -ItemType Directory -Force $env:PYINSTALLER_CONFIG_DIR | Out-Null

# ASCII name here; tools/finalize_release.py renames it to Chinese with UTF-8 safe code.
& $Python -m PyInstaller --noconfirm --clean --onedir --windowed `
    --name "WheatForecast" `
    --icon "$source\assets\app.ico" `
    --add-data "$source\app\data;app\data" `
    --distpath "$DistPath" `
    --workpath "$program\.tmp\build" `
    --specpath "$program\.tmp" `
    run.py 2>&1 | Write-Host
$buildCode = $LASTEXITCODE
if ($buildCode -ne 0) {
    throw "PyInstaller failed with exit code $buildCode"
}

& $Python tools\finalize_release.py "$DistPath"
if ($LASTEXITCODE -ne 0) {
    throw "finalize_release failed with exit code $LASTEXITCODE"
}
