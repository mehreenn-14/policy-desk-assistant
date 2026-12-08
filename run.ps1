<#
.SYNOPSIS
    Starts both the FastAPI backend and Streamlit frontend for Policy Desk Assistant.
.DESCRIPTION
    Single-command local Windows launcher for Northfield Institute's Policy Desk Assistant.
    Prefers the project virtual environment (.venv) if present, verifies backend health,
    launches Streamlit pointed at the backend URL, and stops both processes cleanly on exit.
#>

[CmdletBinding()]
param(
    [string]$BackendHost = $(if ($env:BACKEND_HOST) { $env:BACKEND_HOST } else { "127.0.0.1" }),
    [int]$BackendPort = $(if ($env:BACKEND_PORT) { [int]$env:BACKEND_PORT } else { 8000 }),
    [int]$StreamlitPort = $(if ($env:STREAMLIT_PORT) { [int]$env:STREAMLIT_PORT } else { 8501 })
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

# Resolve Python interpreter (prefer local .venv)
$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (Test-Path $VenvPython) {
    $PythonExe = $VenvPython
} else {
    $PythonCmd = Get-Command python -ErrorAction SilentlyContinue
    if (-not $PythonCmd) {
        Write-Error "Python was not found. Create a virtual environment (.venv) or ensure Python is on PATH."
        exit 1
    }
    $PythonExe = $PythonCmd.Source
    Write-Warning "Local .venv not found. Using system Python: $PythonExe"
}

# Verify required packages are importable
& $PythonExe -c "import fastapi, uvicorn, streamlit" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Error "Required packages (fastapi, uvicorn, streamlit) are missing. Run: pip install -r requirements.txt"
    exit 1
}

$BackendUrl = "http://${BackendHost}:${BackendPort}"
$HealthUrl = "${BackendUrl}/health"
$FrontendUrl = "http://localhost:${StreamlitPort}"

$env:BACKEND_URL = $BackendUrl
$env:PYTHONPATH = $ProjectRoot

$BackendProcess = $null
$FrontendProcess = $null

function Stop-ManagedProcess {
    param(
        [System.Diagnostics.Process]$Process,
        [string]$Name
    )
    if ($null -ne $Process -and -not $Process.HasExited) {
        Write-Host "Stopping $Name (PID $($Process.Id))..." -ForegroundColor Yellow
        try {
            Stop-Process -Id $Process.Id -Force -ErrorAction SilentlyContinue
            $Process.WaitForExit(3000) | Out-Null
        } catch {
            Write-Warning "Could not cleanly stop $Name (PID $($Process.Id)): $_"
        }
    }
}

Write-Host ""
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  Northfield Institute - Policy Desk Assistant" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "Python       : $PythonExe"
Write-Host "Backend API  : $BackendUrl"
Write-Host "Health Check : $HealthUrl"
Write-Host "Frontend UI  : $FrontendUrl"
Write-Host "----------------------------------------------------------"
Write-Host "Press Ctrl+C to stop both services." -ForegroundColor Gray
Write-Host ""

try {
    Write-Host "[1/2] Starting FastAPI backend..." -ForegroundColor Green
    $BackendProcess = Start-Process `
        -FilePath $PythonExe `
        -ArgumentList @("-m", "uvicorn", "app.backend.main:app", "--host", $BackendHost, "--port", "$BackendPort") `
        -WorkingDirectory $ProjectRoot `
        -NoNewWindow `
        -PassThru

    # Wait for backend health check
    $BackendReady = $false
    for ($i = 0; $i -lt 20; $i++) {
        if ($BackendProcess.HasExited) {
            throw "FastAPI backend exited unexpectedly with exit code $($BackendProcess.ExitCode)."
        }
        try {
            $resp = Invoke-RestMethod -Uri $HealthUrl -Method Get -TimeoutSec 2
            if ($resp.status -eq "ok") {
                $BackendReady = $true
                break
            }
        } catch {
            Start-Sleep -Milliseconds 500
        }
    }

    if (-not $BackendReady) {
        throw "FastAPI backend did not respond at $HealthUrl within the startup timeout."
    }
    Write-Host "FastAPI backend is healthy at $HealthUrl" -ForegroundColor Green

    Write-Host "[2/2] Starting Streamlit frontend..." -ForegroundColor Green
    $FrontendProcess = Start-Process `
        -FilePath $PythonExe `
        -ArgumentList @(
            "-m", "streamlit", "run", "app/frontend/streamlit_app.py",
            "--server.port", "$StreamlitPort",
            "--server.headless", "true",
            "--browser.gatherUsageStats", "false"
        ) `
        -WorkingDirectory $ProjectRoot `
        -NoNewWindow `
        -PassThru

    Start-Sleep -Seconds 2
    if ($FrontendProcess.HasExited) {
        throw "Streamlit frontend exited unexpectedly with exit code $($FrontendProcess.ExitCode)."
    }

    Write-Host "Streamlit frontend is running at $FrontendUrl" -ForegroundColor Green
    Write-Host ""

    # Keep script alive while both services run
    while (-not $BackendProcess.HasExited -and -not $FrontendProcess.HasExited) {
        Start-Sleep -Milliseconds 500
    }

    if ($BackendProcess.HasExited) {
        Write-Warning "FastAPI backend stopped unexpectedly (exit code $($BackendProcess.ExitCode))."
    }
    if ($FrontendProcess.HasExited) {
        Write-Warning "Streamlit frontend stopped unexpectedly (exit code $($FrontendProcess.ExitCode))."
    }
}
catch {
    Write-Error "Startup failed: $_"
    exit 1
}
finally {
    Write-Host ""
    Stop-ManagedProcess -Process $FrontendProcess -Name "Streamlit frontend"
    Stop-ManagedProcess -Process $BackendProcess -Name "FastAPI backend"
    Write-Host "All services stopped." -ForegroundColor Cyan
}
