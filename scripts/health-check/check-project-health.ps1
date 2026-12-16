<#
.SYNOPSIS
    Check health endpoints and configuration status for Flask, Java, and IPFS.
#>
[CmdletBinding()]
param(
    [string]$FlaskUrl = "http://127.0.0.1:5000",
    [string]$JavaUrl = "http://127.0.0.1:9000",
    [string]$IpfsUrl = "http://127.0.0.1:5001"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Continue"

function Test-Endpoint {
    param([string]$Label, [string]$Url, [string]$Method = "GET")
    try {
        $res = Invoke-RestMethod -Uri $Url -Method $Method -TimeoutSec 3
        Write-Host ("[UP]   {0,-16} {1} -> {2}" -f $Label, $Url, ($res | ConvertTo-Json -Compress)) -ForegroundColor Green
    } catch {
        Write-Host ("[DOWN] {0,-16} {1} -> {2}" -f $Label, $Url, $_.Exception.Message) -ForegroundColor Yellow
    }
}

Test-Endpoint -Label "Flask /health" -Url "$FlaskUrl/health"
Test-Endpoint -Label "Flask /status" -Url "$FlaskUrl/status"
Test-Endpoint -Label "Java /health"  -Url "$JavaUrl/health"
Test-Endpoint -Label "IPFS /version" -Url "$IpfsUrl/api/v0/version" -Method "POST"
