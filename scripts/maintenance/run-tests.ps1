<#
.SYNOPSIS
    Run ASproject_hybrid Python tests, Flake8, Git diff check, and optional Java/Docker checks.
#>
[CmdletBinding()]
param(
    [switch]$IncludeJava,
    [switch]$IncludeDockerConfig
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)

function Resolve-PythonExe {
    $localVenv = Join-Path $RepoRoot ".venv-local\Scripts\python.exe"
    if (Test-Path $localVenv) { return $localVenv }
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    throw "Python executable not found."
}

function Resolve-MavenCommand {
    $cmd = Get-Command mvn -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $found = Get-ChildItem -Path "C:\tools\apache-maven" -Filter "mvn.cmd" -Recurse -Depth 3 -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($found) { return $found.FullName }
    return $null
}

$pythonExe = Resolve-PythonExe

Push-Location (Join-Path $RepoRoot "python")
try {
    Write-Host "Running Python pytest suite..." -ForegroundColor Cyan
    $env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = "1"
    & $pythonExe -m pytest tests/ -v --tb=short -o addopts=""
    if ($LASTEXITCODE -ne 0) { throw "Python tests failed." }
} finally {
    Pop-Location
}

Push-Location $RepoRoot
try {
    Write-Host "`nRunning Flake8..." -ForegroundColor Cyan
    & $pythonExe -m flake8 --max-line-length=100 api/index.py python/blocksharecloud python/tests
    if ($LASTEXITCODE -ne 0) { throw "Flake8 reported violations." }

    Write-Host "`nRunning git diff --check..." -ForegroundColor Cyan
    git diff --check
    if ($LASTEXITCODE -ne 0) { throw "git diff --check failed." }

    if ($IncludeJava) {
        $mvn = Resolve-MavenCommand
        if (-not $mvn) { throw "Maven executable not found on PATH or C:\tools\apache-maven." }
        Push-Location (Join-Path $RepoRoot "java")
        try {
            Write-Host "`nRunning Java Maven tests..." -ForegroundColor Cyan
            & $mvn clean test package
            if ($LASTEXITCODE -ne 0) { throw "Maven build/test failed." }
        } finally {
            Pop-Location
        }
    }

    if ($IncludeDockerConfig) {
        Write-Host "`nValidating docker-compose.yml..." -ForegroundColor Cyan
        docker compose config --quiet
        if ($LASTEXITCODE -ne 0) { throw "docker compose config failed." }
    }
} finally {
    Pop-Location
}

Write-Host "`nAll requested checks passed." -ForegroundColor Green
