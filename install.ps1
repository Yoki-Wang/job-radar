# job-radar 一键安装（Windows PowerShell）
# 用法：powershell -ExecutionPolicy Bypass -File .\install.ps1 -Platform workbuddy
param(
    [ValidateSet("auto", "all", "workbuddy", "qwen", "doubao")]
    [string]$Platform = "auto",
    [string]$TargetDir = "",
    [string]$Home = "",
    [switch]$Force,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path

$py = $null
foreach ($cand in @("python", "py", "python3")) {
    $cmd = Get-Command $cand -ErrorAction SilentlyContinue
    if ($null -ne $cmd) {
        $ver = & $cand -c "import sys; print(sys.version_info[0]*100+sys.version_info[1])" 2>$null
        if ($ver -and [int]$ver -ge 309) { $py = $cand; break }
    }
}

if ($null -eq $py) {
    Write-Error "需要 Python 3.9+，请先安装：https://www.python.org/downloads/"
    exit 1
}

$argv = @("$here\install.py", "--platform", $Platform)
if ($TargetDir -ne "") { $argv += @("--target-dir", $TargetDir) }
if ($Home -ne "") { $argv += @("--home", $Home) }
if ($Force) { $argv += "--force" }
if ($DryRun) { $argv += "--dry-run" }

& $py @argv
exit $LASTEXITCODE
