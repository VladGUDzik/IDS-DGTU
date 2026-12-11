# Сборка IDS-Console.exe (onedir) с xgboost.dll
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot\..

Write-Host "==> pip install build deps"
python -m pip install --upgrade pip pyinstaller
python -m pip install -r requirements.txt

Write-Host "==> PyInstaller"
python -m PyInstaller --noconfirm --clean IDS-Console.spec

$dist = Join-Path (Get-Location) "dist\IDS-Console"
Write-Host ""
Write-Host "Готово: $dist\IDS-Console.exe"
Write-Host "Скопируйте рядом с exe при необходимости:"
Write-Host "  - artifacts\ (модель после обучения)"
Write-Host "  - data\UNSW-NB15\ (опционально)"
