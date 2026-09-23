# Makes memebot start automatically on this Windows PC and keeps the PC awake while plugged in.
#
# Run from the memebot folder:
#   powershell -ExecutionPolicy Bypass -File scripts\windows\install-autostart.ps1
#
# Default: the bot starts when you log in to Windows (a console window shows it running).
# -AtStartup: start at boot even if nobody logs in, running in the background. Needs an
#             Administrator PowerShell. Useful because Windows Update restarts the PC by itself.
# -NoPowerChanges: don't touch the sleep settings.
param(
    [switch]$AtStartup,
    [switch]$NoPowerChanges
)
$ErrorActionPreference = "Stop"

$repo = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$python = Join-Path $repo ".venv\Scripts\python.exe"
$bat = Join-Path $repo "scripts\windows\start-memebot.bat"
if (-not (Test-Path $python)) {
    Write-Host "Could not find $python. Install memebot first (README.md, Quickstart)." -ForegroundColor Red
    exit 1
}
$taskName = "memebot"

if ($AtStartup) {
    # Background mode: run python directly (no window), as this user, whether or not anyone is logged in.
    $action = New-ScheduledTaskAction -Execute $python -Argument "-m memebot supervise" -WorkingDirectory $repo
    $trigger = New-ScheduledTaskTrigger -AtStartup
    $principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType S4U -RunLevel Limited
} else {
    $action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c `"$bat`"" -WorkingDirectory $repo
    $trigger = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
    $principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
}
# Start even on battery, catch up if the start time was missed, restart the task if it ever fails,
# never time out, and never run two copies.
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
    -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -MultipleInstances IgnoreNew

Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Principal $principal `
    -Settings $settings -Description "memebot trading bot (auto-restarts on crash)" -Force | Out-Null
Write-Host "Scheduled task '$taskName' installed." -ForegroundColor Green

if (-not $NoPowerChanges) {
    # A sleeping PC can't trade or manage open positions. Only affects "plugged in" settings.
    powercfg /change standby-timeout-ac 0
    powercfg /change hibernate-timeout-ac 0
    Write-Host "Sleep and hibernate disabled while plugged in (the screen can still turn off)."
}

if ($AtStartup) {
    Write-Host "memebot will start at every boot, in the background. Start it now with:"
    Write-Host "  Start-ScheduledTask -TaskName $taskName"
    Write-Host "Check on it with: .venv\Scripts\python.exe -m memebot status   (logs are in the logs folder)"
} else {
    Write-Host "memebot will start every time you log in to Windows. Start it now by double-clicking"
    Write-Host "  scripts\windows\start-memebot.bat"
    Write-Host "Tip: after a Windows Update restart the bot waits until someone logs in. Use -AtStartup"
    Write-Host "(from an Administrator PowerShell) to avoid that."
}
Write-Host "To remove: powershell -ExecutionPolicy Bypass -File scripts\windows\uninstall-autostart.ps1"
