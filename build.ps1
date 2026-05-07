$ErrorActionPreference = "Stop"

Set-Location $PSScriptRoot

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "Creating local virtual environment..."
    python -m venv .venv
}

$Python = ".venv\Scripts\python.exe"

Write-Host "Installing dependencies..."
& $Python -m pip install --upgrade pip
& $Python -m pip install -r requirements.txt

Write-Host "Building portable Windows executable..."
& $Python -m PyInstaller `
    --noconfirm `
    --clean `
    --onefile `
    --windowed `
    --name "PhotoScan Rectifier" `
    --add-data "assets;assets" `
    main.py

Write-Host ""
Write-Host "Build complete."
Write-Host "Portable EXE:"
Write-Host (Resolve-Path ".\dist\PhotoScan Rectifier.exe")
