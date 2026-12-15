<#
.SYNOPSIS
Start the Local Model Reporter FastAPI server and compiled CFO Executive Portal.
#>
param(
    [string]$BindHost = "127.0.0.1",
    [int]$Port = 8000
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Push-Location $Root
try {
    $env:PYTHONPATH = Join-Path $Root "backend"
    & "backend\.venv\Scripts\python.exe" -m uvicorn app.main:app --app-dir backend --host $BindHost --port $Port
} finally {
    Pop-Location
}
