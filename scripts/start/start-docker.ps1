<#
.SYNOPSIS
    Validate, build (optional), and start the Docker Compose stack cleanly.
#>
[CmdletBinding()]
param(
    [switch]$Build
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Push-Location $RepoRoot
try {
    $null = Get-Command docker -ErrorAction Stop
    Write-Host "Validating docker-compose.yml..." -ForegroundColor Cyan
    docker compose config --quiet
    if ($LASTEXITCODE -ne 0) { throw "docker compose config failed." }

    if ($Build) {
        Write-Host "Building Docker images..." -ForegroundColor Cyan
        docker compose build
        if ($LASTEXITCODE -ne 0) { throw "docker compose build failed." }
    }

    Write-Host "Starting Docker Compose services (ipfs, java-service, flask-app, nginx)..." -ForegroundColor Cyan
    docker compose up -d
    if ($LASTEXITCODE -ne 0) { throw "docker compose up failed. Check port conflicts (e.g. 5001)." }

    docker compose ps
} finally {
    Pop-Location
}
