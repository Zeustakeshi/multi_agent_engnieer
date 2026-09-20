# Run both backend and frontend together
# Usage: .\run_all.ps1

$ErrorActionPreference = "Stop"
$projectRoot = $PWD.Path

Write-Host "======================================" -ForegroundColor Cyan
Write-Host "  Multi-Agent Website - Starting..." -ForegroundColor Cyan
Write-Host "======================================" -ForegroundColor Cyan

# Start Frontend
Write-Host "`n[1/2] Starting Frontend (port 5173)..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$projectRoot\web_ui'; npm run dev" -WindowStyle Normal

# Start Backend
Write-Host "[2/2] Starting Backend (port 8000)..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$projectRoot'; `$env:PYTHONPATH='.'; `$env:NO_COLOR='1'; uvicorn 'backend.main:app' --host 0.0.0.0 --port 8000 --reload" -WindowStyle Normal

Write-Host "`n======================================" -ForegroundColor Green
Write-Host "  Services are starting!" -ForegroundColor Green
Write-Host "  Frontend: http://localhost:5173" -ForegroundColor White
Write-Host "  Backend:  http://localhost:8000" -ForegroundColor White
Write-Host "======================================" -ForegroundColor Green
Write-Host ""
Write-Host "Open http://localhost:5173 to use the app." -ForegroundColor White
Write-Host "Press Ctrl+C in each window to stop." -ForegroundColor Gray
