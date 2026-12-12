<#
.SYNOPSIS
    Starts both the Karnatik Organics FastAPI backend (127.0.0.1:8000) and Vite React frontend (localhost:5173)
    in a single PowerShell command, syncing database schema migrations first when reachable.
#>

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $Root 'backend'
$FrontendDir = Join-Path $Root 'frontend'
$PythonExe = Join-Path $BackendDir '.venv\Scripts\python.exe'
$EnvFile = Join-Path $BackendDir '.env'

if (-not (Test-Path $EnvFile)) {
    Write-Error "Missing backend/.env. Run: Copy-Item .env.example backend/.env and configure DATABASE_URL + SECRET_KEY."
}
if (-not (Test-Path $PythonExe)) {
    Write-Error "Missing backend/.venv. Create it with: cd backend; python -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r requirements.txt"
}

Write-Host "Checking database schema & seed..." -ForegroundColor Cyan
Push-Location $BackendDir
try {
    & $PythonExe scripts\sync_schema_and_seed.py
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "Database sync reported exit code $LASTEXITCODE. Ensure MySQL (XAMPP port 3306) or PostgreSQL (port 5432) is running!"
    }
} finally {
    Pop-Location
}

Write-Host "Starting FastAPI backend on http://127.0.0.1:8000 ..." -ForegroundColor Green
$BackendProc = Start-Process -FilePath $PythonExe `
    -ArgumentList '-m', 'uvicorn', 'app.main:app', '--reload', '--host', '127.0.0.1', '--port', '8000' `
    -WorkingDirectory $BackendDir `
    -PassThru

try {
    # Wait briefly for port 8000 before opening Vite dev server
    for ($i = 0; $i -lt 20; $i++) {
        Start-Sleep -Milliseconds 500
        try {
            $resp = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/api/v1/health' -UseBasicParsing -TimeoutSec 2
            if ($resp.StatusCode -eq 200) { break }
        } catch {
            # still booting
        }
    }

    Write-Host "Starting Vite frontend on http://localhost:5173 (press Ctrl+C to stop both servers)..." -ForegroundColor Green
    Push-Location $FrontendDir
    try {
        npm run dev
    } finally {
        Pop-Location
    }
} finally {
    if ($BackendProc -and -not $BackendProc.HasExited) {
        Write-Host "`nStopping FastAPI backend..." -ForegroundColor Yellow
        Stop-Process -Id $BackendProc.Id -Force -ErrorAction SilentlyContinue
    }
}
