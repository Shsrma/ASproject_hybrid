<#
.SYNOPSIS
    Stop Docker Compose containers safely while preserving volumes and persistent data.
.DESCRIPTION
    Always runs 'docker compose down' (NEVER '-v') so ipfs-data and ./data are preserved.
#>
[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Push-Location $RepoRoot
try {
    Write-Host "Stopping Docker Compose stack cleanly (preserving ipfs-data volume)..." -ForegroundColor Cyan
    docker compose down
    if ($LASTEXITCODE -ne 0) { throw "docker compose down exited with code $LASTEXITCODE." }
    Write-Host "Compose stack stopped safely." -ForegroundColor Green
} finally {
    Pop-Location
}
