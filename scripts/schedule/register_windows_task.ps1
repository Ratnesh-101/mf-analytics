[CmdletBinding()]
param(
    [switch]$Register
)

$ErrorActionPreference = "Stop"

$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$PythonExe = Join-Path $ProjectRoot "venv\Scripts\python.exe"
$TaskName = "Ratnesh_BluestockMF_NavRefresh"
$Arguments = "scripts\scheduled_nav_refresh.py --run-etl"
$Description = "Refresh mutual fund NAV data and run the ETL pipeline on weekdays."

$action = New-ScheduledTaskAction `
    -Execute $PythonExe `
    -Argument $Arguments `
    -WorkingDirectory $ProjectRoot

$trigger = New-ScheduledTaskTrigger `
    -Weekly `
    -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday `
    -At 8:00PM

if (-not $Register) {
    Write-Host "DRY RUN: no scheduled task will be created or changed."
    Write-Host ""
    Write-Host "Configuration:"
    Write-Host "  Task name:         $TaskName"
    Write-Host "  Execute:           $PythonExe"
    Write-Host "  Arguments:         $Arguments"
    Write-Host "  Working directory: $ProjectRoot"
    Write-Host "  Schedule:          Monday-Friday at 8:00 PM (local time)"
    Write-Host "  Full command:      `"$PythonExe`" $Arguments"
    Write-Host ""
    Write-Host "Registration command using the action and trigger objects above:"
    Write-Host "  Register-ScheduledTask -TaskName $TaskName -Action `$action -Trigger `$trigger -Description `"$Description`" -Force"
    Write-Host ""
    Write-Host "To apply this configuration, run:"
    Write-Host "  & `"$PSCommandPath`" -Register"
    return
}

if (-not (Test-Path -LiteralPath $PythonExe -PathType Leaf)) {
    throw "Python executable not found: $PythonExe. Create the project venv first."
}

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $action `
    -Trigger $trigger `
    -Description $Description `
    -Force | Out-Null

Write-Host "Registered scheduled task '$TaskName'."
Write-Host "It will run Monday through Friday at 8:00 PM in the current user's context."

