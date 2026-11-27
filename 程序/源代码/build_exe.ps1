# 一键打包：PyInstaller onedir（文件夹版，启动不往 C 盘解压临时文件）
# 产物：程序\发布\三国小麦预测系统\（内含 exe 与 _internal）
param(
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
$source = Split-Path -Parent $MyInvocation.MyCommand.Path
$program = Split-Path -Parent $source
Set-Location $source

if (-not (Test-Path "assets\app.ico")) {
    & $Python tools\make_icon.py
}

# 构建缓存也放在项目内，避免在 C 盘用户目录留下文件
$env:PYINSTALLER_CONFIG_DIR = Join-Path $program ".tmp\pyinstaller"
New-Item -ItemType Directory -Force $env:PYINSTALLER_CONFIG_DIR | Out-Null

& $Python -m PyInstaller --noconfirm --clean --onedir --windowed `
    --name "三国小麦预测系统" `
    --icon "$source\assets\app.ico" `
    --add-data "$source\app\data;app\data" `
    --distpath "$program\发布" `
    --workpath "$program\.tmp\build" `
    --specpath "$program\.tmp" `
    run.py

$release = "$program\发布\三国小麦预测系统"
if (Test-Path "$release\三国小麦预测系统.exe") {
    # 发布版比源码版多一层目录，数据指针要写 ..\..\用户数据（UTF-8 无 BOM）
    $enc = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText("$release\datadir.txt", "..\..\用户数据`n", $enc)
    Write-Host "built: $release\三国小麦预测系统.exe"
}
