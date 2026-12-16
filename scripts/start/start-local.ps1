<#
.SYNOPSIS
    Start local BlockShareCloud Java 25 and Flask development servers.
.DESCRIPTION
    Starts the shaded Java microservice JAR (port 9000) and Flask API (port 5000)
    as managed local background processes with logs redirected under logs/.
    Does not auto-delete Docker containers or reset blockchain/IPFS data.
#>
[CmdletBinding()]
param(
    [int]$FlaskPort = 5000,
    [int]$JavaPort = 9000,
    [string]$IpfsHost = "http://127.0.0.1:5001",
    [ValidateSet("memory", "file")]
    [string]$Persistence = "memory"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$PythonDir = Join-Path $RepoRoot "python"
$LogDir = Join-Path $RepoRoot "logs"
New-Item -ItemType Directory -Path $LogDir -Force | Out-Null

function Resolve-PythonExe {
    foreach ($candidate in @(
        (Join-Path $RepoRoot ".venv-local\Scripts\python.exe"),
        (Join-Path $RepoRoot "python\venv\Scripts\python.exe")
    )) {
        if (Test-Path $candidate) { return $candidate }
    }
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    throw "No usable Python interpreter found."
}

$uberJar = Get-ChildItem -Path (Join-Path $RepoRoot "java\target") -Filter "java-microservice-*-uber.jar" -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $uberJar) {
    throw "Java uber JAR not found under java\target\. Run 'mvn clean package' inside java\ first."
}

$pythonExe = Resolve-PythonExe

Write-Host "Starting Java 25 microservice on port $JavaPort ($($uberJar.Name))..." -ForegroundColor Cyan
$env:JAVA_PORT = "$JavaPort"
$javaProc = Start-Process -FilePath "java" `
    -ArgumentList @("-jar", $uberJar.FullName) `
    -WorkingDirectory (Join-Path $RepoRoot "java") `
    -RedirectStandardOutput (Join-Path $LogDir "java-local.out.log") `
    -RedirectStandardError (Join-Path $LogDir "java-local.err.log") `
    -PassThru

Write-Host "Starting Flask API on port $FlaskPort (IPFS=$IpfsHost, persistence=$Persistence)..." -ForegroundColor Cyan
if (-not (Test-Path (Join-Path $RepoRoot ".env"))) {
    $env:FLASK_SKIP_DOTENV = "1"
}
$env:IPFS_HOST = $IpfsHost
$env:JAVA_API_URL = "http://127.0.0.1:$JavaPort"
$env:BLOCKCHAIN_PERSISTENCE = $Persistence

$flaskProc = Start-Process -FilePath $pythonExe `
    -ArgumentList @("-m", "flask", "--app", "blocksharecloud.app:create_app", "run", "--host", "127.0.0.1", "--port", "$FlaskPort") `
    -WorkingDirectory $PythonDir `
    -RedirectStandardOutput (Join-Path $LogDir "flask-local.out.log") `
    -RedirectStandardError (Join-Path $LogDir "flask-local.err.log") `
    -PassThru

Write-Host "`nStarted local services:" -ForegroundColor Green
Write-Host "  Java PID : $($javaProc.Id) -> http://127.0.0.1:$JavaPort/health"
Write-Host "  Flask PID: $($flaskProc.Id) -> http://127.0.0.1:$FlaskPort/health"
Write-Host "`nStop safely with: .\scripts\stop\stop-local.ps1" -ForegroundColor Yellow
