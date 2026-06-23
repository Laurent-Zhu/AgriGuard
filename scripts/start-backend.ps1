$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Resolve-Path (Join-Path $ScriptDir "..")
$BackendDir = Join-Path $ProjectRoot "backend"
$ActivateScript = Join-Path $BackendDir "venv\Scripts\Activate.ps1"

if (-not (Test-Path $ActivateScript)) {
    throw "Backend virtual environment not found. Run .\scripts\setup-dev.ps1 first."
}

Set-Location $BackendDir
& $ActivateScript
python manage.py runserver 8000

