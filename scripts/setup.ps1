<#
.SYNOPSIS
One-command bootstrap for Local Model Reporter on Windows (creates backend/.venv, builds frontend/dist, creates .env).
#>
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Push-Location $Root
try {
    if (-not (Test-Path ".env") -and (Test-Path ".env.example")) {
        Copy-Item ".env.example" ".env"
        Write-Host "Created .env from .env.example" -ForegroundColor Cyan
    }

    New-Item -ItemType Directory -Force -Path "data\snapshots", "data\cache" | Out-Null

    if (Get-Command uv -ErrorAction SilentlyContinue) {
        if (-not (Test-Path "backend\.venv")) {
            uv venv backend\.venv --python 3.12
        }
        uv pip install --python backend\.venv\Scripts\python.exe -r backend\requirements.txt
    } else {
        if (-not (Test-Path "backend\.venv")) {
            python -m venv backend\.venv
        }
        backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
    }

    Push-Location frontend
    try {
        npm.cmd install
        npm.cmd run build
    } finally {
        Pop-Location
    }

    Write-Host "`nSetup complete. Start the server with: .\scripts\run.ps1" -ForegroundColor Green
} finally {
    Pop-Location
}
