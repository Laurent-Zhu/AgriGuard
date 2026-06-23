param(
    [ValidateSet('toggle', 'mock', 'real', 'status')]
    [string]$Mode = 'toggle'
)

$ErrorActionPreference = 'Stop'

$RepoRoot = Split-Path -Parent $PSScriptRoot
$EnvPath = Join-Path $RepoRoot 'backend\.env'
$BackendRoot = Join-Path $RepoRoot 'backend'
$YoloModelPath = 'models/yolo11s-pest-v1.pt'
$YoloModelFullPath = Join-Path $BackendRoot $YoloModelPath

function Get-EnvValue {
    param(
        [string[]]$Lines,
        [string]$Key
    )

    $pattern = "^\s*$([regex]::Escape($Key))\s*=(.*)$"
    foreach ($line in $Lines) {
        if ($line -match $pattern) {
            return $Matches[1].Trim()
        }
    }
    return $null
}

function Set-EnvValue {
    param(
        [string[]]$Lines,
        [string]$Key,
        [string]$Value
    )

    $pattern = "^\s*$([regex]::Escape($Key))\s*=.*$"
    $updated = $false
    $result = foreach ($line in $Lines) {
        if (-not $updated -and $line -match $pattern) {
            $updated = $true
            "$Key=$Value"
        } else {
            $line
        }
    }

    if (-not $updated) {
        $result += "$Key=$Value"
    }
    return $result
}

if (-not (Test-Path $EnvPath)) {
    throw "Cannot find backend .env: $EnvPath"
}

$lines = [System.IO.File]::ReadAllLines($EnvPath, [System.Text.Encoding]::UTF8)
$currentMock = (Get-EnvValue -Lines $lines -Key 'USE_MOCK_INFERENCE')
$currentYolo = (Get-EnvValue -Lines $lines -Key 'YOLO_MODEL_PATH')

if ($Mode -eq 'status') {
    Write-Host "USE_MOCK_INFERENCE=$currentMock"
    Write-Host "YOLO_MODEL_PATH=$currentYolo"
    Write-Host "Expected real model path from backend cwd: $YoloModelPath"
    Write-Host "Model file exists: $(Test-Path $YoloModelFullPath)"
    exit 0
}

if ($Mode -eq 'toggle') {
    if ($currentMock -and $currentMock.ToLowerInvariant() -eq 'true') {
        $Mode = 'real'
    } else {
        $Mode = 'mock'
    }
}

switch ($Mode) {
    'mock' {
        $lines = Set-EnvValue -Lines $lines -Key 'USE_MOCK_INFERENCE' -Value 'true'
        $targetLabel = 'MOCK'
    }
    'real' {
        $lines = Set-EnvValue -Lines $lines -Key 'USE_MOCK_INFERENCE' -Value 'false'
        $lines = Set-EnvValue -Lines $lines -Key 'YOLO_MODEL_PATH' -Value $YoloModelPath
        $targetLabel = 'REAL'
    }
}

[System.IO.File]::WriteAllLines($EnvPath, $lines, [System.Text.Encoding]::UTF8)

Write-Host "Recognition mode switched to $targetLabel."
Write-Host "USE_MOCK_INFERENCE=$(Get-EnvValue -Lines $lines -Key 'USE_MOCK_INFERENCE')"
Write-Host "YOLO_MODEL_PATH=$(Get-EnvValue -Lines $lines -Key 'YOLO_MODEL_PATH')"

if ($Mode -eq 'real' -and -not (Test-Path $YoloModelFullPath)) {
    Write-Warning "Model file was not found at $YoloModelFullPath"
}

Write-Host "Restart the Django backend for the .env change to take effect."
