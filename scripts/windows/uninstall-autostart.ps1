# Removes the memebot scheduled task (stops it first if it is running).
#   powershell -ExecutionPolicy Bypass -File scripts\windows\uninstall-autostart.ps1
$task = Get-ScheduledTask -TaskName "memebot" -ErrorAction SilentlyContinue
if ($null -eq $task) {
    Write-Host "No memebot scheduled task found."
    exit 0
}
Stop-ScheduledTask -TaskName "memebot" -ErrorAction SilentlyContinue
Unregister-ScheduledTask -TaskName "memebot" -Confirm:$false
Write-Host "memebot scheduled task removed. (Sleep settings were left as they are.)"
