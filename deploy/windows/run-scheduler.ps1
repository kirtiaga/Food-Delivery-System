param(
    [Parameter(Mandatory = $true)]
    [string]$ProjectRoot,
    [string]$PythonPath = '',
    [string]$RequiredDatabase = '',
    [switch]$Once
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = (Resolve-Path -LiteralPath $ProjectRoot).Path
if (-not $PythonPath) {
    $PythonPath = Join-Path $ProjectRoot '.venv\Scripts\python.exe'
}
if (-not (Test-Path -LiteralPath $PythonPath)) {
    throw 'Python executable was not found.'
}

$logDirectory = Join-Path $env:LOCALAPPDATA 'FoodDeliverySystem'
New-Item -ItemType Directory -Path $logDirectory -Force | Out-Null
$logPath = Join-Path $logDirectory 'scheduler.log'

function Write-SchedulerLog([string]$Message) {
    if ((Test-Path -LiteralPath $logPath) -and (Get-Item -LiteralPath $logPath).Length -ge 1MB) {
        Move-Item -LiteralPath $logPath -Destination "$logPath.1" -Force
    }
    Add-Content -LiteralPath $logPath -Value "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss zzz') | $Message"
}

Set-Location -LiteralPath $ProjectRoot
$arguments = @('-m', 'backend.scheduler')
if ($Once) { $arguments += '--once' }
if ($RequiredDatabase) { $arguments += @('--require-database', $RequiredDatabase) }

do {
    # Windows PowerShell 5.1 treats redirected native stderr as error records.
    $ErrorActionPreference = 'Continue'
    & $PythonPath @arguments 2>&1 | ForEach-Object { Write-SchedulerLog ([string]$_) }
    $exitCode = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    if ($Once) { exit $exitCode }
    Write-SchedulerLog "Scheduler stopped with exit code $exitCode; restarting in 30 seconds."
    Start-Sleep -Seconds 30
} while ($true)
