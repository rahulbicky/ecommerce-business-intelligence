<#
.SYNOPSIS
    Starts the FastAPI backend (port 8000) and React Vite frontend (port 5173)
    for the AI-Powered E-Commerce Intelligence Platform on Windows, and verifies
    both servers are reachable before reporting success.
.DESCRIPTION
    Run from the repository root:
        .\scripts\start_app.ps1
#>

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$PythonExe = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$FrontendDir = Join-Path $RepoRoot "frontend"
$LogsDir = Join-Path $RepoRoot "logs"

if (-not (Test-Path $PythonExe)) {
    Write-Error "Virtual environment not found at $PythonExe. Create .venv and install requirements.txt first."
}
if (-not (Test-Path $LogsDir)) {
    New-Item -ItemType Directory -Path $LogsDir | Out-Null
}

function Test-HttpReady {
    param([string]$Url)
    try {
        $resp = Invoke-WebRequest -UseBasicParsing -Uri $Url -TimeoutSec 2
        return ($resp.StatusCode -eq 200)
    } catch {
        return $false
    }
}

$backendOut = Join-Path $LogsDir "backend_stdout.log"
$backendErr = Join-Path $LogsDir "backend_stderr.log"
$frontendOut = Join-Path $LogsDir "frontend_stdout.log"
$frontendErr = Join-Path $LogsDir "frontend_stderr.log"

# Stop only verified project-owned processes listening on ports 8000 or 5173
Get-NetTCPConnection -LocalPort 8000, 5173 -State Listen -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty OwningProcess -Unique |
    ForEach-Object {
        $procInfo = Get-CimInstance Win32_Process -Filter "ProcessId = $_" -ErrorAction SilentlyContinue
        if ($procInfo -and ($procInfo.CommandLine -match "backend\.main:app|ecommerce-sql-analytics|vite")) {
            Write-Host "Stopping existing project process PID $_ on port 8000/5173..." -ForegroundColor Yellow
            Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue
        } else {
            Write-Warning "Port 8000/5173 is in use by non-project PID $_. Please free the port before starting."
        }
    }
Start-Sleep -Milliseconds 500

Write-Host "Starting FastAPI backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
$backendProc = Start-Process -FilePath $PythonExe `
    -ArgumentList "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory $RepoRoot `
    -RedirectStandardOutput $backendOut `
    -RedirectStandardError $backendErr `
    -WindowStyle Hidden `
    -PassThru

Write-Host "Starting React Vite frontend on http://127.0.0.1:5173 ..." -ForegroundColor Cyan
$frontendProc = Start-Process -FilePath "cmd.exe" `
    -ArgumentList "/c", "npm run dev -- --host 127.0.0.1 --port 5173" `
    -WorkingDirectory $FrontendDir `
    -RedirectStandardOutput $frontendOut `
    -RedirectStandardError $frontendErr `
    -WindowStyle Hidden `
    -PassThru

$deadline = (Get-Date).AddSeconds(30)
$backendReady = $false
$frontendReady = $false

while ((Get-Date) -lt $deadline) {
    if ($backendProc.HasExited) {
        Write-Host "FastAPI backend exited unexpectedly (code $($backendProc.ExitCode))." -ForegroundColor Red
        if (Test-Path $backendErr) { Get-Content $backendErr -Tail 20 }
        if (-not $frontendProc.HasExited) { Stop-Process -Id $frontendProc.Id -Force -ErrorAction SilentlyContinue }
        exit 1
    }
    if ($frontendProc.HasExited) {
        Write-Host "React frontend exited unexpectedly (code $($frontendProc.ExitCode))." -ForegroundColor Red
        if (Test-Path $frontendErr) { Get-Content $frontendErr -Tail 20 }
        if (-not $backendProc.HasExited) { Stop-Process -Id $backendProc.Id -Force -ErrorAction SilentlyContinue }
        exit 1
    }

    if (-not $backendReady) {
        $backendReady = Test-HttpReady "http://127.0.0.1:8000/api/v1/health"
    }
    if (-not $frontendReady) {
        $frontendReady = Test-HttpReady "http://127.0.0.1:5173"
    }
    if ($backendReady -and $frontendReady) {
        break
    }
    Start-Sleep -Milliseconds 500
}

if (-not ($backendReady -and $frontendReady)) {
    Write-Host "Timed out waiting for servers. Check logs in $LogsDir." -ForegroundColor Red
    Stop-Process -Id $backendProc.Id, $frontendProc.Id -Force -ErrorAction SilentlyContinue
    exit 1
}

Write-Host ""
Write-Host "Application started and verified!" -ForegroundColor Green
Write-Host "  React Dashboard : http://127.0.0.1:5173"
Write-Host "  FastAPI Swagger : http://127.0.0.1:8000/docs"
Write-Host "  Health Endpoint : http://127.0.0.1:8000/api/v1/health"
Write-Host "  Backend PID     : $($backendProc.Id)"
Write-Host "  Frontend PID    : $($frontendProc.Id)"
Write-Host "  Logs Directory  : $LogsDir"
Write-Host ""
Write-Host "To stop both processes, run:" -ForegroundColor Yellow
Write-Host "  Stop-Process -Id $($backendProc.Id), $($frontendProc.Id) -Force"
