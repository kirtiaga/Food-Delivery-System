[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [string]$ProjectRoot = (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)),
    [string]$PythonPath = '',
    [string]$RequiredDatabase = '',
    [string]$TaskName = 'FoodDelivery-Scheduler',
    [switch]$Start,
    [switch]$Uninstall
)

$ErrorActionPreference = 'Stop'

if ($Uninstall) {
    if ($PSCmdlet.ShouldProcess($TaskName, 'Stop and remove scheduled task')) {
        $existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
        if ($existing) {
            Stop-ScheduledTask -TaskName $TaskName
            Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        }
    }
    return
}

$ProjectRoot = (Resolve-Path -LiteralPath $ProjectRoot).Path
if (-not $PythonPath) {
    $PythonPath = Join-Path $ProjectRoot '.venv\Scripts\python.exe'
}
if (-not (Test-Path -LiteralPath $PythonPath)) {
    throw 'Python executable was not found. Create .venv or specify -PythonPath.'
}
$PythonPath = (Resolve-Path -LiteralPath $PythonPath).Path
$runner = Join-Path $ProjectRoot 'deploy\windows\run-scheduler.ps1'
if (-not (Test-Path -LiteralPath $runner)) {
    throw 'Scheduler runner was not found in the project directory.'
}
if ($RequiredDatabase -and $RequiredDatabase -notmatch '^[A-Za-z0-9_-]+$') {
    throw 'Required database name may contain only letters, numbers, underscores, and hyphens.'
}
foreach ($value in @($ProjectRoot, $PythonPath, $runner)) {
    if ($value.Contains('"')) { throw 'Paths cannot contain double quotes.' }
}

$arguments = '-NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden ' +
    "-File `"$runner`" -ProjectRoot `"$ProjectRoot`" -PythonPath `"$PythonPath`""
if ($RequiredDatabase) {
    $arguments += " -RequiredDatabase $RequiredDatabase"
}

if ($PSCmdlet.ShouldProcess($TaskName, 'Register scheduled task')) {
    $user = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
    $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $arguments -WorkingDirectory $ProjectRoot
    $trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
    $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
    $settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable `
        -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) `
        -RestartCount 3 -RestartInterval (NewTimeSpan -Minutes 1)
    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger `
        -Principal $principal -Settings $settings -Force `
        -Description 'Food Delivery maintenance: Saver trips, unpaid orders, email retries, and cleanup.' |
        Out-Null
    if ($Start) { Start-ScheduledTask -TaskName $TaskName }
    Write-Output "Registered scheduled task $TaskName."
}
