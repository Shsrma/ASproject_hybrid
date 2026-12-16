<#
.SYNOPSIS
    Safely stop local Flask and Java microservice processes started from this repository.
#>
[CmdletBinding()]
param(
    [int]$FlaskPort = 5000,
    [int]$JavaPort = 9000
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Continue"

foreach ($port in @($FlaskPort, $JavaPort)) {
    $conns = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if (-not $conns) {
        Write-Host "No listener active on port $port." -ForegroundColor Gray
        continue
    }
    foreach ($c in $conns) {
        $proc = Get-Process -Id $c.OwningProcess -ErrorAction SilentlyContinue
        if ($proc -and $proc.ProcessName -match 'python|java|flask') {
            Write-Host "Stopping $($proc.ProcessName) (PID $($proc.Id)) on port $port..." -ForegroundColor Yellow
            Stop-Process -Id $proc.Id -Force
        } elseif ($proc) {
            Write-Warning "Skipping non-app process '$($proc.ProcessName)' (PID $($proc.Id)) on port $port."
        }
    }
}
