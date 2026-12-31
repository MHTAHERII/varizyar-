# One-Click Local Demo Launcher for VarizYar (Windows PowerShell)
# Starts Backend (port 8000) and Frontend (port 3000) with seeded Demo Account.

param(
    [switch]$UsePostgres
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $RepoRoot "backend"
$FrontendDir = Join-Path $RepoRoot "frontend"

Write-Host "=== VarizYar Demo Launcher ===" -ForegroundColor Green

if ($UsePostgres) {
    Write-Host "[1/4] Starting PostgreSQL via Docker Compose..." -ForegroundColor Cyan
    Push-Location $RepoRoot
    docker compose up -d db
    Pop-Location
    $DbUrl = "postgresql+psycopg://varizyar:varizyar_dev_pass@localhost:5432/varizyar"
} else {
    $DemoDb = Join-Path $BackendDir "varizyar_demo.db"
    $DbUrl = "sqlite:///$($DemoDb -replace '\\', '/')"
    Write-Host "[1/4] Using fast local SQLite demo DB: $DemoDb" -ForegroundColor Cyan
}

$env:DATABASE_URL = $DbUrl
$env:APP_ENV = "development"

Write-Host "[2/4] Running Alembic migrations and seeding Demo Account..." -ForegroundColor Cyan
Push-Location $BackendDir
& .\.venv\Scripts\alembic.exe upgrade head
& .\.venv\Scripts\python.exe -m app.scripts.seed_demo
Pop-Location

Write-Host "[3/4] Starting FastAPI Backend on http://localhost:8000 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "`$env:DATABASE_URL='$DbUrl'; Set-Location '$BackendDir'; .\.venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8000"
)

Write-Host "[4/4] Starting Next.js Dashboard on http://localhost:3000 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "`$env:NEXT_PUBLIC_API_URL='http://localhost:8000'; Set-Location '$FrontendDir'; npm run dev"
)

Write-Host ""
Write-Host "Ready! Open http://localhost:3000/login and click 'پر کردن سریع اطلاعات حساب دمو'." -ForegroundColor Green
Write-Host "Demo Mobile: 09120000000 | Password: Demo1234!" -ForegroundColor Yellow
Write-Host "API Docs (Swagger): http://localhost:8000/docs" -ForegroundColor Yellow
