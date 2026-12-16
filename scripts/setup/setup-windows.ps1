<#
.SYNOPSIS
    Validate Windows prerequisites and prepare ASproject_hybrid local config safely.
.DESCRIPTION
    Checks Git, Python, Java, Maven, and Docker Desktop, creates .env from .env.example
    if absent (without overwriting an existing .env), and optionally creates a local .venv.
    Does not install or modify global software.
#>
[CmdletBinding()]
param(
    [switch]$SetupVenv,
    [switch]$InstallDevDeps
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Write-Host "Repository root: $RepoRoot" -ForegroundColor Cyan

function Resolve-MavenCommand {
    $cmd = Get-Command mvn -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    if ($env:MAVEN_HOME) {
        $candidate = Join-Path $env:MAVEN_HOME "bin\mvn.cmd"
        if (Test-Path $candidate) { return $candidate }
    }
    $found = Get-ChildItem -Path "C:\tools\apache-maven" -Filter "mvn.cmd" -Recurse -Depth 3 -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($found) { return $found.FullName }
    return $null
}

Write-Host "`nChecking prerequisites..." -ForegroundColor Yellow
foreach ($tool in @("git", "python", "java", "docker")) {
    $resolved = Get-Command $tool -ErrorAction SilentlyContinue
    if ($resolved) {
        Write-Host ("  [OK]   {0,-8} -> {1}" -f $tool, $resolved.Source) -ForegroundColor Green
    } else {
        Write-Host ("  [MISS] {0,-8} -> Not found on PATH" -f $tool) -ForegroundColor Red
    }
}

$mvnPath = Resolve-MavenCommand
if ($mvnPath) {
    Write-Host ("  [OK]   {0,-8} -> {1}" -f "mvn", $mvnPath) -ForegroundColor Green
} else {
    Write-Host "  [WARN] mvn      -> Not found on PATH or standard C:\tools\apache-maven" -ForegroundColor Yellow
}

$envExample = Join-Path $RepoRoot ".env.example"
$envFile = Join-Path $RepoRoot ".env"
if (-not (Test-Path $envFile)) {
    if (Test-Path $envExample) {
        Copy-Item -Path $envExample -Destination $envFile
        Write-Host "`nCreated .env from .env.example (review before running)." -ForegroundColor Green
    } else {
        Write-Warning ".env.example not found; cannot create .env."
    }
} else {
    Write-Host "`nPreserved existing .env file." -ForegroundColor Cyan
}

if ($SetupVenv) {
    $pythonCmd = Get-Command python -ErrorAction SilentlyContinue
    if (-not $pythonCmd) {
        throw "Python executable not found on PATH."
    }
    $venvDir = Join-Path $RepoRoot ".venv-local"
    if (-not (Test-Path (Join-Path $venvDir "Scripts\python.exe"))) {
        Write-Host "Creating virtual environment at $venvDir..." -ForegroundColor Cyan
        & $pythonCmd.Source -m venv $venvDir
    }
    $venvPy = Join-Path $venvDir "Scripts\python.exe"
    Write-Host "Installing requirements into $venvDir..." -ForegroundColor Cyan
    & $venvPy -m pip install --upgrade pip setuptools wheel
    & $venvPy -m pip install -r (Join-Path $RepoRoot "python\requirements.txt")
    if ($InstallDevDeps) {
        & $venvPy -m pip install -r (Join-Path $RepoRoot "python\requirements-dev.txt")
    }
    Write-Host "Local virtual environment ready: $venvPy" -ForegroundColor Green
}
