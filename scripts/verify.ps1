[CmdletBinding()]
param(
    [ValidateSet(2, 3, 4, 5, 6, 7, 8, 9)]
    [int]$Stage = 2
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

Push-Location (Join-Path $root 'backend')
try {
    $python = '.\.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $python)) {
        throw 'Create the backend virtual environment and install requirements-dev.lock using the README.'
    }

    Write-Host 'Checking backend dependencies...'
    & $python -m pip check
    if ($LASTEXITCODE -ne 0) { throw 'Backend dependencies are inconsistent.' }

    Write-Host 'Running backend tests...'
    & $python -m pytest -q
    if ($LASTEXITCODE -ne 0) { throw 'Backend tests failed.' }
}
finally {
    Pop-Location
}

Push-Location (Join-Path $root 'frontend')
try {
    Write-Host 'Type-checking and building the frontend...'
    & npm.cmd run build
    if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
    if ($Stage -ge 8) {
        & npm.cmd run test:insights
        if ($LASTEXITCODE -ne 0) { throw 'Intelligence browser verification failed.' }
    }
}
finally {
    Pop-Location
}

Write-Host "Stage $Stage automated checks passed. Follow docs/DATABASE_SETUP.md for the live Neon checks."
