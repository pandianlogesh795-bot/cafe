# Brew & Bite - Quick Start Script (Windows PowerShell)
# Usage: .\run.ps1
$ErrorActionPreference = "Stop"

$py = Join-Path $PSScriptRoot "venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "Creating virtual environment..." -ForegroundColor Yellow
    python -m venv venv
    & $py -m pip install -r requirements.txt
}

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example - fill in your DB_PASSWORD and Google OAuth keys." -ForegroundColor Yellow
}

Write-Host "Running migrations..." -ForegroundColor Cyan
& $py manage.py migrate

Write-Host "Ensuring Site domain is 127.0.0.1:8000..." -ForegroundColor Cyan
& $py manage.py shell -c "from django.contrib.sites.models import Site; Site.objects.update_or_create(id=1, defaults={'domain': '127.0.0.1:8000', 'name': 'Brew & Bite'})"

Write-Host "Seeding menu and today's specials..." -ForegroundColor Cyan
& $py manage.py seed_menu

Write-Host ""
Write-Host "Starting Brew & Bite at http://127.0.0.1:8000" -ForegroundColor Green
& $py manage.py runserver 127.0.0.1:8000
