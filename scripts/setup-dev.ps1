param(
    [switch]$SkipBackend,
    [switch]$SkipFrontend,
    [switch]$SkipMysqlCheck
)

$ErrorActionPreference = "Stop"

function Write-Step {
    param([string]$Message)
    Write-Host ""
    Write-Host "==> $Message" -ForegroundColor Cyan
}

function Write-Ok {
    param([string]$Message)
    Write-Host "OK  $Message" -ForegroundColor Green
}

function Write-Warn {
    param([string]$Message)
    Write-Host "WARN $Message" -ForegroundColor Yellow
}

function Assert-Command {
    param(
        [string]$Name,
        [string]$InstallHint
    )

    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        throw "$Name command not found. $InstallHint"
    }
}

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Resolve-Path (Join-Path $ScriptDir "..")
$BackendDir = Join-Path $ProjectRoot "backend"
$FrontendDir = Join-Path $ProjectRoot "frontend"
$VenvDir = Join-Path $BackendDir "venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
$VenvPip = Join-Path $VenvDir "Scripts\pip.exe"
$EnvExample = Join-Path $BackendDir ".env.example"
$EnvFile = Join-Path $BackendDir ".env"

Write-Step "Checking project directories"
if (-not (Test-Path $BackendDir)) {
    throw "backend directory not found: $BackendDir"
}
if (-not (Test-Path $FrontendDir)) {
    throw "frontend directory not found: $FrontendDir"
}
Write-Ok "Project root: $ProjectRoot"

Write-Step "Checking required commands"
Assert-Command "python" "Install Python 3.10 or 3.11 and add it to PATH."
Assert-Command "node" "Install Node.js LTS and add it to PATH."
Assert-Command "npm" "Install Node.js LTS. npm is bundled with Node.js."
if (-not $SkipMysqlCheck) {
    Assert-Command "mysql" "Install MySQL 8.0 and add MySQL Server bin directory to PATH."
}
Write-Ok "Required commands are available"

Write-Host ""
Write-Host "Versions:" -ForegroundColor Cyan
python --version
node --version
npm --version
if (-not $SkipMysqlCheck) {
    mysql --version
}

if (-not $SkipBackend) {
    Write-Step "Setting up backend virtual environment"
    Push-Location $BackendDir
    try {
        if (-not (Test-Path $VenvPython)) {
            python -m venv venv
            Write-Ok "Created backend virtual environment"
        } else {
            Write-Ok "Backend virtual environment already exists"
        }

        Write-Step "Upgrading pip"
        & $VenvPython -m pip install --upgrade pip -i https://pypi.tuna.tsinghua.edu.cn/simple

        Write-Step "Installing backend dependencies"
        & $VenvPip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
        Write-Ok "Backend dependencies installed"
    }
    finally {
        Pop-Location
    }
} else {
    Write-Warn "Skipped backend setup"
}

if (-not $SkipFrontend) {
    Write-Step "Installing frontend dependencies"
    Push-Location $FrontendDir
    try {
        npm install
        Write-Ok "Frontend dependencies installed"
    }
    finally {
        Pop-Location
    }
} else {
    Write-Warn "Skipped frontend setup"
}

if ((Test-Path $EnvExample) -and -not (Test-Path $EnvFile)) {
    Copy-Item $EnvExample $EnvFile
    Write-Ok "Created backend\.env from backend\.env.example"
}

Write-Step "Setup completed"
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "1. Review backend\.env and update DB_PASSWORD if needed."
Write-Host "2. Create the local MySQL database if it does not exist:"
Write-Host "   CREATE DATABASE agriguard_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
Write-Host "3. Run database sync:"
Write-Host "   .\scripts\sync-db.ps1"
Write-Host "4. Start backend:"
Write-Host "   .\scripts\start-backend.ps1"
Write-Host "5. Start frontend in another PowerShell:"
Write-Host "   .\scripts\start-frontend.ps1"
