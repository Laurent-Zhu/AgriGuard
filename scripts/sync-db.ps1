<#
.SYNOPSIS
    Initialize or synchronize the local AgriGuard database.

.DESCRIPTION
    Steps:
      1. Detect a usable Python runtime
      2. Optionally check the MySQL service
      3. Run backend/sync_db.py

    Safe to run repeatedly. Existing data is preserved unless -Reset is used.

.PARAMETER Reset
    Drop and recreate the database.

.PARAMETER SkipMysql
    Skip MySQL service status checks.
#>

param(
    [switch]$Reset,
    [switch]$SkipMysql
)

$ErrorActionPreference = "Stop"

function Write-Step { param($m) Write-Host ""; Write-Host "==> $m" -ForegroundColor Cyan }
function Write-Ok   { param($m) Write-Host "  OK   $m" -ForegroundColor Green }
function Write-Warn { param($m) Write-Host "  WARN $m" -ForegroundColor Yellow }
function Write-Fail { param($m) Write-Host "  FAIL $m" -ForegroundColor Red }

$ProjectRoot = Resolve-Path (Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) "..")
$BackendDir = Join-Path $ProjectRoot "backend"
$SyncScript = Join-Path $BackendDir "sync_db.py"

Write-Step "Detecting Python environment"

$Python = $null
$venvPath = Join-Path $BackendDir "venv\Scripts\python.exe"

if (Test-Path $venvPath) {
    $Python = $venvPath
    Write-Ok "Using backend virtual environment: $Python"
}

if (-not $Python) {
    $sysCmd = Get-Command python -ErrorAction SilentlyContinue
    if ($sysCmd) {
        $Python = $sysCmd.Source
        Write-Warn "Using system python: $Python"
    }
}

if (-not $Python) {
    Write-Fail "No Python runtime found. Run .\scripts\setup-dev.ps1 first."
    exit 1
}

& $Python --version

if (-not $SkipMysql) {
    Write-Step "Checking MySQL service"

    $svc = Get-Service -ErrorAction SilentlyContinue |
        Where-Object { $_.DisplayName -like "*MySQL*" -or $_.Name -like "*mysql*" } |
        Select-Object -First 1

    if (-not $svc) {
        Write-Warn "No MySQL service found. This is fine if you use Docker or manual startup."
    } elseif ($svc.Status -eq "Running") {
        Write-Ok "MySQL service is running ($($svc.Name))"
    } else {
        Write-Warn "MySQL service ($($svc.Name)) is stopped. Trying to start it..."
        try {
            Start-Service $svc.Name
            Start-Sleep -Seconds 3
            Write-Ok "MySQL service started"
        } catch {
            Write-Fail "Could not start MySQL service automatically"
            Write-Host "  Start it manually and rerun this script." -ForegroundColor Gray
            exit 1
        }
    }
}

Write-Step "Running database sync"

if ($Reset) {
    & $Python $SyncScript "--reset"
} else {
    & $Python $SyncScript
}

if ($LASTEXITCODE -ne 0) {
    Write-Fail "Database sync failed"
    exit 1
}
