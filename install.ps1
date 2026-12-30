# Boost GX6 1.3.0 installer for Windows (formerly GX6 Turbo — same app,
# new name; command gx6-turbo and install paths unchanged) —
# user-space only, no admin, deletes nothing.
# Created by GeniusX6 (Adhip Pandey).
#
# Works both ways:
#   powershell -ExecutionPolicy Bypass -File .\install.ps1   (cloned repo)
#   irm https://raw.githubusercontent.com/Geniusx6techtips/gx6-turbo/main/install.ps1 | iex
# Safe to re-run: it just refreshes the same files and the launcher.
$ErrorActionPreference = "Stop"
$Version = "1.3.0"

$Raw  = "https://raw.githubusercontent.com/Geniusx6techtips/gx6-turbo/main"
$Src  = $PSScriptRoot
$Dest = Join-Path $env:LOCALAPPDATA "GX6\Turbo"
$Bin  = Join-Path $Dest "bin"
New-Item -ItemType Directory -Force -Path $Dest, $Bin | Out-Null

foreach ($f in @("gx6_turbo.py", "README.md", "CHANGELOG.md")) {
    $local = if ($Src) { Join-Path $Src $f } else { $null }
    if ($local -and (Test-Path $local)) {
        Copy-Item $local $Dest -Force
    } else {
        Write-Host "Downloading $f ..."
        Invoke-WebRequest -UseBasicParsing "$Raw/$f" -OutFile (Join-Path $Dest $f)
    }
}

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

Write-Host "Boost GX6 $Version installed (formerly GX6 Turbo; command unchanged): $Shim"
Write-Host "Try (in a new PowerShell window):"
Write-Host "  gx6-turbo gui        (desktop window)"
Write-Host "  gx6-turbo explain"
Write-Host "  gx6-turbo about"
Write-Host "  gx6-turbo check-update"
Write-Host "  gx6-turbo profile"
Write-Host "  gx6-turbo plan --model qwen3:30b-a3b"
