# GX6 Turbo installer for Windows — user-space only, no admin, deletes nothing.
# Created by GeniusX6 (Adhip Pandey).
$ErrorActionPreference = "Stop"

$Src  = $PSScriptRoot
$Dest = Join-Path $env:LOCALAPPDATA "GX6\Turbo"
$Bin  = Join-Path $Dest "bin"
New-Item -ItemType Directory -Force -Path $Dest, $Bin | Out-Null

Copy-Item (Join-Path $Src "gx6_turbo.py") $Dest -Force
Copy-Item (Join-Path $Src "README.md") $Dest -Force

# Find Python: prefer the py launcher, fall back to python on PATH.
$Python = $null
if (Get-Command py -ErrorAction SilentlyContinue) { $Python = "py" }
elseif (Get-Command python -ErrorAction SilentlyContinue) { $Python = "python" }
if (-not $Python) {
    Write-Host "Python 3.10+ not found. Install it from https://www.python.org/downloads/ (tick 'Add python.exe to PATH'), then re-run this script."
    exit 1
}

# Shim so `gx6-turbo` works from any terminal.
$Shim = Join-Path $Bin "gx6-turbo.cmd"
Set-Content -Path $Shim -Encoding ASCII -Value @"
@echo off
$Python "$Dest\gx6_turbo.py" %*
"@

# Add bin folder to the *user* PATH (no admin needed) if not already there.
$UserPath = [Environment]::GetEnvironmentVariable("Path", "User")
if ($UserPath -notlike "*$Bin*") {
    [Environment]::SetEnvironmentVariable("Path", "$UserPath;$Bin", "User")
    Write-Host "Added $Bin to your user PATH. Open a NEW terminal for it to take effect."
}

Write-Host "GX6 Turbo installed: $Shim"
Write-Host "Try (in a new PowerShell window):"
Write-Host "  gx6-turbo explain"
Write-Host "  gx6-turbo profile"
Write-Host "  gx6-turbo plan --model qwen3:30b-a3b"
