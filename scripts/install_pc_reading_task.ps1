# Registers a Windows scheduled task that reads the pc_dealers every Sunday at 5:00 AM,
# an hour before the GitHub run. The PC must be on (or asleep: the task wakes it) and you must be
# signed in, because the dealer sites need a visible browser window.
param([string]$Day = "Sunday", [string]$At = "5:00AM")
$repo = Split-Path $PSScriptRoot -Parent
$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$repo\scripts\run_pc_reading.ps1`"" -WorkingDirectory $repo
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $Day -At $At
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -ExecutionTimeLimit (New-TimeSpan -Hours 1)
Register-ScheduledTask -TaskName "Dealer Inventory PC Reading" -Action $action -Trigger $trigger -Settings $settings `
    -Description "Reads dealers that block GitHub, for the weekly dealer inventory report" -Force
Write-Host "Scheduled: every $Day at $At. Remove with: Unregister-ScheduledTask -TaskName 'Dealer Inventory PC Reading'"
